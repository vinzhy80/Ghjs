import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import llm_hub


class WorkspaceAgentContextTests(unittest.TestCase):
    def _workspace(self, root):
        workspaces = Path(root) / "workspaces"
        workspace = workspaces / "demo"
        workspace.mkdir(parents=True)
        return workspaces, workspace

    def test_valid_project_memory_guide_and_asset_report_enter_context(self):
        with tempfile.TemporaryDirectory() as root:
            workspaces, workspace = self._workspace(root)
            (workspace / "project.json").write_text(json.dumps({"aspect_ratio": "16:9"}), encoding="utf-8")
            (workspace / "memory.json").write_text(json.dumps([
                {"category": "decision", "note": "No stock footage from unrelated habitats"}
            ]), encoding="utf-8")
            (workspace / "guide.json").write_text(json.dumps({
                "niche": "wildlife",
                "audience": "general viewers",
                "format": "short vertical video",
                "narration": "calm factual",
                "banned": "anthropomorphism",
                "referenceNotes": "use verified ecology",
                "referenceAssets": "",
                "agentPresets": "",
            }), encoding="utf-8")
            (workspace / "assets").mkdir()
            (workspace / "assets" / "resolve_report.json").write_text(json.dumps({
                "results": [{"index": 1, "worker": "stock", "status": "resolved"}]
            }), encoding="utf-8")
            with patch.dict(os.environ, {"CONTENTSTUDIO_WORKSPACES_DIR": str(workspaces)}), \
                 patch.object(llm_hub.cm, "refresh_working_memory") as refresh, \
                 patch("engine.reference_dna.load_reference_dna", return_value={}):
                llm_hub._sync_working_memory("demo", "session")
            patch_data = refresh.call_args.args[2]
            self.assertEqual(patch_data["aspect_ratio"], "16:9")
            self.assertTrue(any("No stock footage" in item for item in patch_data["locked_decisions"]))
            self.assertTrue(any("Panduan Niche: wildlife" in item for item in patch_data["locked_decisions"]))
            self.assertIn("aset scene 1 valid (stock)", patch_data["completed_steps"])

    def test_corrupt_workspace_context_files_stop_chat_instead_of_being_ignored(self):
        cases = [
            ("project.json", "{ broken", "Metadata project"),
            ("memory.json", "{ broken", "Memory workspace"),
            ("guide.json", "{ broken", "Panduan workspace"),
        ]
        for filename, contents, message in cases:
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as root:
                workspaces, workspace = self._workspace(root)
                (workspace / "project.json").write_text("{}", encoding="utf-8")
                (workspace / filename).write_text(contents, encoding="utf-8")
                with patch.dict(os.environ, {"CONTENTSTUDIO_WORKSPACES_DIR": str(workspaces)}), \
                     patch.object(llm_hub.cm, "refresh_working_memory"), \
                     patch("engine.reference_dna.load_reference_dna", return_value={}):
                    with self.assertRaises(llm_hub.HubError) as caught:
                        llm_hub._sync_working_memory("demo", "session")
                self.assertIn(message, str(caught.exception))

    def test_corrupt_session_context_state_stops_chat_with_visible_hub_error(self):
        with tempfile.TemporaryDirectory() as root:
            workspaces, workspace = self._workspace(root)
            (workspace / "project.json").write_text("{}", encoding="utf-8")
            (workspace / "session_state.json").write_text("{ broken state", encoding="utf-8")
            with patch.dict(os.environ, {"CONTENTSTUDIO_WORKSPACES_DIR": str(workspaces)}), \
                 patch("engine.reference_dna.load_reference_dna", return_value={}):
                with self.assertRaises(llm_hub.HubError) as caught:
                    llm_hub._sync_working_memory("demo", "session")
            self.assertIn("State konteks workspace tidak dapat dibaca atau disimpan", str(caught.exception))
            self.assertEqual((workspace / "session_state.json").read_text(encoding="utf-8"), "{ broken state")

    def test_corrupt_asset_resolution_report_is_not_silently_dropped(self):
        with tempfile.TemporaryDirectory() as root:
            workspaces, workspace = self._workspace(root)
            (workspace / "project.json").write_text("{}", encoding="utf-8")
            (workspace / "assets").mkdir()
            (workspace / "assets" / "resolve_report.json").write_text("{ broken", encoding="utf-8")
            with patch.dict(os.environ, {"CONTENTSTUDIO_WORKSPACES_DIR": str(workspaces)}), \
                 patch.object(llm_hub.cm, "refresh_working_memory"), \
                 patch("engine.reference_dna.load_reference_dna", return_value={}):
                with self.assertRaisesRegex(llm_hub.HubError, "Laporan resolusi aset"):
                    llm_hub._sync_working_memory("demo", "session")


if __name__ == "__main__":
    unittest.main()
