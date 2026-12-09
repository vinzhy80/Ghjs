import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from engine import usage_tracker


class ProviderRpmReservationTests(unittest.TestCase):
    def _with_ledger(self, callback):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "usage.json")
            with patch("engine.usage_tracker.get_ledger_path", return_value=path):
                callback(path)

    def test_openrouter_twenty_first_request_is_blocked_until_rolling_window_expires(self):
        def check(_path):
            with patch("engine.usage_tracker.time.time", return_value=1_700_000_000):
                for _ in range(20):
                    allowed, status = usage_tracker.reserve_request("openrouter", "openrouter/free")
                    self.assertTrue(allowed, status)
                allowed, status = usage_tracker.reserve_request("openrouter", "openrouter/free")
                self.assertFalse(allowed)
                self.assertEqual(status["status"], "exhausted")
                self.assertEqual(status["requests_last_minute"], 20)
                self.assertEqual(status["rpm"], 20)
                self.assertEqual(status["retry_after_until"], 1_700_000_060)

            with patch("engine.usage_tracker.time.time", return_value=1_700_000_060):
                allowed, status = usage_tracker.reserve_request("openrouter", "openrouter/free")
                self.assertTrue(allowed, status)
                self.assertEqual(status["requests_last_minute"], 0)

        self._with_ledger(check)

    def test_concurrent_reservations_cannot_exceed_provider_rpm(self):
        def check(_path):
            with patch("engine.usage_tracker.time.time", return_value=1_700_000_000):
                with ThreadPoolExecutor(max_workers=32) as pool:
                    results = list(pool.map(
                        lambda _index: usage_tracker.reserve_request("openrouter", "openrouter/free"),
                        range(32),
                    ))
            self.assertEqual(sum(1 for allowed, _status in results if allowed), 20)
            blocked = [status for allowed, status in results if not allowed]
            self.assertEqual(len(blocked), 12)
            self.assertTrue(all(status["status"] == "exhausted" for status in blocked))
            ledger = usage_tracker.load_ledger()
            entry = ledger["providers"]["openrouter"]
            self.assertEqual(entry["requests_today"], 20)
            self.assertEqual(len(entry["request_timestamps"]), 20)

        self._with_ledger(check)

    def test_token_record_after_reservation_does_not_double_count_request(self):
        def check(_path):
            with patch("engine.usage_tracker.time.time", return_value=1_700_000_000):
                allowed, _status = usage_tracker.reserve_request("openrouter", "openrouter/free")
                self.assertTrue(allowed)
                usage_tracker.record_usage(
                    "openrouter", "openrouter/free", tokens=125, requests=0
                )
            entry = usage_tracker.load_ledger()["providers"]["openrouter"]
            self.assertEqual(entry["requests_today"], 1)
            self.assertEqual(entry["tokens_today"], 125)
            self.assertEqual(entry["models"]["openrouter/free"]["requests"], 1)
            self.assertEqual(entry["models"]["openrouter/free"]["tokens"], 125)

        self._with_ledger(check)


if __name__ == "__main__":
    unittest.main()
