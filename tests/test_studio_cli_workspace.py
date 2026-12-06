import os
import tempfile
import unittest
from unittest.mock import patch

from engine import studio_cli


class WorkspaceMutationTests(unittest.TestCase):
    def test_create_does_not_report_success_when_bridge_is_unavailable(self):
        with tempfile.TemporaryDirectory() as root:
            with patch.object(studio_cli, "call_bridge", return_value=None), \
                 patch.object(studio_cli, "get_workspace_dir", side_effect=lambda name: os.path.join(root, name)), \
                 patch.object(studio_cli, "emit_step"), \
                 patch.object(studio_cli, "emit_ui_sync"):
                result = studio_cli.cmd_project_create("test-project")
            self.assertEqual(result["status"], "error")
            self.assertFalse(os.path.exists(os.path.join(root, "test-project")))

    def test_delete_preserves_workspace_when_bridge_rejects_request(self):
        with tempfile.TemporaryDirectory() as root:
            workspace = os.path.join(root, "keep-me")
            os.makedirs(workspace)
            marker = os.path.join(workspace, "project.json")
            with open(marker, "w", encoding="utf-8") as stream:
                stream.write("{}")
            with patch.object(studio_cli, "call_bridge", return_value=None), \
                 patch.object(studio_cli, "get_workspace_dir", return_value=workspace), \
                 patch.object(studio_cli, "emit_step"), \
                 patch.object(studio_cli, "emit_ui_sync"):
                result = studio_cli.cmd_project_delete("keep-me")
            self.assertEqual(result["status"], "error")
            self.assertTrue(os.path.isfile(marker))

    def test_create_uses_bridge_canonical_name_and_channel(self):
        with tempfile.TemporaryDirectory() as root:
            bridge = {"status": "ok", "workspace": {"name": "wildlife_project"}}
            with patch.object(studio_cli, "call_bridge", return_value=bridge) as call, \
                 patch.object(studio_cli, "get_workspace_dir", side_effect=lambda name: os.path.join(root, name)), \
                 patch.object(studio_cli, "read_project_json", return_value={"scenes": []}), \
                 patch.object(studio_cli, "write_project_json", return_value=True), \
                 patch.object(studio_cli, "emit_step"), \
                 patch.object(studio_cli, "emit_ui_sync"):
                result = studio_cli.cmd_project_create("wildlife project", channel="channel-1")
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["project"], "wildlife_project")
            self.assertEqual(call.call_args.args[2]["channel_id"], "channel-1")
            self.assertTrue(os.path.isdir(os.path.join(root, "wildlife_project", "renders")))

    def test_delete_removes_local_workspace_only_after_bridge_success(self):
        with tempfile.TemporaryDirectory() as root:
            workspace = os.path.join(root, "remove-me")
            os.makedirs(workspace)
            with patch.object(studio_cli, "call_bridge", return_value={"status": "ok"}), \
                 patch.object(studio_cli, "get_workspace_dir", return_value=workspace), \
                 patch.object(studio_cli, "emit_step"), \
                 patch.object(studio_cli, "emit_ui_sync"):
                result = studio_cli.cmd_project_delete("remove-me")
            self.assertEqual(result["status"], "ok")
            self.assertFalse(os.path.exists(workspace))



    def test_android_workspace_override_prevents_storage_split(self):
        from engine import runtime
        with tempfile.TemporaryDirectory() as root:
            expected = os.path.join(root, "ContentStudio", "workspaces")
            with patch.dict(os.environ, {"CONTENTSTUDIO_WORKSPACES_DIR": expected}):
                self.assertEqual(runtime.get_workspaces_dir(), expected)


    def test_python_workspace_resolver_rejects_traversal_and_symlink_aliases(self):
        from engine import runtime
        with tempfile.TemporaryDirectory() as root:
            workspaces = os.path.join(root, "workspaces")
            os.makedirs(os.path.join(workspaces, "alpha"))
            os.makedirs(os.path.join(workspaces, "beta"))
            with patch.dict(os.environ, {"CONTENTSTUDIO_WORKSPACES_DIR": workspaces}):
                self.assertEqual(runtime.resolve_workspace_dir("alpha"), os.path.join(workspaces, "alpha"))
                for invalid in ("../alpha", "alpha/beta", "..", ""):
                    with self.assertRaises(ValueError):
                        runtime.resolve_workspace_dir(invalid)
                os.symlink(os.path.join(workspaces, "beta"), os.path.join(workspaces, "alias"))
                with self.assertRaises(ValueError):
                    runtime.resolve_workspace_dir("alias")

    def test_python_workspace_child_rejects_nested_symlinks_and_traversal(self):
        from engine import runtime
        with tempfile.TemporaryDirectory() as root:
            workspaces = os.path.join(root, "workspaces")
            workspace = os.path.join(workspaces, "alpha")
            os.makedirs(os.path.join(workspace, "assets"))
            outside = os.path.join(root, "outside")
            os.makedirs(outside)
            with patch.dict(os.environ, {"CONTENTSTUDIO_WORKSPACES_DIR": workspaces}):
                resolved = runtime.resolve_workspace_dir("alpha")
                self.assertEqual(runtime.resolve_workspace_child(resolved, "assets/file.mp4"),
                                 os.path.join(resolved, "assets", "file.mp4"))
                os.symlink(outside, os.path.join(workspace, "linked"))
                with self.assertRaises(ValueError):
                    runtime.resolve_workspace_child(resolved, "linked/secret.txt")
                with self.assertRaises(ValueError):
                    runtime.resolve_workspace_child(resolved, "../outside/secret.txt")


    def test_cli_preserves_corrupt_project_json(self):
        with tempfile.TemporaryDirectory() as root:
            workspaces = os.path.join(root, "workspaces")
            workspace = os.path.join(workspaces, "demo")
            os.makedirs(workspace)
            project_path = os.path.join(workspace, "project.json")
            corrupt = "{ broken project"
            with open(project_path, "w", encoding="utf-8") as stream:
                stream.write(corrupt)
            with patch.dict(os.environ, {"CONTENTSTUDIO_WORKSPACES_DIR": workspaces}):
                with self.assertRaisesRegex(ValueError, "tidak akan direset"):
                    studio_cli.read_project_json("demo")
                with self.assertRaisesRegex(ValueError, "penyimpanan dibatalkan"):
                    studio_cli.write_project_json("demo", {"scenes": []})
            with open(project_path, "r", encoding="utf-8") as stream:
                self.assertEqual(stream.read(), corrupt)

    def test_cli_rejects_workspace_path_traversal(self):
        with tempfile.TemporaryDirectory() as root:
            workspaces = os.path.join(root, "workspaces")
            os.makedirs(os.path.join(workspaces, "demo"))
            with patch.dict(os.environ, {"CONTENTSTUDIO_WORKSPACES_DIR": workspaces}):
                for invalid in ("../demo", "demo/../demo", ".."):
                    with self.assertRaises(ValueError):
                        studio_cli.get_workspace_dir(invalid)

if __name__ == "__main__":
    unittest.main()
