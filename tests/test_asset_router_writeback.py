import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.assets import router


class AssetRouterWriteBackTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.workspace = Path(self.temp_dir.name) / "demo"
        self.workspace.mkdir()
        self.assets = self.workspace / "assets"
        self.assets.mkdir()
        self.asset_file = self.assets / "scene_01.png"
        self.asset_file.write_bytes(b"validated image fixture")
        self.project_file = self.workspace / "project.json"
        self.project_payload = {
            "name": "demo",
            "stage": "",
            "scenes": [
                {"title": "Opening", "visual": "assets/old.png"},
                {"title": "Second", "visual": ""},
            ],
        }
        self.project_file.write_text(
            json.dumps(self.project_payload),
            encoding="utf-8",
        )
        self.resolved_result = {
            "index": 0,
            "status": "resolved",
            "file": str(self.asset_file),
            "motion": "pan_zoom_suggested",
        }

    def run_router(self, scene_source="project.json", result=None, write_back=True):
        result = result or self.resolved_result
        with patch.object(router, "project_dir", return_value=str(self.workspace)), \
             patch.object(router, "_load_scenes", return_value=([{"title": "Opening"}], scene_source)), \
             patch.object(router, "load_reference_dna", return_value={}), \
             patch.object(router, "resolve_scene", return_value=result), \
             patch.object(router, "_emit_step"):
            return router.resolve_assets("demo", write_back=write_back)

    def read_project(self):
        return json.loads(self.project_file.read_text(encoding="utf-8"))

    def test_valid_project_is_written_atomically_and_read_back_verified(self):
        report = self.run_router()
        saved = self.read_project()

        self.assertEqual(report["status"], "ok")
        self.assertEqual(report["write_back"]["status"], "updated")
        self.assertEqual(report["write_back"]["updated"], 1)
        self.assertEqual(saved["scenes"][0]["visual"], "assets/scene_01.png")
        self.assertEqual(saved["scenes"][0]["motion"], "pan_zoom_suggested")
        self.assertEqual(saved["scenes"][1], self.project_payload["scenes"][1])
        self.assertEqual(saved["stage"], "visual")
        persisted_report = json.loads(
            (self.assets / router.REPORT_FILENAME).read_text(encoding="utf-8")
        )
        self.assertEqual(persisted_report["write_back"]["status"], "updated")

    def test_malformed_project_json_returns_partial_not_false_success(self):
        original = "{truncated"
        self.project_file.write_text(original, encoding="utf-8")

        report = self.run_router()

        self.assertEqual(report["status"], "partial")
        self.assertEqual(report["write_back"]["status"], "error")
        self.assertIn("project.json tidak valid", report["write_back"]["message"])
        self.assertEqual(self.project_file.read_text(encoding="utf-8"), original)

    def test_non_list_scenes_returns_partial_and_preserves_original(self):
        original = json.dumps({"scenes": {"0": {"visual": "old.png"}}})
        self.project_file.write_text(original, encoding="utf-8")

        report = self.run_router()

        self.assertEqual(report["status"], "partial")
        self.assertEqual(report["write_back"]["status"], "error")
        self.assertIn("scenes harus berupa list", report["write_back"]["message"])
        self.assertEqual(self.project_file.read_text(encoding="utf-8"), original)

    def test_permission_error_is_reported_and_does_not_claim_success(self):
        original_open = open
        project_path = str(self.project_file)

        def deny_project_read(path, *args, **kwargs):
            if os.fspath(path) == project_path:
                raise PermissionError("permission denied")
            return original_open(path, *args, **kwargs)

        with patch("builtins.open", side_effect=deny_project_read):
            report = self.run_router()

        self.assertEqual(report["status"], "partial")
        self.assertEqual(report["write_back"]["status"], "error")
        self.assertIn("permission denied", report["write_back"]["message"])

    def test_atomic_replace_failure_is_reported_and_leaves_original_intact(self):
        original = self.project_file.read_bytes()
        with patch.object(router.os, "replace", side_effect=PermissionError("replace denied")):
            report = self.run_router()

        self.assertEqual(report["status"], "partial")
        self.assertEqual(report["write_back"]["status"], "error")
        self.assertIn("replace denied", report["write_back"]["message"])
        self.assertEqual(self.project_file.read_bytes(), original)
        self.assertEqual(list(self.workspace.glob(".project.json.*.tmp")), [])

    def test_read_back_failure_rolls_back_original_project_file(self):
        original = self.project_file.read_bytes()
        original_json_load = json.load

        def fail_first_read_back(stream):
            raise OSError("simulated read-back failure")

        with patch.object(router.json, "load", side_effect=fail_first_read_back):
            report = self.run_router()

        self.assertEqual(report["status"], "partial")
        self.assertEqual(report["write_back"]["status"], "error")
        self.assertIn("simulated read-back failure", report["write_back"]["message"])
        self.assertEqual(self.project_file.read_bytes(), original)
        self.assertEqual(list(self.workspace.glob(".project.json.rollback.*.tmp")), [])

    def test_asset_outside_workspace_is_rejected(self):
        outside = Path(self.temp_dir.name) / "outside.png"
        outside.write_bytes(b"not a project asset")
        result = dict(self.resolved_result, file=str(outside))

        report = self.run_router(result=result)

        self.assertEqual(report["status"], "partial")
        self.assertEqual(report["write_back"]["status"], "error")
        self.assertIn("di luar folder proyek", report["write_back"]["message"])
        self.assertEqual(self.read_project(), self.project_payload)

    def test_plan_json_source_does_not_require_project_write_back(self):
        report = self.run_router(scene_source="plan.json")

        self.assertEqual(report["status"], "ok")
        self.assertEqual(report["write_back"]["status"], "not_required")
        self.assertEqual(self.read_project(), self.project_payload)

    def test_explicitly_disabled_write_back_is_reported_as_not_requested(self):
        report = self.run_router(write_back=False)

        self.assertEqual(report["status"], "ok")
        self.assertEqual(report["write_back"]["status"], "not_requested")
        self.assertEqual(self.read_project(), self.project_payload)

    def test_invalid_scene_index_is_rejected_without_mutating_project(self):
        result = dict(self.resolved_result, index=4)

        report = self.run_router(result=result)

        self.assertEqual(report["status"], "partial")
        self.assertEqual(report["write_back"]["status"], "error")
        self.assertIn("Indeks scene", report["write_back"]["message"])
        self.assertEqual(self.read_project(), self.project_payload)


if __name__ == "__main__":
    unittest.main()
