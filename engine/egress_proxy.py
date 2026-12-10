"""Loopback HTTP CONNECT proxy that pins every public HTTP(S) destination.

yt-dlp and its downloader helpers use a local explicit proxy. The proxy resolves
and validates each destination, rejects non-public addresses, and connects only
to a selected public IP. HTTPS is tunneled without TLS interception; each new
CONNECT target is independently validated.
"""
from __future__ import annotations

import select
import socket
import socketserver
import threading
import time
import urllib.parse

from engine.public_network import resolve_public_http_target


_MAX_REQUEST_LINE = 16 * 1024
_MAX_HEADER_BYTES = 64 * 1024
_MAX_HEADER_COUNT = 100
_RELAY_BUFFER = 64 * 1024
_CONNECT_TIMEOUT = 20
_IDLE_TIMEOUT = 120
_RELAY_POLL_INTERVAL = 1.0
_ALLOWED_TARGET_PORTS = {"http": 80, "https": 443}


class _ProxyBlocked(Exception):
    """Raised when a proxy destination violates the public egress policy."""


def _resolve_public_target(url: str):
    try:
        return resolve_public_http_target(url)
    except (OSError, ValueError) as exc:
        raise _ProxyBlocked("Destination tidak diizinkan") from exc


def _authority(parsed: urllib.parse.SplitResult) -> str:
    host = parsed.hostname or ""
    try:
        host_ascii = host.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise _ProxyBlocked("Hostname tidak valid") from exc
    if ":" in host_ascii and not host_ascii.startswith("["):
        host_ascii = "[" + host_ascii + "]"
    if parsed.port is not None:
        return host_ascii + ":" + str(parsed.port)
    return host_ascii


class _ProxyHandler(socketserver.StreamRequestHandler):
    rbufsize = 0
    wbufsize = 0

    def handle(self):
        self.request.settimeout(_CONNECT_TIMEOUT)
        try:
            request_line = self.rfile.readline(_MAX_REQUEST_LINE + 1)
            if not request_line or len(request_line) > _MAX_REQUEST_LINE:
                self._respond(400, "Bad Request")
                return
            if not request_line.endswith(b"\r\n"):
                self._respond(400, "Bad Request")
                return
            try:
                parts = request_line[:-2].decode("ascii").split()
            except UnicodeDecodeError:
                self._respond(400, "Bad Request")
                return
            if len(parts) != 3:
                self._respond(400, "Bad Request")
                return
            method, target, version = parts
            if version not in ("HTTP/1.0", "HTTP/1.1") or not method.isalpha():
                self._respond(400, "Bad Request")
                return
            headers = self._read_headers()
            if headers is None:
                self._respond(431, "Request Header Fields Too Large")
                return
            if method.upper() == "CONNECT":
                self._handle_connect(target)
            else:
                self._handle_http(method.upper(), target, headers)
        except _ProxyBlocked:
            self._respond(403, "Forbidden")
        except (OSError, ValueError, UnicodeError):
            self._respond(502, "Bad Gateway")
        except Exception:
            self._respond(502, "Bad Gateway")

    def _read_headers(self):
        headers = []
        total = 0
        while True:
            line = self.rfile.readline(_MAX_HEADER_BYTES + 1)
            if not line:
                raise ValueError("Truncated request headers")
            total += len(line)
            if total > _MAX_HEADER_BYTES or len(headers) >= _MAX_HEADER_COUNT:
                return None
            if line == b"\r\n":
                return headers
            if not line.endswith(b"\r\n") or b"\r" in line[:-2] or b"\n" in line[:-2]:
                raise ValueError("Malformed request header")
            raw = line[:-2]
            if not raw or raw[:1] in (b" ", b"\t") or b":" not in raw:
                raise ValueError("Malformed request header")
            name, value = raw.split(b":", 1)
            if not name or any(not (chr(ch).isalnum() or chr(ch) in "!#$%&'*+-.^_|~") for ch in name):
                raise ValueError("Malformed header name")
            headers.append((name, value.strip()))

    def _respond(self, status: int, reason: str):
        body = (reason + "\n").encode("ascii", errors="replace")
        payload = (
            "HTTP/1.1 " + str(status) + " " + reason + "\r\n"
            "Content-Type: text/plain; charset=utf-8\r\n"
            "Content-Length: " + str(len(body)) + "\r\n"
            "Connection: close\r\n\r\n"
        ).encode("ascii") + body
        try:
            self.request.sendall(payload)
        except OSError:
            pass

    def _open_pinned(self, url: str, expected_scheme: str):
        try:
            hint = urllib.parse.urlsplit(url)
            port = hint.port if hint.port is not None else _ALLOWED_TARGET_PORTS[expected_scheme]
        except (ValueError, KeyError) as exc:
            raise _ProxyBlocked("Invalid target port") from exc
        if hint.scheme != expected_scheme or not hint.hostname:
            raise _ProxyBlocked("Invalid target scheme")
        if port != _ALLOWED_TARGET_PORTS[expected_scheme]:
            raise _ProxyBlocked("Target port is not allowed")
        parsed, pinned_ip = _resolve_public_target(url)
        upstream = socket.create_connection((pinned_ip, port), timeout=_CONNECT_TIMEOUT)
        return parsed, pinned_ip, port, upstream

    def _handle_connect(self, authority: str):
        if not authority or any(ord(ch) <= 32 or ord(ch) == 127 for ch in authority):
            raise _ProxyBlocked("Invalid CONNECT authority")
        parsed_authority = urllib.parse.urlsplit("//" + authority)
        if not parsed_authority.hostname or parsed_authority.username or parsed_authority.password:
            raise _ProxyBlocked("Invalid CONNECT authority")
        try:
            port = parsed_authority.port if parsed_authority.port is not None else 443
        except ValueError as exc:
            raise _ProxyBlocked("Invalid CONNECT port") from exc
        if port != _ALLOWED_TARGET_PORTS["https"]:
            raise _ProxyBlocked("HTTPS CONNECT port is not allowed")
        url = "https://" + _authority(parsed_authority) + "/"
        _parsed, _ip, _port, upstream = self._open_pinned(url, "https")
        self.server.register_socket(upstream)
        try:
            self.request.sendall(
                b"HTTP/1.1 200 Connection Established\r\n"
                b"Proxy-Agent: ContentStudio-Egress\r\n\r\n"
            )
            self._relay(self.request, upstream)
        finally:
            self.server.unregister_socket(upstream)
            upstream.close()

    def _handle_http(self, method: str, target: str, headers):
        if not target or any(ord(ch) <= 32 or ord(ch) == 127 for ch in target):
            raise _ProxyBlocked("Invalid absolute HTTP target")
        parsed = urllib.parse.urlsplit(target)
        if parsed.scheme.lower() != "http" or not parsed.hostname:
            raise _ProxyBlocked("Use CONNECT for HTTPS destinations")
        if parsed.username or parsed.password:
            raise _ProxyBlocked("Embedded credentials are not allowed")
        parsed, _ip, _port, upstream = self._open_pinned(target, "http")
        self.server.register_socket(upstream)
        try:
            path = parsed.path or "/"
            if parsed.query:
                path += "?" + parsed.query
            if not path.startswith("/"):
                raise _ProxyBlocked("Invalid request target")
            connection_tokens = set()
            for name, value in headers:
                if name.lower() == b"connection":
                    connection_tokens.update(
                        token.strip().lower() for token in value.split(b",") if token.strip()
                    )
            blocked = {
                b"connection", b"proxy-connection", b"proxy-authorization",
                b"keep-alive", b"upgrade", b"te", b"trailer",
            } | connection_tokens
            outgoing = [method.encode("ascii") + b" " + path.encode("ascii") + b" HTTP/1.1\r\n"]
            outgoing.append(b"Host: " + _authority(parsed).encode("ascii") + b"\r\n")
            for name, value in headers:
                if name.lower() == b"host" or name.lower() in blocked:
                    continue
                outgoing.append(name + b": " + value + b"\r\n")
            outgoing.append(b"Connection: close\r\n\r\n")
            upstream.sendall(b"".join(outgoing))
            self._relay(self.request, upstream)
        finally:
            self.server.unregister_socket(upstream)
            upstream.close()

    def _relay(self, client, upstream):
        client.settimeout(None)
        upstream.settimeout(None)
        readers = {client, upstream}
        last_activity = time.monotonic()
        while readers:
            if self.server._shutdown_event.is_set():
                return
            remaining = _IDLE_TIMEOUT - (time.monotonic() - last_activity)
            if remaining <= 0:
                return
            try:
                readable, _, exceptional = select.select(
                    list(readers),
                    [],
                    list(readers),
                    min(_RELAY_POLL_INTERVAL, remaining),
                )
            except (OSError, ValueError):
                # The context manager may close a socket from another thread.
                return
            if self.server._shutdown_event.is_set() or exceptional:
                return
            if not readable:
                continue
            for source in readable:
                destination = upstream if source is client else client
                try:
                    data = source.recv(_RELAY_BUFFER)
                except OSError:
                    data = b""
                if not data:
                    readers.discard(source)
                    try:
                        destination.shutdown(socket.SHUT_WR)
                    except OSError:
                        pass
                    continue
                try:
                    destination.sendall(data)
                except OSError:
                    return
                last_activity = time.monotonic()


class _ThreadingProxyServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    # The proxy owns the lifetime of both client and upstream sockets. Handler
    # threads must not outlive the context manager and race Python/OpenSSL
    # teardown after yt-dlp exits (including extractor-error paths).
    daemon_threads = False
    block_on_close = True
    request_queue_size = 32

    def __init__(self, *args, **kwargs):
        self._active_socket_lock = threading.Lock()
        self._active_sockets = set()
        self._shutdown_event = threading.Event()
        super().__init__(*args, **kwargs)

    def register_socket(self, connection):
        with self._active_socket_lock:
            self._active_sockets.add(connection)

    def unregister_socket(self, connection):
        with self._active_socket_lock:
            self._active_sockets.discard(connection)

    def process_request_thread(self, request, client_address):
        self.register_socket(request)
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.unregister_socket(request)

    def close_active_connections(self):
        self._shutdown_event.set()
        with self._active_socket_lock:
            active = tuple(self._active_sockets)
        # Signal active handlers, but leave final close() to the handler that
        # owns each socket. Closing a socket from this coordinator races the
        # handler's socket.makefile()/relay teardown on Android's Python runtime.
        for connection in active:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


class PublicEgressProxy:
    """Context manager for an ephemeral loopback-only public egress proxy."""

    def __init__(self):
        self._server = None
        self._thread = None

    def __enter__(self):
        if self._server is not None:
            raise RuntimeError("Egress proxy is already running")
        self._server = _ThreadingProxyServer(("127.0.0.1", 0), _ProxyHandler)
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            name="ContentStudioPublicEgressProxy",
            daemon=True,
        )
        self._thread.start()
        return self

    @property
    def proxy_url(self) -> str:
        if self._server is None:
            raise RuntimeError("Egress proxy is not running")
        host, port = self._server.server_address[:2]
        return "http://" + host + ":" + str(port)

    def __exit__(self, exc_type, exc, traceback):
        server, thread = self._server, self._thread
        self._server = None
        self._thread = None
        if server is not None:
            server.shutdown()
            # Close active clients and CONNECT upstreams before joining handler
            # threads. This guarantees no daemon relay is left running when the
            # Python runtime starts process-wide native-library finalization.
            server.close_active_connections()
            server.server_close()
        if thread is not None:
            thread.join(timeout=5)
        return False
