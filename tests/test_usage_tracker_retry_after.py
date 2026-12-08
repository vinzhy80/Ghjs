import tempfile
import unittest
from email.utils import formatdate
from pathlib import Path
from unittest.mock import patch

from engine import usage_tracker


class RetryAfterHeaderTests(unittest.TestCase):
    def _run_header(self, header_value, now):
        with tempfile.TemporaryDirectory() as tmp:
            ledger_path = str(Path(tmp) / "usage.json")
            with patch("engine.usage_tracker.get_ledger_path", return_value=ledger_path), patch(
                "engine.usage_tracker.time.time", return_value=now
            ):
                entry = usage_tracker.update_from_headers(
                    "gemini", {"Retry-After": header_value}
                )
                return int(entry.get("retry_after_until") or 0)

    def test_http_date_is_stored_as_absolute_deadline(self):
        now = 1_700_000_000
        deadline = now + 120
        actual = self._run_header(formatdate(deadline, usegmt=True), now)
        self.assertEqual(actual, deadline)

    def test_past_http_date_does_not_create_a_multi_decade_lockout(self):
        now = 1_700_000_000
        deadline = now - 30
        actual = self._run_header(formatdate(deadline, usegmt=True), now)
        self.assertEqual(actual, deadline)
        self.assertLessEqual(actual, now)

    def test_numeric_retry_after_remains_a_relative_duration(self):
        now = 1_700_000_000
        actual = self._run_header("45", now)
        self.assertEqual(actual, now + 45)

    def test_positive_remaining_quota_clears_previous_retry_lock(self):
        now = 1_700_000_000
        with tempfile.TemporaryDirectory() as tmp:
            ledger_path = str(Path(tmp) / "usage.json")
            with patch("engine.usage_tracker.get_ledger_path", return_value=ledger_path), patch(
                "engine.usage_tracker.time.time", return_value=now
            ):
                usage_tracker.update_from_headers("gemini", {"Retry-After": "45"})
                entry = usage_tracker.update_from_headers(
                    "gemini", {"x-ratelimit-remaining-requests": "5"}
                )
                self.assertEqual(int(entry.get("retry_after_until") or 0), 0)



class AvailabilityFailClosedTests(unittest.TestCase):
    def test_unavailable_quota_is_not_reported_as_available(self):
        with patch("engine.usage_tracker.quota_status", return_value={"status": "unavailable"}):
            self.assertFalse(usage_tracker.is_available("gemini"))

    def test_missing_quota_status_is_not_reported_as_available(self):
        with patch("engine.usage_tracker.quota_status", return_value={}):
            self.assertFalse(usage_tracker.is_available("gemini"))

    def test_quota_ledger_exception_is_not_reported_as_available(self):
        with patch("engine.usage_tracker.quota_status", side_effect=OSError("ledger unreadable")):
            self.assertFalse(usage_tracker.is_available("gemini"))

    def test_warning_quota_remains_available(self):
        with patch("engine.usage_tracker.quota_status", return_value={"status": "warning"}):
            self.assertTrue(usage_tracker.is_available("gemini"))


if __name__ == "__main__":
    unittest.main()
