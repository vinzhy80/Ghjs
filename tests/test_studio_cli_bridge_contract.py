import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from engine import studio_cli


TOKEN = "A" * 43


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def read(self):
        return self.payload


class StudioCliBridgeContractTests(unittest.TestCase):
    def test_call_bridge_sends_bearer_token(self):
        captured = {}

        def fake_urlopen(request, timeout):
            captured["authorization"] = request.get_header("Authorization")
            captured["timeout"] = timeout
            return FakeResponse({"status": "ok", "workspaces": []})

        with patch.object(studio_cli, "BRIDGE_AUTH_TOKEN", TOKEN), patch.object(
            studio_cli.urllib.request, "urlopen", side_effect=fake_urlopen
        ):
            result = studio_cli.call_bridge("GET", "/workspaces")

        self.assertEqual(captured["authorization"], f"Bearer {TOKEN}")
        self.assertEqual(captured["timeout"], 10.0)
        self.assertEqual(result, {"status": "ok", "workspaces": []})

    def test_call_bridge_refuses_to_send_request_without_token(self):
        with patch.object(studio_cli, "BRIDGE_AUTH_TOKEN", ""), patch.object(
            studio_cli.urllib.request, "urlopen"
        ) as urlopen:
            with self.assertRaisesRegex(RuntimeError, "Token autentikasi Bridge"):
                studio_cli.call_bridge("GET", "/workspaces")
        urlopen.assert_not_called()

    def test_call_bridge_preserves_http_auth_and_lifecycle_errors(self):
        body = json.dumps({"status": "error", "error": "Render in progress"}).encode()
        error = urllib.error.HTTPError(
            "http://127.0.0.1:18950/workspaces/demo",
            409,
            "Conflict",
            hdrs=None,
            fp=io.BytesIO(body),
        )
        with patch.object(studio_cli, "BRIDGE_AUTH_TOKEN", TOKEN), patch.object(
            studio_cli.urllib.request, "urlopen", side_effect=error
        ):
            result = studio_cli.call_bridge("DELETE", "/workspaces/demo")
        self.assertEqual(result, {"status": "error", "error": "Render in progress"})

    def test_transport_failure_is_distinguished_from_http_rejection(self):
        with patch.object(studio_cli, "BRIDGE_AUTH_TOKEN", TOKEN), patch.object(
            studio_cli.urllib.request, "urlopen", side_effect=urllib.error.URLError("offline")
        ):
            self.assertIsNone(studio_cli.call_bridge("GET", "/workspaces"))

    def test_delete_fails_closed_when_bridge_is_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "demo"
            workspace.mkdir()
            (workspace / "project.json").write_text('{"name":"demo"}', encoding="utf-8")
            with patch.object(studio_cli, "get_workspace_dir", return_value=str(workspace)), patch.object(
                studio_cli, "call_bridge", return_value=None
            ):
                with self.assertRaisesRegex(RuntimeError, "proyek tidak dihapus"):
                    studio_cli.cmd_project_delete("demo")
            self.assertTrue(workspace.exists())
            self.assertTrue((workspace / "project.json").exists())

    def test_delete_requires_exact_bridge_confirmation_and_never_deletes_locally(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "demo"
            workspace.mkdir()
            (workspace / "project.json").write_text('{"name":"demo"}', encoding="utf-8")
            with patch.object(studio_cli, "get_workspace_dir", return_value=str(workspace)), patch.object(
                studio_cli, "call_bridge", return_value={"status": "ok", "deleted": "other"}
            ):
                with self.assertRaisesRegex(RuntimeError, "tidak mengonfirmasi"):
                    studio_cli.cmd_project_delete("demo")
            self.assertTrue(workspace.exists())

    def test_delete_succeeds_only_after_bridge_acknowledges_workspace(self):
        with patch.object(
            studio_cli, "call_bridge", return_value={"status": "ok", "deleted": "demo"}
        ) as call_bridge, patch.object(studio_cli, "emit_step"), patch.object(
            studio_cli, "emit_ui_sync"
        ):
            result = studio_cli.cmd_project_delete("demo")
        call_bridge.assert_called_once_with("DELETE", "/workspaces/demo")
        self.assertEqual(result, {"status": "ok", "deleted": "demo"})

    def test_render_uses_canonical_route_and_requires_job_id(self):
        payloads = []
        def fake_call(method, path, payload):
            payloads.append((method, path, payload))
            return {"status": "ok", "job_id": "render_123"}

        with patch.object(
            studio_cli, "read_project_json",
            return_value={"aspect_ratio": "16:9", "resolution": "1920x1080", "format_scale": "long"},
        ), patch.object(studio_cli, "call_bridge", side_effect=fake_call), patch.object(
            studio_cli, "emit_step"
        ), patch.object(studio_cli, "emit_ui_sync"):
            result = studio_cli.cmd_render_start("demo project")

        self.assertEqual(result["job_id"], "render_123")
        self.assertEqual(payloads[0][0:2], ("POST", "/workspaces/demo%20project/render"))
        self.assertEqual(payloads[0][2]["aspect_ratio"], "16:9")
        self.assertTrue(payloads[0][2]["long_form"])

    def test_render_does_not_report_success_without_bridge_job(self):
        with patch.object(
            studio_cli, "read_project_json", return_value={"scenes": []}
        ), patch.object(studio_cli, "call_bridge", return_value=None), patch.object(
            studio_cli, "emit_step"
        ):
            with self.assertRaisesRegex(RuntimeError, "render tidak dimulai"):
                studio_cli.cmd_render_start("demo")

    def test_render_rejects_success_response_without_job_id(self):
        with patch.object(
            studio_cli, "read_project_json", return_value={"scenes": []}
        ), patch.object(
            studio_cli, "call_bridge", return_value={"status": "ok"}
        ), patch.object(studio_cli, "emit_step"):
            with self.assertRaisesRegex(RuntimeError, "job_id"):
                studio_cli.cmd_render_start("demo")


if __name__ == "__main__":
    unittest.main()
