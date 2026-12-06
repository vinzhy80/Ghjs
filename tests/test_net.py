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

    def read(self, _amount=None):
        return self._body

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


class NetworkSafetyTests(unittest.TestCase):
    def setUp(self):
        _FakeConnection.responses = []
        _FakeConnection.instances = []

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
