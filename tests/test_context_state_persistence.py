import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import context_manager as cm


class ContextStatePersistenceTests(unittest.TestCase):
    def test_corrupt_context_state_is_preserved_and_never_reset(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "session_state.json"
            corrupt = "{ broken context state"
            path.write_text(corrupt, encoding="utf-8")
            with patch.object(cm, "session_state_path", return_value=str(path)):
                with self.assertRaisesRegex(RuntimeError, "rusak dan tidak akan direset otomatis"):
                    cm.load_state("session")
                self.assertFalse(cm.save_state({"working_memory": {}}, "session"))
            self.assertEqual(path.read_text(encoding="utf-8"), corrupt)

    def test_non_object_context_state_is_preserved(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "session_state.json"
            path.write_text("[]", encoding="utf-8")
            with patch.object(cm, "session_state_path", return_value=str(path)):
                with self.assertRaisesRegex(RuntimeError, "bukan objek JSON"):
                    cm.load_state("session")
                self.assertFalse(cm.save_state({"working_memory": {}}, "session"))
            self.assertEqual(path.read_text(encoding="utf-8"), "[]")

    def test_context_state_writes_atomically_with_private_permissions(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "session_state.json"
            with patch.object(cm, "session_state_path", return_value=str(path)):
                self.assertTrue(cm.save_state({"session_id": "session", "working_memory": {}}))
                loaded = cm.load_state("session")
            self.assertEqual(loaded["session_id"], "session")
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(list(Path(root).glob(".context-state-*.tmp")), [])

    def test_memory_updates_fail_loudly_when_persistence_fails(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "session_state.json"
            with patch.object(cm, "session_state_path", return_value=str(path)), \
                 patch.object(cm, "save_state", return_value=False):
                with self.assertRaisesRegex(RuntimeError, "Gagal menyimpan working memory"):
                    cm.refresh_working_memory("session", "", {"current_goal": "must persist"})
                with self.assertRaisesRegex(RuntimeError, "Gagal menyimpan riwayat konteks"):
                    cm.record_turn("user", "must persist", session_id="session")

    def test_context_state_write_does_not_follow_stale_temp_symlink(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "session_state.json"
            outside = Path(root) / "outside.txt"
            outside.write_text("keep this", encoding="utf-8")
            stale_temp = Path(f"{path}.{os.getpid()}.tmp")
            stale_temp.symlink_to(outside)
            with patch.object(cm, "session_state_path", return_value=str(path)):
                self.assertTrue(cm.save_state({"session_id": "session", "working_memory": {}}))
            self.assertEqual(outside.read_text(encoding="utf-8"), "keep this")
            self.assertTrue(stale_temp.is_symlink())


if __name__ == "__main__":
    unittest.main()
