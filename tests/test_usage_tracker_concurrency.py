import multiprocessing
import os
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from engine import usage_tracker


def _record_usage_in_process(ledger_path, start_barrier, writes):
    # Each child process resolves the same shared ledger path independently.
    usage_tracker.get_ledger_path = lambda: ledger_path
    start_barrier.wait(timeout=20)
    for _ in range(writes):
        usage_tracker.record_usage("gemini", model="gemini-test", tokens=2, requests=1)


class UsageLedgerConcurrencyTests(unittest.TestCase):
    def test_threaded_read_modify_write_does_not_lose_usage(self):
        workers = 8
        writes_per_worker = 20

        with tempfile.TemporaryDirectory() as tmp:
            ledger_path = str(Path(tmp) / "usage.json")
            barrier = threading.Barrier(workers)

            def write_batch():
                with patch("engine.usage_tracker.get_ledger_path", return_value=ledger_path):
                    barrier.wait(timeout=20)
                    for _ in range(writes_per_worker):
                        usage_tracker.record_usage(
                            "gemini",
                            model="gemini-test",
                            tokens=2,
                            requests=1,
                        )

            with ThreadPoolExecutor(max_workers=workers) as executor:
                futures = [executor.submit(write_batch) for _ in range(workers)]
                for future in futures:
                    future.result(timeout=60)

            with patch("engine.usage_tracker.get_ledger_path", return_value=ledger_path):
                entry = usage_tracker.load_ledger()["providers"]["gemini"]

            expected = workers * writes_per_worker
            self.assertEqual(entry["requests_today"], expected)
            self.assertEqual(entry["requests_month"], expected)
            self.assertEqual(entry["tokens_today"], expected * 2)
            self.assertEqual(entry["tokens_month"], expected * 2)
            self.assertEqual(entry["models"]["gemini-test"]["requests"], expected)
            self.assertEqual(entry["models"]["gemini-test"]["tokens"], expected * 2)
            self.assertTrue(Path(ledger_path + ".lock").is_file())

    @unittest.skipUnless(
        os.name == "posix" and hasattr(usage_tracker, "fcntl") and usage_tracker.fcntl is not None
        and "fork" in multiprocessing.get_all_start_methods(),
        "POSIX flock/fork required for cross-process ledger test",
    )
    def test_processes_share_one_lock_and_do_not_lose_usage(self):
        workers = 4
        writes_per_worker = 12
        context = multiprocessing.get_context("fork")

        with tempfile.TemporaryDirectory() as tmp:
            ledger_path = str(Path(tmp) / "usage.json")
            barrier = context.Barrier(workers)
            processes = [
                context.Process(
                    target=_record_usage_in_process,
                    args=(ledger_path, barrier, writes_per_worker),
                )
                for _ in range(workers)
            ]

            with patch("engine.usage_tracker.get_ledger_path", return_value=ledger_path):
                self.assertTrue(usage_tracker.save_ledger(usage_tracker.default_ledger()))

            try:
                for process in processes:
                    process.start()
                for process in processes:
                    process.join(timeout=60)
                alive = [process for process in processes if process.is_alive()]
                for process in alive:
                    process.terminate()
                    process.join(timeout=5)
                self.assertFalse(alive, "ledger writer process timed out")
                self.assertEqual([process.exitcode for process in processes], [0] * workers)

                with patch("engine.usage_tracker.get_ledger_path", return_value=ledger_path):
                    entry = usage_tracker.load_ledger()["providers"]["gemini"]

                expected = workers * writes_per_worker
                self.assertEqual(entry["requests_today"], expected)
                self.assertEqual(entry["requests_month"], expected)
                self.assertEqual(entry["tokens_today"], expected * 2)
                self.assertEqual(entry["tokens_month"], expected * 2)
                self.assertEqual(entry["models"]["gemini-test"]["requests"], expected)
                self.assertEqual(entry["models"]["gemini-test"]["tokens"], expected * 2)
                self.assertTrue(Path(ledger_path + ".lock").is_file())
            finally:
                for process in processes:
                    if process.is_alive():
                        process.terminate()
                        process.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
