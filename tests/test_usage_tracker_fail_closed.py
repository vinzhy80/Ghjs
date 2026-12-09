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

    def test_truncated_provider_record_does_not_default_missing_usage_to_zero(self):
        payload = {
            "version": 1,
            "day": usage_tracker._today(),
            "month": usage_tracker._month(),
            "providers": {
                "gemini": {
                    "requests_today": 240,
                    "tokens_today": 1000,
                    "requests_month": 240,
                    # Missing tokens_month and retry_after_until must fail closed.
                }
            },
        }

        def check():
            with self.assertRaisesRegex(RuntimeError, "tokens_month"):
                usage_tracker.quota_status("gemini")
            self.assertFalse(usage_tracker.is_available("gemini"))

        self._with_ledger(payload, check)

    def test_invalid_counter_and_nested_objects_are_rejected(self):
        complete = {
            "requests_today": 240,
            "tokens_today": 1000,
            "requests_month": 240,
            "tokens_month": 1000,
            "retry_after_until": 0,
        }
        for field, value in (
            ("requests_today", True),
            ("tokens_today", -1),
            ("retry_after_until", "later"),
            ("models", []),
            ("live_limits", None),
            ("request_timestamps", [True]),
            ("request_timestamps", "not-a-list"),
        ):
            with self.subTest(field=field, value=value):
                record = dict(complete)
                record[field] = value

                def check():
                    with self.assertRaisesRegex(RuntimeError, "Data kuota provider"):
                        usage_tracker.quota_status("gemini")
                    self.assertFalse(usage_tracker.is_available("gemini"))

                self._with_ledger({"providers": {"gemini": record}}, check)

    def test_missing_ledger_still_uses_fresh_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "missing.json")
            with patch("engine.usage_tracker.get_ledger_path", return_value=path):
                self.assertEqual(usage_tracker.quota_status("gemini")["status"], "ok")


if __name__ == "__main__":
    unittest.main()
