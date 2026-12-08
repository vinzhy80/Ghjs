import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import usage_tracker


class UsageLedgerPersistenceTests(unittest.TestCase):
    def test_save_uses_atomic_replace_and_persists_valid_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "usage.json")
            ledger = usage_tracker.default_ledger()
            ledger["providers"]["gemini"] = {"requests_today": 3}
            with patch("engine.usage_tracker.get_ledger_path", return_value=path):
                self.assertTrue(usage_tracker.save_ledger(ledger))
            self.assertEqual(json.loads(Path(path).read_text())["providers"]["gemini"]["requests_today"], 3)
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])

    def test_corrupt_existing_ledger_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "usage.json"
            original = "{ definitely not valid json"
            path.write_text(original)
            with patch("engine.usage_tracker.get_ledger_path", return_value=str(path)):
                self.assertFalse(usage_tracker.save_ledger(usage_tracker.default_ledger()))
            self.assertEqual(path.read_text(), original)
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])

    def test_record_usage_reports_persistence_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "usage.json"
            path.write_text("{ damaged ledger")
            with patch("engine.usage_tracker.get_ledger_path", return_value=str(path)):
                with self.assertRaisesRegex(OSError, "could not be persisted"):
                    usage_tracker.record_usage("gemini", requests=1)
            self.assertEqual(path.read_text(), "{ damaged ledger")

    def test_failed_write_does_not_leave_temporary_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "usage.json")
            with patch("engine.usage_tracker.get_ledger_path", return_value=path), patch(
                "engine.usage_tracker.os.replace", side_effect=OSError("disk full")
            ):
                self.assertFalse(usage_tracker.save_ledger(usage_tracker.default_ledger()))
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
