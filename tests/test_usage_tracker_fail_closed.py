import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import usage_tracker


class CorruptQuotaLedgerTests(unittest.TestCase):
    def _with_ledger(self, payload, callback):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "usage_ledger.json"
            if isinstance(payload, str):
                path.write_text(payload, encoding="utf-8")
            else:
                path.write_text(json.dumps(payload), encoding="utf-8")
            with patch("engine.usage_tracker.get_ledger_path", return_value=str(path)):
                callback()

    def test_invalid_json_raises_instead_of_resetting_quota_to_zero(self):
        def check():
            with self.assertRaisesRegex(RuntimeError, "tidak dapat dibaca"):
                usage_tracker.quota_status("gemini")
            self.assertFalse(usage_tracker.is_available("gemini"))

        self._with_ledger("{not-json", check)

    def test_invalid_root_or_missing_provider_map_is_rejected(self):
        for payload in ([], {"version": 1}, {"providers": []}):
            with self.subTest(payload=payload):
                def check():
                    with self.assertRaisesRegex(RuntimeError, "Struktur usage ledger"):
                        usage_tracker.quota_status("gemini")
                    self.assertFalse(usage_tracker.is_available("gemini"))
                self._with_ledger(payload, check)

    def test_malformed_provider_record_is_rejected(self):
        def check():
            with self.assertRaisesRegex(RuntimeError, "Data kuota provider"):
                usage_tracker.quota_status("gemini")
            self.assertFalse(usage_tracker.is_available("gemini"))

        self._with_ledger({"providers": {"gemini": "exhausted"}}, check)

    def test_missing_ledger_still_uses_fresh_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "missing.json")
            with patch("engine.usage_tracker.get_ledger_path", return_value=path):
                self.assertEqual(usage_tracker.quota_status("gemini")["status"], "ok")


if __name__ == "__main__":
    unittest.main()
