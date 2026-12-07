import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import operator


class AgentFileToolSecurityTests(unittest.TestCase):
    def test_path_resolver_rejects_parent_traversal_and_external_absolute_paths(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as outside:
            with self.assertRaises(ValueError):
                operator._resolve_safe_local_tool_path(root, "../outside.txt")
            with self.assertRaises(ValueError):
                operator._resolve_safe_local_tool_path(root, str(Path(outside) / "secret.txt"))

    def test_path_resolver_rejects_symlink_components_and_secret_files(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as outside:
            outside_file = Path(outside) / "secret.txt"
            outside_file.write_text("private", encoding="utf-8")
            (Path(root) / "linked").symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                operator._resolve_safe_local_tool_path(root, "linked/secret.txt")
            with self.assertRaises(ValueError):
                operator._resolve_safe_local_tool_path(root, "config/providers.json")
            with self.assertRaises(ValueError):
                operator._resolve_safe_local_tool_path(root, ".cache/media_keys.json")

    def test_agent_file_tools_can_list_safe_application_root(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / "README.md").write_text("safe", encoding="utf-8")
            with patch.object(operator, "get_root_dir", return_value=root):
                result = operator.execute_local_tool("ls_dir", {"path": "."}, {})
            self.assertNotIn("[ERR]", result)
            self.assertIn("README.md", result)

    def test_agent_file_tools_reject_external_reads_and_write_atomically(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as outside:
            external = Path(outside) / "secret.txt"
            external.write_text("private", encoding="utf-8")
            with patch.object(operator, "get_root_dir", return_value=root):
                result = operator.execute_local_tool("read_file", {"path": str(external)}, {})
                self.assertTrue(result.startswith("[ERR]"))
                written = operator.execute_local_tool(
                    "write_file", {"path": "workspaces/demo/scripts/main.txt", "content": "safe"}, {}
                )
            target = Path(root) / "workspaces" / "demo" / "scripts" / "main.txt"
            self.assertIn("[OK]", written)
            self.assertEqual(target.read_text(encoding="utf-8"), "safe")
            self.assertFalse(list(target.parent.glob(".contentstudio-write-*.tmp")))

    def test_agent_file_tools_do_not_follow_symlink_for_delete(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as outside:
            external = Path(outside) / "keep.txt"
            external.write_text("keep", encoding="utf-8")
            (Path(root) / "link.txt").symlink_to(external)
            with patch.object(operator, "get_root_dir", return_value=root):
                result = operator.execute_local_tool("delete_path", {"path": "link.txt"}, {})
            self.assertTrue(result.startswith("[ERR]"))
            self.assertEqual(external.read_text(encoding="utf-8"), "keep")
            self.assertTrue((Path(root) / "link.txt").is_symlink())


if __name__ == "__main__":
    unittest.main()
