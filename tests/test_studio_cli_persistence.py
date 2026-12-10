import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import studio_cli


class StudioCliPersistenceContractTests(unittest.TestCase):
    def test_strict_reader_returns_default_only_when_file_is_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.json"
            self.assertEqual(studio_cli.read_json_file_strict(str(missing), []), [])

    def test_strict_reader_rejects_corrupt_json_instead_of_returning_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "memory.json"
            target.write_text("{truncated", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "rusak/tidak dapat dibaca"):
                studio_cli.read_json_file_strict(str(target), [])

    def test_strict_reader_rejects_symlinked_persistent_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = Path(tmp) / "original.json"
            link = Path(tmp) / "linked.json"
            original.write_text("[]", encoding="utf-8")
            try:
                link.symlink_to(original)
            except (NotImplementedError, OSError):
                self.skipTest("Symlink creation is unavailable on this platform")
            with self.assertRaisesRegex(ValueError, "rusak/tidak dapat dibaca"):
                studio_cli.read_json_file_strict(str(link), [])

    def test_global_memory_add_reports_write_failure_and_never_emits_success_sync(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = str(Path(tmp) / "user_preferences.json")
            with patch.object(studio_cli, "get_global_memory_path", return_value=target), \
                 patch.object(studio_cli, "write_json_file", return_value=False), \
                 patch.object(studio_cli, "emit_step"), \
                 patch.object(studio_cli, "emit_ui_sync") as sync:
                with self.assertRaisesRegex(OSError, "Gagal menyimpan JSON persisten"):
                    studio_cli.cmd_memory_add("keep this preference")
            sync.assert_not_called()
            self.assertFalse(Path(target).exists())

    def test_project_memory_remove_reports_write_failure_and_preserves_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "demo"
            workspace.mkdir()
            target = workspace / "memory.json"
            original = '[{"id":"remove-me","note":"keep until persisted"}]'
            target.write_text(original, encoding="utf-8")
            with patch.object(studio_cli, "get_workspace_dir", return_value=str(workspace)), \
                 patch.object(studio_cli, "write_json_file", return_value=False), \
                 patch.object(studio_cli, "emit_step"), \
                 patch.object(studio_cli, "emit_ui_sync") as sync:
                with self.assertRaisesRegex(OSError, "Gagal menyimpan JSON persisten"):
                    studio_cli.cmd_memory_remove("remove-me", project="demo")
            sync.assert_not_called()
            self.assertEqual(target.read_text(encoding="utf-8"), original)

    def test_memory_add_refuses_to_replace_corrupt_existing_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "user_preferences.json"
            original = '{"partial":'
            target.write_text(original, encoding="utf-8")
            with patch.object(studio_cli, "get_global_memory_path", return_value=str(target)), \
                 patch.object(studio_cli, "write_json_file") as writer, \
                 patch.object(studio_cli, "emit_step"):
                with self.assertRaisesRegex(ValueError, "rusak/tidak dapat dibaca"):
                    studio_cli.cmd_memory_add("new preference")
            writer.assert_not_called()
            self.assertEqual(target.read_text(encoding="utf-8"), original)

    def test_channel_creation_fails_when_local_fallback_cannot_be_persisted(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = str(Path(tmp) / "channels.json")
            with patch.object(studio_cli, "call_bridge", return_value=None), \
                 patch.object(studio_cli, "get_channels_path", return_value=target), \
                 patch.object(studio_cli, "write_json_file", return_value=False), \
                 patch.object(studio_cli, "emit_step"), \
                 patch.object(studio_cli, "emit_ui_sync") as sync:
                with self.assertRaisesRegex(OSError, "Gagal menyimpan JSON persisten"):
                    studio_cli.cmd_channel_create("Example")
            sync.assert_not_called()
            self.assertFalse(Path(target).exists())

    def test_channel_creation_refuses_to_overwrite_corrupt_existing_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "channels.json"
            original = "[corrupt"
            target.write_text(original, encoding="utf-8")
            with patch.object(studio_cli, "call_bridge", return_value=None), \
                 patch.object(studio_cli, "get_channels_path", return_value=str(target)), \
                 patch.object(studio_cli, "write_json_file") as writer, \
                 patch.object(studio_cli, "emit_step"):
                with self.assertRaisesRegex(ValueError, "rusak/tidak dapat dibaca"):
                    studio_cli.cmd_channel_create("Example")
            writer.assert_not_called()
            self.assertEqual(target.read_text(encoding="utf-8"), original)


    def test_memory_remove_refuses_malformed_list_entries_without_dropping_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "user_preferences.json"
            original = '[{"id":"remove-me"},"malformed-entry"]'
            target.write_text(original, encoding="utf-8")
            with patch.object(studio_cli, "get_global_memory_path", return_value=str(target)), \
                 patch.object(studio_cli, "write_json_file") as writer, \
                 patch.object(studio_cli, "emit_step"):
                with self.assertRaisesRegex(ValueError, "Format memori global tidak valid"):
                    studio_cli.cmd_memory_remove("remove-me")
            writer.assert_not_called()
            self.assertEqual(target.read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
