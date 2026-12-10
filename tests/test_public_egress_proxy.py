import http.server
import socket
import socketserver
import threading
import urllib.error
import urllib.parse
import urllib.request
import unittest
from unittest.mock import patch

from engine.egress_proxy import PublicEgressProxy


class _BodyHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        self.server.seen_path = self.path
        self.server.seen_host = self.headers.get("Host")
        body = b"pinned-public-response"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.close_connection = True

    def log_message(self, *args):
        pass


class _RedirectHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        self.send_response(302)
        self.send_header("Location", "http://127.0.0.1/private")
        self.send_header("Content-Length", "0")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

    def log_message(self, *args):
        pass


class _EchoHandler(socketserver.BaseRequestHandler):
    def handle(self):
        try:
            data = bytearray()
            while len(data) < 4:
                chunk = self.request.recv(4 - len(data))
                if not chunk:
                    break
                data.extend(chunk)
            if data:
                self.request.sendall(bytes(data).upper())
        except OSError:
            pass


class PublicEgressProxyTests(unittest.TestCase):
    def test_proxy_binds_loopback_and_uses_ephemeral_port(self):
        with PublicEgressProxy() as proxy:
            parsed = urllib.parse.urlsplit(proxy.proxy_url)
            self.assertEqual(parsed.scheme, "http")
            self.assertEqual(parsed.hostname, "127.0.0.1")
            self.assertIsNotNone(parsed.port)
        with self.assertRaisesRegex(RuntimeError, "not running"):
            _ = proxy.proxy_url

    def test_private_http_and_connect_destinations_are_rejected_before_connect(self):
        with PublicEgressProxy() as proxy:
            parsed = urllib.parse.urlsplit(proxy.proxy_url)
            for request in (
                b"GET http://127.0.0.1/private HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n",
                b"CONNECT 169.254.169.254:443 HTTP/1.1\r\nHost: 169.254.169.254\r\n\r\n",
                b"CONNECT localhost:443 HTTP/1.1\r\nHost: localhost\r\n\r\n",
            ):
                with self.subTest(request=request.split(b" ", 1)[1]):
                    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    client.settimeout(3)
                    client.connect((parsed.hostname, parsed.port))
                    client.sendall(request)
                    response = client.recv(4096)
                    client.close()
                    self.assertIn(b" 403 Forbidden", response.split(b"\r\n", 1)[0])

    def test_nonstandard_http_and_connect_ports_are_rejected(self):
        with PublicEgressProxy() as proxy:
            parsed = urllib.parse.urlsplit(proxy.proxy_url)
            for request in (
                b"GET http://93.184.216.34:8080/media HTTP/1.1\r\nHost: 93.184.216.34:8080\r\n\r\n",
                b"CONNECT 93.184.216.34:22 HTTP/1.1\r\nHost: 93.184.216.34:22\r\n\r\n",
            ):
                with self.subTest(request=request.split(b" ", 1)[1]):
                    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    client.settimeout(3)
                    client.connect((parsed.hostname, parsed.port))
                    client.sendall(request)
                    response = client.recv(4096)
                    client.close()
                    self.assertIn(b" 403 Forbidden", response.split(b"\r\n", 1)[0])

    def test_http_request_is_forwarded_to_the_pinned_public_ip(self):
        upstream = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _BodyHandler)
        thread = threading.Thread(target=upstream.serve_forever, daemon=True)
        thread.start()
        real_create_connection = socket.create_connection
        pinned_calls = []

        def route_pinned_connection(address, timeout=None, source_address=None):
            pinned_calls.append(address)
            self.assertEqual(address, ("93.184.216.34", 80))
            return real_create_connection(upstream.server_address, timeout=timeout, source_address=source_address)

        original_resolver = __import__("engine.fetch", fromlist=["_resolve_public_http_target"])._resolve_public_http_target

        def public_target(url):
            parsed = urllib.parse.urlsplit(url)
            if parsed.hostname == "download.example.org":
                return parsed, "93.184.216.34"
            return original_resolver(url)

        try:
            with PublicEgressProxy() as proxy:
                parsed_proxy = urllib.parse.urlsplit(proxy.proxy_url)
                with patch("engine.egress_proxy._resolve_public_target", side_effect=public_target), \
                     patch("engine.egress_proxy.socket.create_connection", side_effect=route_pinned_connection):
                    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    client.settimeout(5)
                    client.connect((parsed_proxy.hostname, parsed_proxy.port))
                    client.sendall(
                        b"GET http://download.example.org/video?id=1 HTTP/1.1\r\n"
                        b"Host: attacker.example\r\n"
                        b"Connection: keep-alive\r\n\r\n"
                    )
                    chunks = []
                    while True:
                        chunk = client.recv(4096)
                        if not chunk:
                            break
                        chunks.append(chunk)
                    client.close()
            response = b"".join(chunks)
            self.assertIn(b"200 OK", response.split(b"\r\n", 1)[0])
            self.assertTrue(response.endswith(b"pinned-public-response"))
            self.assertEqual(pinned_calls, [("93.184.216.34", 80)])
            self.assertEqual(upstream.seen_path, "/video?id=1")
            self.assertEqual(upstream.seen_host, "download.example.org")
        finally:
            upstream.shutdown()
            upstream.server_close()
            thread.join(timeout=3)

    def test_https_connect_tunnels_without_exposing_tls_payload_and_pins_ip(self):
        echo = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _EchoHandler)
        thread = threading.Thread(target=echo.serve_forever, daemon=True)
        thread.start()
        real_create_connection = socket.create_connection
        pinned_calls = []

        def route_pinned_connection(address, timeout=None, source_address=None):
            pinned_calls.append(address)
            self.assertEqual(address, ("93.184.216.34", 443))
            return real_create_connection(echo.server_address, timeout=timeout, source_address=source_address)

        try:
            with PublicEgressProxy() as proxy:
                parsed_proxy = urllib.parse.urlsplit(proxy.proxy_url)
                with patch(
                    "engine.egress_proxy._resolve_public_target",
                    return_value=(urllib.parse.urlsplit("https://video.example.org/"), "93.184.216.34"),
                ), patch("engine.egress_proxy.socket.create_connection", side_effect=route_pinned_connection):
                    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    client.settimeout(5)
                    client.connect((parsed_proxy.hostname, parsed_proxy.port))
                    client.sendall(b"CONNECT video.example.org:443 HTTP/1.1\r\nHost: video.example.org:443\r\n\r\n")
                    header = b""
                    while b"\r\n\r\n" not in header:
                        header += client.recv(1024)
                    self.assertIn(b"200 Connection Established", header)
                    client.sendall(b"ping")
                    self.assertEqual(client.recv(4), b"PING")
                    client.close()
            self.assertEqual(pinned_calls, [("93.184.216.34", 443)])
        finally:
            echo.shutdown()
            echo.server_close()
            thread.join(timeout=3)

    def test_redirect_target_is_rejected_when_client_retries_through_proxy(self):
        upstream = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _RedirectHandler)
        thread = threading.Thread(target=upstream.serve_forever, daemon=True)
        thread.start()
        real_create_connection = socket.create_connection

        def route_pinned_connection(address, timeout=None, source_address=None):
            if address == ("93.184.216.34", 80):
                return real_create_connection(upstream.server_address, timeout=timeout, source_address=source_address)
            return real_create_connection(address, timeout=timeout, source_address=source_address)

        original_resolver = __import__("engine.fetch", fromlist=["_resolve_public_http_target"])._resolve_public_http_target

        def public_target(url):
            parsed = urllib.parse.urlsplit(url)
            if parsed.hostname == "cdn.example.org":
                return parsed, "93.184.216.34"
            return original_resolver(url)

        def proxy_request(proxy_host, proxy_port, target, host_header):
            client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            client.settimeout(5)
            client.connect((proxy_host, proxy_port))
            request = (
                "GET " + target + " HTTP/1.1\r\n"
                "Host: " + host_header + "\r\n"
                "Connection: close\r\n\r\n"
            ).encode("ascii")
            client.sendall(request)
            chunks = []
            while True:
                chunk = client.recv(4096)
                if not chunk:
                    break
                chunks.append(chunk)
            client.close()
            return b"".join(chunks)

        try:
            with PublicEgressProxy() as proxy:
                parsed_proxy = urllib.parse.urlsplit(proxy.proxy_url)
                with patch("engine.egress_proxy.resolve_public_http_target", side_effect=public_target), \
                     patch("engine.egress_proxy.socket.create_connection", side_effect=route_pinned_connection):
                    first = proxy_request(parsed_proxy.hostname, parsed_proxy.port,
                                          "http://cdn.example.org/redirect", "cdn.example.org")
                    self.assertIn(b"302 Found", first.split(b"\r\n", 1)[0])
                    redirected = proxy_request(parsed_proxy.hostname, parsed_proxy.port,
                                               "http://127.0.0.1/private", "127.0.0.1")
                    self.assertIn(b"403 Forbidden", redirected.split(b"\r\n", 1)[0])
        finally:
            upstream.shutdown()
            upstream.server_close()
            thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
