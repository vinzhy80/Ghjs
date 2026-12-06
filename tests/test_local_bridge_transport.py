import json
import unittest
from unittest.mock import patch

from engine.studio_cli import call_bridge


class FakeResponse:
    def __init__(self, status=200, body=b'{"status":"ok"}'):
        self.status = status
        self.body = body
        self.offset = 0

    def getheader(self, name, default=None):
        if name.lower() == "content-length":
            return str(len(self.body))
        return default

    def read(self, amount=None):
        if self.offset >= len(self.body):
            return b""
        size = amount or len(self.body)
        chunk = self.body[self.offset:self.offset + size]
        self.offset += len(chunk)
        return chunk


class FakeConnection:
    instances = []
    next_response = None

    def __init__(self, host, port, timeout=None):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.request_args = None
        self.closed = False
        self.response = self.next_response
        self.instances.append(self)

    def request(self, method, path, body=None, headers=None):
        self.request_args = (method, path, body, headers or {})

    def getresponse(self):
        return self.response

    def close(self):
        self.closed = True


class LocalBridgeTransportTests(unittest.TestCase):
    def setUp(self):
        FakeConnection.instances = []
        FakeConnection.next_response = FakeResponse()

    @patch("engine.studio_cli.http.client.HTTPConnection", FakeConnection)
    @patch.dict("os.environ", {"BRIDGE_PORT": "18950", "BRIDGE_AUTH_TOKEN": "test-token"})
    def test_bridge_connects_only_to_loopback_and_parses_json(self):
        result = call_bridge("POST", "/workspaces", {"name": "demo"})
        self.assertEqual(result, {"status": "ok"})
        connection = FakeConnection.instances[0]
        self.assertEqual(connection.host, "127.0.0.1")
        self.assertEqual(connection.port, 18950)
        self.assertEqual(connection.request_args[0:2], ("POST", "/workspaces"))
        self.assertEqual(connection.request_args[3]["X-ContentStudio-Token"], "test-token")
        self.assertTrue(connection.closed)

    @patch("engine.studio_cli.http.client.HTTPConnection", FakeConnection)
    def test_bridge_does_not_follow_redirects(self):
        FakeConnection.next_response = FakeResponse(status=302, body=b"")
        self.assertIsNone(call_bridge("GET", "/workspaces"))
        self.assertEqual(len(FakeConnection.instances), 1)
        self.assertTrue(FakeConnection.instances[0].closed)

    def test_bridge_rejects_absolute_and_backslash_paths_before_connecting(self):
        with patch("engine.studio_cli.http.client.HTTPConnection", FakeConnection):
            self.assertIsNone(call_bridge("GET", "http://127.0.0.1/admin"))
            self.assertIsNone(call_bridge("GET", "//evil.example/path"))
            self.assertIsNone(call_bridge("GET", "/\\\\evil.example/path"))
        self.assertEqual(FakeConnection.instances, [])

    @patch("engine.studio_cli.http.client.HTTPConnection", FakeConnection)
    @patch.dict("os.environ", {"BRIDGE_PORT": "99999"})
    def test_bridge_rejects_invalid_port(self):
        self.assertIsNone(call_bridge("GET", "/workspaces"))
        self.assertEqual(FakeConnection.instances, [])


if __name__ == "__main__":
    unittest.main()
