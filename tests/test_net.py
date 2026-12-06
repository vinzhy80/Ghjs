import io
import ipaddress
import socket
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

from engine import net


def _dns_record(ip):
    address = ipaddress.ip_address(ip)
    family = socket.AF_INET6 if address.version == 6 else socket.AF_INET
    sockaddr = (ip, 443, 0, 0) if address.version == 6 else (ip, 443)
    return (family, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", sockaddr)


class _FakeSocket:
    def settimeout(self, _timeout):
        pass


class _FakeResponse:
    def __init__(self, status=200, headers=None, body=b"ok"):
        self.status = status
        self.reason = "OK"
        self.headers = {}
        self._headers = headers or {}
        self._body = body
        self.closed = False

    def getheader(self, name, default=None):
        return self._headers.get(name, default)

    def read(self, amount=None):
        return self._body if amount is None else self._body[:amount]

    def close(self):
        self.closed = True


class _FakeConnection:
    responses = []
    instances = []

    def __init__(self, host, port=None, *, pinned_ip, timeout, source_address=None):
        self.host = host
        self.port = port
        self.pinned_ip = pinned_ip
        self.timeout = timeout
        self.sock = _FakeSocket()
        self.headers = {}
        self.response = self.responses.pop(0)
        self.instances.append(self)

    def connect(self):
        pass

    def putrequest(self, method, path, **_kwargs):
        self.method = method
        self.path = path

    def putheader(self, key, value):
        self.headers[key.lower()] = value

    def endheaders(self, _data=None):
        pass

    def getresponse(self):
        return self.response

    def close(self):
        pass


class _ChunkedBody:
    def __init__(self, body, content_length=None, chunk_size=3):
        self.body = body
        self.offset = 0
        self.chunk_size = chunk_size
        self.content_length = str(content_length if content_length is not None else len(body))

    def getheader(self, name, default=None):
        return self.content_length if name.lower() == "content-length" else default

    def read(self, amount=None):
        if self.offset >= len(self.body):
            return b""
        size = min(amount or self.chunk_size, self.chunk_size)
        chunk = self.body[self.offset:self.offset + size]
        self.offset += len(chunk)
        return chunk


class NetworkSafetyTests(unittest.TestCase):
    def setUp(self):
        _FakeConnection.responses = []
        _FakeConnection.instances = []

    def test_stream_limited_writes_all_chunks_without_buffering_result(self):
        response = _ChunkedBody(b"streamed body", chunk_size=2)
        output = io.BytesIO()
        size = net.stream_limited(response, output, 100)
        self.assertEqual(size, len(b"streamed body"))
        self.assertEqual(output.getvalue(), b"streamed body")

    def test_stream_limited_rejects_over_limit(self):
        response = _ChunkedBody(b"x" * 20, content_length=20, chunk_size=4)
        output = io.BytesIO()
        with self.assertRaises(urllib.error.URLError):
            net.stream_limited(response, output, 10)
        self.assertLessEqual(len(output.getvalue()), 10)

    def test_read_limited_collects_partial_reads_until_eof(self):
        response = _ChunkedBody(b"complete response", chunk_size=2)
        self.assertEqual(net.read_limited(response, 100), b"complete response")

    def test_read_limited_rejects_declared_oversized_response(self):
        response = _ChunkedBody(b"small", content_length=500)
        with self.assertRaises(urllib.error.URLError):
            net.read_limited(response, 10)

    def test_read_limited_rejects_actual_oversized_response(self):
        response = _ChunkedBody(b"x" * 20, content_length=20, chunk_size=4)
        with self.assertRaises(urllib.error.URLError):
            net.read_limited(response, 10)

    def test_read_limited_rejects_truncated_response(self):
        response = _ChunkedBody(b"short", content_length=10, chunk_size=2)
        with self.assertRaises(urllib.error.URLError):
            net.read_limited(response, 100)

    @patch("engine.net.socket.getaddrinfo")
    def test_rejects_loopback_and_private_addresses(self, getaddrinfo):
        for address in ("127.0.0.1", "10.1.2.3", "192.168.1.10", "::1", "fc00::1"):
            with self.subTest(address=address):
                getaddrinfo.return_value = [_dns_record(address)]
                with self.assertRaises(urllib.error.URLError):
                    net._resolve_public_ip("example.test", 443)

    @patch("engine.net.socket.getaddrinfo")
    def test_rejects_mixed_public_and_private_dns_answers(self, getaddrinfo):
        getaddrinfo.return_value = [
            _dns_record("8.8.8.8"),
            _dns_record("10.0.0.8"),
        ]
        with self.assertRaises(urllib.error.URLError):
            net._resolve_public_ip("mixed.example", 443)

    @patch("engine.net.socket.getaddrinfo")
    def test_accepts_public_dns_answer(self, getaddrinfo):
        getaddrinfo.return_value = [_dns_record("8.8.8.8")]
        self.assertEqual(net._resolve_public_ip("example.test", 443), "8.8.8.8")

    @patch("engine.net._resolve_public_ip")
    @patch("engine.net._PinnedHTTPSConnection", _FakeConnection)
    def test_blocks_https_downgrade_redirect(self, resolve_ip):
        _FakeConnection.responses = [
            _FakeResponse(302, {"Location": "http://127.0.0.1/admin"})
        ]
        request = urllib.request.Request("https://example.test/start")
        with self.assertRaises(urllib.error.URLError):
            net.open_request(request)
        resolve_ip.assert_called_once()

    @patch("engine.net._resolve_public_ip", return_value="8.8.8.8")
    @patch("engine.net._PinnedHTTPConnection", _FakeConnection)
    def test_cross_origin_redirect_drops_credentials(self, _resolve_ip):
        _FakeConnection.responses = [
            _FakeResponse(302, {"Location": "http://other.example/final"}),
            _FakeResponse(200),
        ]
        request = urllib.request.Request(
            "http://first.example/start",
            headers={"Authorization": "Bearer secret", "Cookie": "session=secret"},
        )
        with net.open_request(request) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.geturl(), "http://other.example/final")
        self.assertEqual(len(_FakeConnection.instances), 2)
        final_headers = _FakeConnection.instances[1].headers
        self.assertNotIn("authorization", final_headers)
        self.assertNotIn("cookie", final_headers)

    def test_rejects_non_http_scheme(self):
        request = urllib.request.Request("file:///etc/passwd")
        with self.assertRaises(urllib.error.URLError):
            net.open_request(request)

    @patch("engine.net._resolve_public_ip", return_value="8.8.8.8")
    @patch("engine.net._PinnedHTTPSConnection", _FakeConnection)
    def test_http_error_body_is_capped(self, _resolve_ip):
        _FakeConnection.responses = [_FakeResponse(500, body=b"x" * (128 * 1024))]
        request = urllib.request.Request("https://example.test/failure")
        with self.assertRaises(urllib.error.HTTPError) as raised:
            net.open_request(request)
        self.assertEqual(len(raised.exception.read()), 64 * 1024)

    @patch("engine.net.socket.getaddrinfo", return_value=[_dns_record("127.0.0.1")])
    def test_public_url_preflight_rejects_private_media_host(self, _getaddrinfo):
        with self.assertRaises(urllib.error.URLError):
            net.validate_public_url("https://127.0.0.1/private.mp4")

    @patch("engine.net.socket.getaddrinfo", return_value=[_dns_record("8.8.8.8")])
    def test_public_url_preflight_accepts_public_media_host(self, _getaddrinfo):
        self.assertEqual(
            net.validate_public_url("https://media.example/video.mp4"),
            "https://media.example/video.mp4",
        )


if __name__ == "__main__":
    unittest.main()
