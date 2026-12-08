import json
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


if __name__ == "__main__":
    unittest.main()
