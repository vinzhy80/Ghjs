import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import llm_hub


TOKEN = "C" * 43


class FakeResponse:
    def __init__(self, status=200, payload=None):
        self.status = status
        self._payload = payload or b""

    def read(self, size=-1):
        return self._payload[:size]


class FakeConnection:
    def __init__(self, host, port, timeout=0, response=None):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.response = response or FakeResponse(
            200,
            json.dumps({"status": "ok", "version": "2026.12.08"}).encode("utf-8"),
        )
        self.request_args = None
        self.closed = False

    def request(self, method, path, body=None, headers=None):
        self.request_args = (method, path, body, headers or {})

    def getresponse(self):
        return self.response

    def close(self):
        self.closed = True


class AgentYtDlpBridgeBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.path = self.home / ".cache" / "bin" / "yt-dlp"

    def test_existing_executable_does_not_consume_bridge_credential(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        self.path.chmod(0o755)
        def no_token():
            self.fail("token must not be consumed when yt-dlp already exists")
        with patch.dict(os.environ, {"HOME": str(self.home)}):
            resolved = llm_hub._ensure_agent_ytdlp_ready(token_reader=no_token)
        self.assertEqual(resolved, str(self.path))

    def test_missing_binary_requests_authenticated_bridge_update_without_exporting_token(self):
        connections = []

        def bridge_update(host, port, timeout):
            self.path.parent.mkdir(parents=True)
            self.path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            self.path.chmod(0o755)
            connection = FakeConnection(host, port, timeout=timeout)
            connections.append(connection)
            return connection

        with patch.dict(
            os.environ,
            {"HOME": str(self.home), "BRIDGE_PORT": "18950", "CONTENT_STUDIO_BRIDGE_TOKEN": ""},
        ):
            resolved = llm_hub._ensure_agent_ytdlp_ready(
                token_reader=lambda: TOKEN,
                connection_factory=bridge_update,
            )
            self.assertEqual(os.environ.get("CONTENT_STUDIO_BRIDGE_TOKEN"), "")
        self.assertEqual(resolved, str(self.path))
        self.assertEqual(len(connections), 1)
        connection = connections[0]
        self.assertEqual(connection.host, "127.0.0.1")
        self.assertEqual(connection.port, 18950)
        self.assertEqual(connection.timeout, 100)
        self.assertEqual(connection.request_args[0:3], ("POST", "/media/update-ytdlp", b""))
        self.assertEqual(connection.request_args[3]["Authorization"], "Bearer " + TOKEN)
        self.assertTrue(connection.closed)

    def test_missing_bridge_token_fails_closed_without_network_request(self):
        called = []
        with patch.dict(os.environ, {"HOME": str(self.home)}):
            with self.assertRaisesRegex(RuntimeError, "autentikasi Bridge"):
                llm_hub._ensure_agent_ytdlp_ready(
                    token_reader=lambda: None,
                    connection_factory=lambda *args, **kwargs: called.append(args),
                )
        self.assertEqual(called, [])

    def test_bridge_http_error_is_not_reported_as_installed(self):
        connection = FakeConnection("127.0.0.1", 18950, response=FakeResponse(401, b"unauthorized"))
        with patch.dict(os.environ, {"HOME": str(self.home)}):
            with self.assertRaisesRegex(RuntimeError, "gagal menyiapkan yt-dlp"):
                llm_hub._ensure_agent_ytdlp_ready(
                    token_reader=lambda: TOKEN,
                    connection_factory=lambda *args, **kwargs: connection,
                )
        self.assertTrue(connection.closed)
        self.assertFalse(self.path.exists())

    def test_invalid_bridge_version_is_rejected(self):
        connection = FakeConnection(
            "127.0.0.1",
            18950,
            response=FakeResponse(200, json.dumps({"status": "ok", "version": "unknown"}).encode()),
        )
        with patch.dict(os.environ, {"HOME": str(self.home)}):
            with self.assertRaisesRegex(RuntimeError, "versi yt-dlp yang valid"):
                llm_hub._ensure_agent_ytdlp_ready(
                    token_reader=lambda: TOKEN,
                    connection_factory=lambda *args, **kwargs: connection,
                )
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
