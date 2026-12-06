#!/usr/bin/env python3
"""
ContentStudio Network Helper.

HTTP requests use separate connect/read timeouts and pin the socket to a
validated public IP address. Pinning prevents a second DNS lookup at connect
time from redirecting a request to a private address (DNS rebinding).
"""

import http.client
import io
import ipaddress
import socket
import urllib.error
import urllib.parse
import urllib.request

CONNECT_TIMEOUT_SECONDS = 10.0
READ_TIMEOUT_SECONDS = 45.0


class _SplitResponse:
    """Response wrapper compatible with the urllib-style context manager API."""

    def __init__(self, resp: http.client.HTTPResponse, conn: http.client.HTTPConnection,
                 url: str):
        self._resp = resp
        self._conn = conn
        self._url = url

    @property
    def status(self) -> int:
        return int(getattr(self._resp, "status", 0) or 0)

    @property
    def headers(self):
        return self._resp.headers

    def read(self, amt=None) -> bytes:
        return self._resp.read(amt)

    def geturl(self) -> str:
        return self._url

    def getheader(self, name, default=None):
        return self._resp.getheader(name, default)

    def close(self) -> None:
        try:
            self._resp.close()
        except Exception:
            pass
        try:
            self._conn.close()
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


def _resolve_public_ip(hostname: str, port: int) -> str:
    """Resolve once and reject every non-public result before opening a socket."""
    try:
        records = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise urllib.error.URLError("DNS resolution failed") from exc

    addresses = []
    for record in records:
        raw_ip = record[4][0]
        try:
            address = ipaddress.ip_address(raw_ip.split("%", 1)[0])
        except ValueError as exc:
            raise urllib.error.URLError("DNS returned an invalid address") from exc
        # Reject the whole hostname if any answer is non-public. This avoids
        # selecting a public answer while an alternate private answer exists.
        if not address.is_global:
            raise urllib.error.URLError("Requests to private or special-use IP addresses are blocked")
        if raw_ip not in addresses:
            addresses.append(raw_ip)

    if not addresses:
        raise urllib.error.URLError("DNS returned no usable address")
    return addresses[0]


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host, port=None, *, pinned_ip, timeout, source_address=None):
        super().__init__(host, port=port, timeout=timeout, source_address=source_address)
        self._pinned_ip = pinned_ip

    def connect(self):
        self.sock = socket.create_connection(
            (self._pinned_ip, self.port), self.timeout, self.source_address
        )
        if self._tunnel_host:
            self._tunnel()


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host, port=None, *, pinned_ip, timeout, source_address=None,
                 context=None, check_hostname=None):
        super().__init__(
            host, port=port, timeout=timeout, source_address=source_address,
            context=context, check_hostname=check_hostname
        )
        self._pinned_ip = pinned_ip

    def connect(self):
        raw_sock = socket.create_connection(
            (self._pinned_ip, self.port), self.timeout, self.source_address
        )
        try:
            if self._tunnel_host:
                self.sock = raw_sock
                self._tunnel()
                raw_sock = self.sock
            self.sock = self._context.wrap_socket(raw_sock, server_hostname=self.host)
        except Exception:
            raw_sock.close()
            raise



def validate_public_url(url: str, allowed_schemes=("http", "https")) -> str:
    """Validate a URL and resolve its host to public IP space before external-tool use."""
    if not isinstance(url, str) or not url.strip():
        raise urllib.error.URLError("URL kosong atau tidak valid")
    parsed = urllib.parse.urlsplit(url.strip())
    if (
        parsed.scheme.lower() not in allowed_schemes
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.hostname.endswith(".")
    ):
        raise urllib.error.URLError("URL tidak valid atau skemanya tidak diizinkan")
    try:
        port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    except ValueError as exc:
        raise urllib.error.URLError("Port URL tidak valid") from exc
    if not 1 <= port <= 65535:
        raise urllib.error.URLError("Port URL tidak valid")
    _resolve_public_ip(parsed.hostname, port)
    return url.strip()


def stream_limited(response, destination, max_bytes: int,
                   chunk_size: int = 64 * 1024) -> int:
    """Stream an HTTP response to a writable file-like object within a byte limit."""
    if not isinstance(max_bytes, int) or max_bytes < 0:
        raise ValueError("Response byte limit must be a non-negative integer.")
    if not isinstance(chunk_size, int) or chunk_size <= 0:
        raise ValueError("Response chunk size must be a positive integer.")

    content_length = response.getheader("Content-Length")
    declared_length = None
    if content_length:
        try:
            declared_length = int(content_length)
        except (TypeError, ValueError) as exc:
            raise urllib.error.URLError("Invalid HTTP Content-Length") from exc
        if declared_length < 0 or declared_length > max_bytes:
            raise urllib.error.URLError("HTTP response exceeds the configured size limit")

    total = 0
    while True:
        chunk = response.read(min(chunk_size, max_bytes - total + 1))
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise urllib.error.URLError("HTTP response exceeds the configured size limit")
        destination.write(chunk)

    if declared_length is not None and total != declared_length:
        raise urllib.error.URLError("HTTP response length does not match Content-Length")
    return total


def read_limited(response, max_bytes: int, chunk_size: int = 64 * 1024) -> bytes:
    """Read an HTTP response completely while enforcing its declared and actual size."""
    output = io.BytesIO()
    stream_limited(response, output, max_bytes, chunk_size)
    return output.getvalue()


def open_request(req, connect_timeout: float = CONNECT_TIMEOUT_SECONDS,
                 read_timeout: float = READ_TIMEOUT_SECONDS,
                 _redirect_count: int = 0, timeout: float = None) -> _SplitResponse:
    """
    Open a urllib.request.Request with split timeouts and DNS-rebinding
    protection. Redirects are followed only after scheme checks; each redirected
    host is independently resolved and pinned before its connection is opened.
    HTTP error bodies are capped to avoid unbounded memory use.
    """
    if timeout is not None:
        # Compatibility with urllib.request.urlopen(..., timeout=...):
        # retain the requested read limit while keeping connection setup bounded.
        legacy_timeout = max(1.0, float(timeout))
        connect_timeout = min(CONNECT_TIMEOUT_SECONDS, legacy_timeout)
        read_timeout = legacy_timeout
    if isinstance(req, str):
        req = urllib.request.Request(req)
    url = getattr(req, "full_url", "") or req.get_full_url()
    parsed = urllib.parse.urlsplit(url)
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.hostname.endswith(".")
    ):
        raise urllib.error.URLError("URL HTTP(S) tidak valid atau memuat kredensial")

    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError as exc:
        raise urllib.error.URLError("Port URL tidak valid") from exc
    if not 1 <= port <= 65535:
        raise urllib.error.URLError("Port URL tidak valid")

    pinned_ip = _resolve_public_ip(parsed.hostname, port)
    conn_cls = _PinnedHTTPSConnection if parsed.scheme == "https" else _PinnedHTTPConnection
    conn = conn_cls(
        parsed.hostname, port, pinned_ip=pinned_ip,
        timeout=max(1.0, connect_timeout)
    )
    try:
        conn.connect()
        if conn.sock is not None:
            conn.sock.settimeout(max(1.0, read_timeout))
        path = (parsed.path or "/") + (("?" + parsed.query) if parsed.query else "")
        method = req.get_method() if hasattr(req, "get_method") else "GET"
        conn.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        headers = {}
        try:
            headers = {str(k): str(v) for k, v in req.header_items()}
        except Exception:
            headers = {}
        headers.setdefault("Host", parsed.netloc)
        for key, value in headers.items():
            conn.putheader(key, value)
        data = getattr(req, "data", None)
        if data is not None:
            conn.putheader("Content-Length", str(len(data)))
        conn.endheaders(data)
        resp = conn.getresponse()
    except Exception as exc:
        try:
            conn.close()
        except Exception:
            pass
        if isinstance(exc, urllib.error.URLError):
            raise
        raise urllib.error.URLError(exc) from exc

    status = int(getattr(resp, "status", 0) or 0)
    if status in (301, 302, 303, 307, 308):
        location = resp.getheader("Location")
        if location:
            conn.close()
            if _redirect_count >= 5:
                raise urllib.error.URLError("Too many HTTP redirects")
            next_url = urllib.parse.urljoin(url, location)
            next_parsed = urllib.parse.urlsplit(next_url)
            if parsed.scheme == "https" and next_parsed.scheme != "https":
                raise urllib.error.URLError("HTTPS-to-HTTP redirects are blocked")
            if next_parsed.scheme not in ("http", "https"):
                raise urllib.error.URLError("Redirect to a non-HTTP URL is blocked")
            headers = {str(k): str(v) for k, v in req.header_items()}
            old_origin = (parsed.scheme, parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
            new_origin = (next_parsed.scheme, next_parsed.hostname,
                          next_parsed.port or (443 if next_parsed.scheme == "https" else 80))
            if old_origin != new_origin:
                headers = {k: v for k, v in headers.items()
                           if k.lower() not in ("authorization", "cookie", "proxy-authorization")}
            method = req.get_method() if hasattr(req, "get_method") else "GET"
            data = getattr(req, "data", None)
            if status == 303 and method.upper() != "HEAD":
                method, data = "GET", None
            redirected = urllib.request.Request(next_url, data=data, headers=headers, method=method)
            return open_request(redirected, connect_timeout, read_timeout, _redirect_count + 1)

    if status >= 400:
        try:
            body = resp.read(64 * 1024)
        except Exception:
            body = b""
        try:
            conn.close()
        except Exception:
            pass
        raise urllib.error.HTTPError(url, resp.status, resp.reason, resp.headers,
                                     io.BytesIO(body))
    return _SplitResponse(resp, conn, url)
