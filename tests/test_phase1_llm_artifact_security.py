import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import llm_hub, runtime


class LlmArtifactWorkspaceSecurityTests(unittest.TestCase):
    def test_workspace_directory_requires_explicit_existing_non_symlink_workspace(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as outside:
            (Path(root) / "project").mkdir()
            (Path(root) / "linked").symlink_to(outside, target_is_directory=True)
            with patch.object(runtime, "get_workspaces_dir", return_value=root):
                self.assertEqual(llm_hub._tool_workspace_dir("project"), str(Path(root) / "project"))
                with self.assertRaises(ValueError):
                    llm_hub._tool_workspace_dir("../outside")
                with self.assertRaises(ValueError):
                    llm_hub._tool_workspace_dir("linked")
                with self.assertRaises(ValueError):
                    llm_hub._tool_workspace_dir("")

    def test_artifact_tool_rejects_traversal_and_symlink_escape(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as outside:
            workspace = Path(root) / "project"
            workspace.mkdir()
            outside_file = Path(outside) / "secret.md"
            outside_file.write_text("private", encoding="utf-8")
            (workspace / "linked.md").symlink_to(outside_file)
            with patch.object(runtime, "get_workspaces_dir", return_value=root):
                traversal = llm_hub._execute_tool(
                    "workspace_read_write_artifact",
                    {"path": "../../secret.md", "content": "bad"},
                    workspace="project",
                )
                linked = llm_hub._execute_tool(
                    "workspace_read_write_artifact",
                    {"path": "linked.md"},
                    workspace="project",
                )
            self.assertTrue(traversal.startswith("[ERR]"))
            self.assertTrue(linked.startswith("[ERR]"))
            self.assertEqual(outside_file.read_text(encoding="utf-8"), "private")

    def test_artifact_tool_writes_only_to_explicit_workspace_and_is_atomic(self):
        with tempfile.TemporaryDirectory() as root:
            workspace = Path(root) / "project"
            workspace.mkdir()
            with patch.object(runtime, "get_workspaces_dir", return_value=root):
                result = llm_hub._execute_tool(
                    "workspace_read_write_artifact",
                    {"path": "research.md", "content": "verified research"},
                    workspace="project",
                )
                readback = llm_hub._execute_tool(
                    "workspace_read_write_artifact",
                    {"path": "research.md"},
                    workspace="project",
                )
            self.assertIn("[OK]", result)
            self.assertEqual(readback, "verified research")
            self.assertFalse(list(workspace.glob(".artifact-*.tmp")))

    def test_artifact_tool_refuses_missing_workspace_context(self):
        with tempfile.TemporaryDirectory() as root:
            with patch.object(runtime, "get_workspaces_dir", return_value=root):
                result = llm_hub._execute_tool(
                    "workspace_read_write_artifact",
                    {"path": "research.md", "content": "no workspace"},
                    workspace="",
                )
            self.assertTrue(result.startswith("[ERR]"))


if __name__ == "__main__":
    unittest.main()
