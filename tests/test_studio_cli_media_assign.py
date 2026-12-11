import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from engine import studio_cli


class StudioCliMediaAssignmentTests(unittest.TestCase):
    def test_current_media_fetcher_project_file_response_is_assigned_to_scene(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "demo"
            assets = workspace / "assets"
            assets.mkdir(parents=True)
            media = assets / "sample.mp4"
            media.write_bytes(b"media")
            project = {"scenes": [{"visual": None}]}
            saved = []

            def save_project(name, value):
                saved.append(json.loads(json.dumps(value)))
                return True

            downloader = SimpleNamespace(
                returncode=0,
                stdout=json.dumps({"status": "ok", "file": "/tmp/library/sample.mp4", "projectFile": str(media)}),
                stderr="",
            )
            with patch.object(studio_cli, "get_workspace_dir", return_value=str(workspace)), \
                 patch.object(studio_cli, "read_project_json", return_value=project), \
                 patch.object(studio_cli, "write_project_json", side_effect=save_project), \
                 patch.object(studio_cli.subprocess, "run", return_value=downloader) as run, \
                 patch.object(studio_cli, "emit_step"), \
                 patch.object(studio_cli, "emit_ui_sync") as sync:
                result = studio_cli.cmd_media_assign("demo", 0, "https://example.com/sample.mp4")

            self.assertEqual(result, {"status": "ok", "scene_index": 0, "visual": "assets/sample.mp4"})
            self.assertEqual(saved[-1]["scenes"][0]["visual"], "assets/sample.mp4")
            self.assertEqual(run.call_args.kwargs["timeout"], 300)
            sync.assert_called_once_with("project", "demo")

    def test_invalid_scene_index_is_rejected_before_network_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "demo"
            workspace.mkdir()
            with patch.object(studio_cli, "get_workspace_dir", return_value=str(workspace)), \
                 patch.object(studio_cli, "read_project_json", return_value={"scenes": [{}]}), \
                 patch.object(studio_cli.subprocess, "run") as run, \
                 patch.object(studio_cli, "emit_step"):
                result = studio_cli.cmd_media_assign("demo", 3, "https://example.com/sample.mp4")

            self.assertEqual(result["status"], "error")
            self.assertIn("di luar jumlah adegan", result["message"])
            run.assert_not_called()

    def test_path_with_workspace_name_prefix_is_rejected_as_external(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "demo"
            external = Path(tmp) / "demo-escape"
            workspace.mkdir()
            external.mkdir()
            media = external / "escape.mp4"
            media.write_bytes(b"outside")
            project = {"scenes": [{}]}
            downloader = SimpleNamespace(
                returncode=0,
                stdout=json.dumps({"status": "ok", "projectFile": str(media)}),
                stderr="",
            )
            with patch.object(studio_cli, "get_workspace_dir", return_value=str(workspace)), \
                 patch.object(studio_cli, "read_project_json", return_value=project), \
                 patch.object(studio_cli, "write_project_json") as save, \
                 patch.object(studio_cli.subprocess, "run", return_value=downloader), \
                 patch.object(studio_cli, "emit_step"), \
                 patch.object(studio_cli, "emit_ui_sync"):
                result = studio_cli.cmd_media_assign("demo", 0, "https://example.com/escape.mp4")

            self.assertEqual(result["status"], "error")
            self.assertIn("di luar workspace", result["message"])
            save.assert_not_called()

    def test_downloader_library_file_is_not_mistaken_for_project_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "demo"
            library = Path(tmp) / "library"
            workspace.mkdir()
            library.mkdir()
            media = library / "sample.mp4"
            media.write_bytes(b"library")
            project = {"scenes": [{}]}
            downloader = SimpleNamespace(
                returncode=0,
                stdout=json.dumps({"status": "ok", "file": str(media)}),
                stderr="",
            )
            with patch.object(studio_cli, "get_workspace_dir", return_value=str(workspace)), \
                 patch.object(studio_cli, "read_project_json", return_value=project), \
                 patch.object(studio_cli, "write_project_json") as save, \
                 patch.object(studio_cli.subprocess, "run", return_value=downloader), \
                 patch.object(studio_cli, "emit_step"), \
                 patch.object(studio_cli, "emit_ui_sync"):
                result = studio_cli.cmd_media_assign("demo", 0, "https://example.com/sample.mp4")

            self.assertEqual(result["status"], "error")
            self.assertIn("path hasil unduhan", result["message"])
            save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
