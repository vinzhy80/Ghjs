import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import studio_cli


class StudioCliTtsBridgeTests(unittest.TestCase):
    def _workspace(self, root):
        workspace = Path(root) / "demo"
        (workspace / "audio").mkdir(parents=True)
        return workspace

    def test_voice_generation_uses_pinned_bridge_route_and_persists_validated_mp3(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = self._workspace(tmp)
            output = workspace / "audio" / "tts_123.mp3"
            output.write_bytes(b"valid-test-mp3")
            project = {
                "scenes": [
                    {"narration": "one two", "duration": 2.5},
                    {"narration": "three four five six", "duration": 4.0},
                ],
                "audio": {"vo_file": None, "bgm_volume": 0.18},
            }
            saved = []
            response = {
                "status": "ok",
                "file": {
                    "name": "tts_123.mp3",
                    "rel_path": "audio/tts_123.mp3",
                    "size": output.stat().st_size,
                },
            }

            def save_project(name, payload):
                saved.append(json.loads(json.dumps(payload)))
                return True

            with patch.object(studio_cli, "get_workspace_dir", return_value=str(workspace)), \
                 patch.object(studio_cli, "read_project_json", return_value=project), \
                 patch.object(studio_cli, "write_project_json", side_effect=save_project), \
                 patch.object(studio_cli, "call_bridge", return_value=response) as bridge, \
                 patch.object(studio_cli, "probe_audio_duration", return_value=12.5), \
                 patch.object(studio_cli.subprocess, "run") as subprocess_run, \
                 patch.object(studio_cli, "emit_step"), \
                 patch.object(studio_cli, "emit_ui_sync") as ui_sync:
                result = studio_cli.cmd_voice_generate("demo", "brian", "A short narration.")

            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["vo_file"], "audio/tts_123.mp3")
            self.assertEqual(result["duration"], 12.5)
            self.assertEqual(result["voice"], "en-US-BrianMultilingualNeural")
            bridge.assert_called_once_with(
                "POST",
                "/tts",
                {
                    "workspace": "demo",
                    "text": "A short narration.",
                    "voice": "en-US-BrianMultilingualNeural",
                    "rate": "+0%",
                    "pitch": "+0Hz",
                },
                timeout=300.0,
            )
            subprocess_run.assert_not_called()
            self.assertEqual(saved[-1]["audio"]["vo_file"], "audio/tts_123.mp3")
            self.assertEqual(saved[-1]["stage"], "audio")
            self.assertEqual(sum(s["duration"] for s in saved[-1]["scenes"]), 12.5)
            ui_sync.assert_called_once_with("project", "demo")

    def test_legacy_indonesian_voice_name_uses_the_same_bridge_fallback(self):
        self.assertEqual(
            studio_cli.normalize_bridge_tts_voice("id-ID-ArdiNeural"),
            "en-US-BrianMultilingualNeural",
        )
        self.assertEqual(
            studio_cli.normalize_bridge_tts_voice("fr-FR-RemyMultilingualNeural"),
            "fr-FR-RemyMultilingualNeural",
        )

    def test_bridge_dependency_failure_is_returned_without_project_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = self._workspace(tmp)
            project = {"scenes": [{"narration": "hello"}], "audio": {"vo_file": None}}
            with patch.object(studio_cli, "get_workspace_dir", return_value=str(workspace)), \
                 patch.object(studio_cli, "read_project_json", return_value=project), \
                 patch.object(studio_cli, "write_project_json") as save, \
                 patch.object(studio_cli, "call_bridge", return_value={
                     "status": "error",
                     "error": "Edge TTS 7.4.2 tidak dapat dipasang atau diverifikasi",
                 }), patch.object(studio_cli, "emit_step"):
                result = studio_cli.cmd_voice_generate("demo", text="hello")

            self.assertEqual(result["status"], "error")
            self.assertIn("7.4.2", result["message"])
            save.assert_not_called()

    def test_invalid_bridge_audio_path_is_rejected_without_project_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = self._workspace(tmp)
            project = {"scenes": [{"narration": "hello"}], "audio": {"vo_file": None}}
            with patch.object(studio_cli, "get_workspace_dir", return_value=str(workspace)), \
                 patch.object(studio_cli, "read_project_json", return_value=project), \
                 patch.object(studio_cli, "write_project_json") as save, \
                 patch.object(studio_cli, "call_bridge", return_value={
                     "status": "ok",
                     "file": {
                         "name": "tts_123.mp3",
                         "rel_path": "../outside.mp3",
                         "size": 20,
                     },
                 }), patch.object(studio_cli, "emit_step"):
                result = studio_cli.cmd_voice_generate("demo", text="hello")

            self.assertEqual(result["status"], "error")
            self.assertIn("Path audio", result["message"])
            save.assert_not_called()

    def test_bridge_output_must_be_a_regular_nonempty_file_with_matching_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = self._workspace(tmp)
            output = workspace / "audio" / "tts_123.mp3"
            output.write_bytes(b"short")
            project = {"scenes": [{"narration": "hello"}], "audio": {"vo_file": None}}
            with patch.object(studio_cli, "get_workspace_dir", return_value=str(workspace)), \
                 patch.object(studio_cli, "read_project_json", return_value=project), \
                 patch.object(studio_cli, "write_project_json") as save, \
                 patch.object(studio_cli, "call_bridge", return_value={
                     "status": "ok",
                     "file": {
                         "name": "tts_123.mp3",
                         "rel_path": "audio/tts_123.mp3",
                         "size": 99,
                     },
                 }), patch.object(studio_cli, "probe_audio_duration") as probe, \
                 patch.object(studio_cli, "emit_step"):
                result = studio_cli.cmd_voice_generate("demo", text="hello")

            self.assertEqual(result["status"], "error")
            self.assertIn("Ukuran file TTS", result["message"])
            self.assertFalse(output.exists(), "Invalid generated audio must be removed")
            probe.assert_not_called()
            save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
