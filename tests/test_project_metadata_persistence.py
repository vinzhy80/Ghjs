import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import studio_cli


class ProjectMetadataPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.workspace = Path(self.temp_dir.name)
        self.project_file = self.workspace / "project.json"
        self.workspace_patch = patch(
            "engine.studio_cli.get_workspace_dir",
            return_value=str(self.workspace),
        )
        self.workspace_patch.start()
        self.addCleanup(self.workspace_patch.stop)

    def test_workspace_path_rejects_traversal_and_symlink_escape(self):
        self.workspace_patch.stop()
        root = Path(self.temp_dir.name) / "workspace-root"
        root.mkdir()
        with patch("engine.workspace_paths.get_workspaces_dir", return_value=str(root)):
            for invalid in (".", "..", "../outside", "folder\\child"):
                with self.assertRaises(ValueError):
                    studio_cli.get_workspace_dir(invalid)

            outside = Path(self.temp_dir.name) / "outside-workspace"
            outside.mkdir()
            (root / "linked").symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symlink"):
                studio_cli.get_workspace_dir("linked")

            real_workspace = root / "real-workspace"
            real_workspace.mkdir()
            (root / "alias").symlink_to(real_workspace, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symlink"):
                studio_cli.get_workspace_dir("alias")

        actual_root = Path(self.temp_dir.name) / "actual-workspaces"
        actual_root.mkdir()
        linked_root = Path(self.temp_dir.name) / "linked-workspaces"
        linked_root.symlink_to(actual_root, target_is_directory=True)
        with patch("engine.workspace_paths.get_workspaces_dir", return_value=str(linked_root)):
            with self.assertRaisesRegex(ValueError, "Root ContentStudio"):
                studio_cli.get_workspace_dir("project")

    def test_project_create_does_not_continue_after_bridge_conflict(self):
        original = {"name": "sample", "scenes": [{"title": "preserve"}]}
        self.project_file.write_text(json.dumps(original), encoding="utf-8")
        with patch("engine.studio_cli.call_bridge", return_value={
            "status": "error", "error": "Workspace already exists"
        }):
            with self.assertRaisesRegex(RuntimeError, "already exists"):
                studio_cli.cmd_project_create("sample")
        self.assertEqual(json.loads(self.project_file.read_text(encoding="utf-8")), original)

    def test_project_delete_does_not_remove_workspace_after_bridge_refusal(self):
        self.project_file.write_text(json.dumps({"name": "sample"}), encoding="utf-8")
        with patch("engine.studio_cli.call_bridge", return_value={
            "status": "error", "error": "Render in progress"
        }):
            with self.assertRaisesRegex(RuntimeError, "Render in progress"):
                studio_cli.cmd_project_delete("sample")
        self.assertTrue(self.workspace.exists())
        self.assertTrue(self.project_file.exists())

    def test_missing_metadata_uses_new_project_defaults(self):
        project = studio_cli.read_project_json("sample")
        self.assertEqual(project["name"], "sample")
        self.assertEqual(project["scenes"], [])
        self.assertEqual(project["aspect_ratio"], "9:16")

    def test_malformed_existing_metadata_fails_closed(self):
        self.project_file.write_text('{"scenes": [', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "metadata rusak"):
            studio_cli.read_project_json("sample")

    def test_non_object_existing_metadata_fails_closed(self):
        self.project_file.write_text("[]", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "harus object JSON"):
            studio_cli.read_project_json("sample")

    def test_inaccessible_metadata_is_not_treated_as_missing(self):
        with patch("engine.studio_cli.os.lstat", side_effect=PermissionError("permission denied")):
            with self.assertRaisesRegex(ValueError, "tidak dapat diperiksa"):
                studio_cli.read_project_json("sample")
            with self.assertRaisesRegex(ValueError, "tidak dapat diperiksa"):
                studio_cli.write_project_json("sample", {"scenes": []})

    def test_write_refuses_to_overwrite_corrupt_metadata(self):
        original = '{"title":"recover me",'
        self.project_file.write_text(original, encoding="utf-8")
        with self.assertRaises(ValueError):
            studio_cli.write_project_json("sample", {"scenes": []})
        self.assertEqual(self.project_file.read_text(encoding="utf-8"), original)

    def test_write_persists_valid_metadata_without_mutating_input(self):
        payload = {"scenes": [{"title": "Forest"}], "aspect_ratio": "16:9"}
        result = studio_cli.write_project_json("sample", payload)
        self.assertTrue(result)
        self.assertNotIn("name", payload)
        stored = json.loads(self.project_file.read_text(encoding="utf-8"))
        self.assertEqual(stored["name"], "sample")
        self.assertEqual(stored["scenes"], payload["scenes"])
        self.assertEqual(stored["aspect_ratio"], "16:9")




    def _run_voice_generation(self, probe_payload=None, probe_returncode=0, existing_audio=None):
        audio_dir = self.workspace / "audio"
        audio_dir.mkdir(exist_ok=True)
        previous_output = audio_dir / "vo.mp3"
        if existing_audio is not None:
            previous_output.write_bytes(existing_audio)
        generated_output = audio_dir / "tts_123.mp3"

        valid_probe = probe_payload or {
            "format": {"duration": "3.25"},
            "streams": [{
                "codec_type": "audio",
                "codec_name": "mp3",
                "sample_rate": "24000",
                "channels": 1,
            }],
        }

        def fake_bridge(method, route, payload, timeout=10.0):
            self.assertEqual(method, "POST")
            self.assertEqual(route, "/tts")
            self.assertEqual(payload["workspace"], "sample")
            self.assertEqual(payload["voice"], "en-US-BrianMultilingualNeural")
            generated_output.write_bytes(b"fake-mp3")
            return {
                "status": "ok",
                "file": {
                    "name": generated_output.name,
                    "rel_path": "audio/" + generated_output.name,
                    "size": generated_output.stat().st_size,
                },
            }

        def fake_run(command, **kwargs):
            return subprocess.CompletedProcess(
                command,
                probe_returncode,
                json.dumps(valid_probe),
                "simulated ffprobe failure" if probe_returncode else "",
            )

        with patch("engine.studio_cli.call_bridge", side_effect=fake_bridge):
            with patch("engine.studio_cli.subprocess.run", side_effect=fake_run):
                with patch("engine.studio_cli.get_ffprobe_bin", return_value="ffprobe"):
                    with patch("engine.studio_cli.emit_step"):
                        with patch("engine.studio_cli.emit_ui_sync"):
                            result = studio_cli.cmd_voice_generate("sample", text="A forest at dawn")
        return result, generated_output, audio_dir, previous_output

    def test_voice_generation_validates_mp3_and_uses_actual_duration(self):
        result, output, audio_dir, _previous = self._run_voice_generation()
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["duration"], 3.25)
        self.assertEqual(output.read_bytes(), b"fake-mp3")
        self.assertEqual([p.name for p in audio_dir.iterdir()], ["tts_123.mp3"])
        saved = json.loads(self.project_file.read_text(encoding="utf-8"))
        self.assertEqual(saved["audio"]["vo_file"], "audio/tts_123.mp3")
        self.assertEqual(saved["stage"], "audio")

    def test_voice_generation_fails_closed_when_ffprobe_fails(self):
        result, output, audio_dir, previous = self._run_voice_generation(
            probe_returncode=19,
            existing_audio=b"old-valid-vo",
        )
        self.assertEqual(result["status"], "error")
        self.assertIn("FFprobe gagal", result["message"])
        self.assertEqual(previous.read_bytes(), b"old-valid-vo")
        self.assertFalse(output.exists())
        self.assertEqual([p.name for p in audio_dir.iterdir()], ["vo.mp3"])

    def test_voice_generation_rejects_file_without_audio_stream(self):
        result, output, audio_dir, _previous = self._run_voice_generation(
            probe_payload={"format": {"duration": "3.25"}, "streams": []}
        )
        self.assertEqual(result["status"], "error")
        self.assertIn("audio stream", result["message"])
        self.assertFalse(output.exists())
        self.assertEqual(list(audio_dir.iterdir()), [])

    def test_voice_generation_rejects_non_object_ffprobe_json(self):
        result, output, audio_dir, _previous = self._run_voice_generation(probe_payload=["invalid-shape"])
        self.assertEqual(result["status"], "error")
        self.assertIn("metadata audio", result["message"])
        self.assertFalse(output.exists())
        self.assertEqual(list(audio_dir.iterdir()), [])

    def test_atomic_write_failure_preserves_existing_metadata_and_cleans_temp(self):
        original = {"name": "sample", "scenes": [{"title": "Keep"}]}
        self.project_file.write_text(json.dumps(original), encoding="utf-8")
        before = self.project_file.read_text(encoding="utf-8")
        with patch("engine.studio_cli.os.replace", side_effect=OSError("simulated replace failure")):
            self.assertFalse(studio_cli.write_json_file(str(self.project_file), {"scenes": []}))
        self.assertEqual(self.project_file.read_text(encoding="utf-8"), before)
        self.assertEqual(list(self.workspace.iterdir()), [self.project_file])

    def test_mutator_does_not_report_success_when_project_write_fails(self):
        initial = {"scenes": [{"title": "Forest", "prompt": "old"}]}
        studio_cli.write_project_json("sample", initial)
        before = self.project_file.read_text(encoding="utf-8")
        with patch.object(studio_cli, "write_json_file", return_value=False):
            with patch.object(studio_cli, "emit_ui_sync") as emit_sync:
                with self.assertRaisesRegex(OSError, "Gagal menyimpan project metadata"):
                    studio_cli.cmd_scene_set_prompt("sample", 0, "new prompt")
                emit_sync.assert_not_called()
        self.assertEqual(self.project_file.read_text(encoding="utf-8"), before)


    def test_project_metadata_symlink_is_rejected(self):
        outside = Path(self.temp_dir.name) / "outside-project.json"
        outside.write_text(json.dumps({"secret": "outside"}), encoding="utf-8")
        self.project_file.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "symlink"):
            studio_cli.read_project_json("sample")
        with self.assertRaisesRegex(ValueError, "symlink"):
            studio_cli.write_project_json("sample", {"scenes": []})
        self.assertEqual(json.loads(outside.read_text(encoding="utf-8")), {"secret": "outside"})


if __name__ == "__main__":
    unittest.main()
