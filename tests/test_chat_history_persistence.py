import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import operator


class ChatHistoryPersistenceTests(unittest.TestCase):
    def test_history_is_atomically_persisted_and_truncated(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "sessions" / "chat.json")
            history = [{"role": "user", "content": str(i)} for i in range(25)]
            with patch("engine.operator.get_workspace_session_path", return_value=path):
                self.assertTrue(operator.save_chat_history("demo", history))
            saved = json.loads(Path(path).read_text(encoding="utf-8"))
            self.assertEqual(len(saved), 20)
            self.assertEqual(saved[0]["content"], "5")
            self.assertEqual(list(Path(path).parent.glob("*.tmp")), [])

    def test_write_failure_is_reported_and_temp_file_cleaned(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "chat.json")
            with patch("engine.operator.get_workspace_session_path", return_value=path), patch(
                "engine.operator.os.replace", side_effect=OSError("disk full")
            ):
                self.assertFalse(operator.save_chat_history("demo", [{"role": "user", "content": "x"}]))
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
