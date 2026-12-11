from concurrent.futures import ThreadPoolExecutor
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.assets import stock_worker


class StockWorkerUsedAssetsPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Path(self.temp.name) / "project"
        self.workspace.mkdir()
        self.project = "demo"

    def _redirect_workspace(self):
        return patch.object(stock_worker, "get_workspace_path", return_value=str(self.workspace))

    def test_missing_ledger_is_an_empty_list_and_mark_used_is_atomic_json(self):
        with self._redirect_workspace():
            self.assertEqual(stock_worker.load_used(self.project), [])
            stock_worker.mark_used(self.project, {"id": "asset-1", "file": "scene-1.mp4"})
            ledger = self.workspace / stock_worker.USED_FILENAME
            payload = json.loads(ledger.read_text(encoding="utf-8"))
            self.assertEqual(payload["version"], 1)
            self.assertEqual(payload["used"], [{"id": "asset-1", "file": "scene-1.mp4"}])
            self.assertEqual(stock_worker.load_used(self.project), payload["used"])

    def test_corrupt_ledger_fails_closed_and_is_not_overwritten(self):
        ledger = self.workspace / stock_worker.USED_FILENAME
        ledger.write_text("{broken json", encoding="utf-8")
        with self._redirect_workspace():
            with self.assertRaisesRegex(ValueError, "rusak/tidak dapat dibaca"):
                stock_worker.load_used(self.project)
            with self.assertRaisesRegex(ValueError, "rusak/tidak dapat dibaca"):
                stock_worker.mark_used(self.project, {"id": "asset-2"})

        self.assertEqual(ledger.read_text(encoding="utf-8"), "{broken json")

    def test_symlinked_ledger_is_rejected_without_reading_target(self):
        outside = Path(self.temp.name) / "outside.json"
        outside.write_text(json.dumps({"used": []}), encoding="utf-8")
        ledger = self.workspace / stock_worker.USED_FILENAME
        ledger.symlink_to(outside)
        with self._redirect_workspace():
            with self.assertRaises(ValueError):
                stock_worker.load_used(self.project)
            with self.assertRaises(ValueError):
                stock_worker.mark_used(self.project, {"id": "asset-3"})
        self.assertTrue(ledger.is_symlink())
        self.assertEqual(json.loads(outside.read_text(encoding="utf-8")), {"used": []})

    def test_concurrent_duplicate_selection_is_rejected_under_lock(self):
        first = {"id": "asset-1", "url": "https://cdn.example.org/one.mp4", "file": "scene-1.mp4"}
        second = {"id": "asset-1", "url": "https://cdn.example.org/one.mp4", "file": "scene-2.mp4"}
        with self._redirect_workspace():
            stock_worker.mark_used(self.project, first)
            with self.assertRaisesRegex(ValueError, "sudah dipakai"):
                stock_worker.mark_used(self.project, second)
            self.assertEqual(stock_worker.load_used(self.project), [first])

    def test_concurrent_marks_preserve_distinct_assets_under_lock(self):
        entries = [{"id": f"asset-{index}", "file": f"scene-{index}.mp4"} for index in range(8)]
        with self._redirect_workspace():
            with ThreadPoolExecutor(max_workers=8) as executor:
                list(executor.map(lambda item: stock_worker.mark_used(self.project, item), entries))
            persisted = stock_worker.load_used(self.project)

        self.assertEqual({item["id"] for item in persisted}, {item["id"] for item in entries})

    def test_atomic_write_failure_preserves_last_good_ledger(self):
        ledger = self.workspace / stock_worker.USED_FILENAME
        original = {"version": 1, "used": [{"id": "last-good"}]}
        ledger.write_text(json.dumps(original), encoding="utf-8")
        with self._redirect_workspace(), patch.object(stock_worker.os, "replace", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(OSError, "disk full"):
                stock_worker.mark_used(self.project, {"id": "new"})
        self.assertEqual(json.loads(ledger.read_text(encoding="utf-8")), original)

    def test_symlinked_lock_file_is_rejected(self):
        outside = Path(self.temp.name) / "outside.lock"
        outside.touch()
        lock_path = self.workspace / (stock_worker.USED_FILENAME + ".lock")
        lock_path.symlink_to(outside)
        with self._redirect_workspace():
            with self.assertRaises(OSError):
                stock_worker.load_used(self.project)
        self.assertTrue(lock_path.is_symlink())


if __name__ == "__main__":
    unittest.main()
