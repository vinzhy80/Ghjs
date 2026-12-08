import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import usage_tracker


class UsageLedgerPersistenceTests(unittest.TestCase):
    def test_save_uses_unique_atomic_temporary_file_and_persists_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "usage.json")
            ledger = usage_tracker.default_ledger()
            with patch("engine.usage_tracker.get_ledger_path", return_value=path):
                self.assertTrue(usage_tracker.save_ledger(ledger))
            self.assertEqual(json.loads(Path(path).read_text())["providers"], {})
            self.assertEqual(list(Path(tmp).glob(".usage-ledger-*.tmp")), [])

    def test_corrupt_existing_ledger_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "usage.json"
            original = "{ damaged ledger"
            path.write_text(original, encoding="utf-8")
            with patch("engine.usage_tracker.get_ledger_path", return_value=str(path)):
                self.assertFalse(usage_tracker.save_ledger(usage_tracker.default_ledger()))
            self.assertEqual(path.read_text(encoding="utf-8"), original)
            self.assertEqual(list(Path(tmp).glob(".usage-ledger-*.tmp")), [])

    def test_record_usage_surfaces_failed_atomic_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "usage.json")
            with patch("engine.usage_tracker.get_ledger_path", return_value=path), patch(
                "engine.usage_tracker.os.replace", side_effect=OSError("disk full")
            ):
                with self.assertRaisesRegex(OSError, "could not be persisted"):
                    usage_tracker.record_usage("gemini", requests=1)
            self.assertFalse(Path(path).exists())

    def test_header_update_surfaces_failed_atomic_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "usage.json")
            with patch("engine.usage_tracker.get_ledger_path", return_value=path), patch(
                "engine.usage_tracker.os.replace", side_effect=OSError("disk full")
            ):
                with self.assertRaisesRegex(OSError, "could not be persisted"):
                    usage_tracker.update_from_headers(
                        "gemini", {"x-ratelimit-remaining-requests": "5"}
                    )
            self.assertFalse(Path(path).exists())

    def test_failed_write_removes_unique_temporary_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "usage.json")
            with patch("engine.usage_tracker.get_ledger_path", return_value=path), patch(
                "engine.usage_tracker.os.replace", side_effect=OSError("disk full")
            ):
                self.assertFalse(usage_tracker.save_ledger(usage_tracker.default_ledger()))
            self.assertEqual(list(Path(tmp).glob(".usage-ledger-*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
