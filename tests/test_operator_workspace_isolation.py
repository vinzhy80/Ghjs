import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import operator


class OperatorWorkspaceIsolationTests(unittest.TestCase):
    def test_bridge_turn_uses_explicit_workspace_without_mutating_global_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "alpha").mkdir()
            (root / "beta").mkdir()

            with (
                patch("engine.runtime.get_workspaces_dir", return_value=str(root)),
                patch.object(operator, "get_cache_dir", return_value=str(root / "cache")),
                patch.object(
                    operator,
                    "load_session",
                    return_value={"active_workspace": "global-workspace", "last_plan_path": None},
                ),
                patch.object(operator, "save_session") as save_session,
                patch(
                    "engine.llm_hub.run_agent_turn",
                    return_value={"reply": "ok", "steps": [], "meta": {}},
                ) as run_agent_turn,
            ):
                alpha = operator.execute_command("Buat konsep konten", workspace="alpha")
                beta = operator.execute_command("Riset topik", workspace="beta")

            self.assertEqual(alpha["status"], "ok")
            self.assertEqual(beta["status"], "ok")
            self.assertEqual(run_agent_turn.call_args_list[0].kwargs["workspace"], "alpha")
            self.assertEqual(run_agent_turn.call_args_list[1].kwargs["workspace"], "beta")
            save_session.assert_not_called()

    def test_bridge_turn_rejects_workspace_traversal_before_calling_agent(self):
        with (
            patch.object(
                operator,
                "load_session",
                return_value={"active_workspace": "default", "last_plan_path": None},
            ),
            patch("engine.llm_hub.run_agent_turn") as run_agent_turn,
        ):
            result = operator.execute_command("Buat konsep", workspace="../outside")

        self.assertEqual(result["status"], "error")
        self.assertIn("Workspace tidak valid", result["reply"])
        run_agent_turn.assert_not_called()

    def test_workspace_render_rejects_plan_paths_outside_active_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace_dir = root / "alpha"
            outside_dir = root / "outside"
            workspace_dir.mkdir()
            outside_dir.mkdir()
            outside_plan = outside_dir / "plan.json"
            outside_plan.write_text("{}", encoding="utf-8")
            with patch("engine.runtime.get_workspace_dir", return_value=str(workspace_dir)):
                result = operator.handle_slash_command(
                    "/render ../outside/plan.json",
                    {"active_workspace": "alpha"},
                    workspace_locked=True,
                )

        self.assertEqual(result["status"], "error")
        self.assertIn("di dalam workspace aktif", result["reply"])

    def test_workspace_operator_state_isolated_and_persisted_per_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "workspaces"
            cache = Path(tmp) / "cache"
            output = Path(tmp) / "out"
            for name in ("alpha", "beta"):
                (root / name).mkdir(parents=True)
            output.mkdir()
            alpha_plan = root / "alpha" / "plan.json"
            alpha_video = output / "alpha.mp4"
            alpha_plan.write_text("{}", encoding="utf-8")
            alpha_video.write_bytes(b"video")

            with (
                patch.object(operator, "get_cache_dir", return_value=str(cache)),
                patch("engine.runtime.get_workspace_dir", side_effect=lambda name: str(root / name)),
                patch("engine.runtime.get_output_base_dir", return_value=str(output)),
            ):
                operator.save_workspace_operator_session({
                    "active_workspace": "alpha",
                    "last_plan_path": str(alpha_plan),
                    "last_output_video": str(alpha_video),
                }, "alpha")
                alpha_state = operator.load_workspace_operator_session("alpha")
                beta_state = operator.load_workspace_operator_session("beta")

            self.assertEqual(alpha_state["active_workspace"], "alpha")
            self.assertEqual(alpha_state["last_plan_path"], str(alpha_plan.resolve()))
            self.assertEqual(alpha_state["last_output_video"], str(alpha_video.resolve()))
            self.assertEqual(beta_state["active_workspace"], "beta")
            self.assertIsNone(beta_state["last_plan_path"])
            self.assertIsNone(beta_state["last_output_video"])

    def test_workspace_operator_state_discards_paths_outside_allowed_roots(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "workspaces"
            cache = Path(tmp) / "cache"
            output = Path(tmp) / "out"
            outside = Path(tmp) / "private"
            for folder in (root / "alpha", output, outside):
                folder.mkdir(parents=True)
            secret = outside / "secret.mp4"
            secret.write_bytes(b"private")

            with (
                patch.object(operator, "get_cache_dir", return_value=str(cache)),
                patch("engine.runtime.get_workspace_dir", side_effect=lambda name: str(root / name)),
                patch("engine.runtime.get_output_base_dir", return_value=str(output)),
            ):
                operator.save_workspace_operator_session({
                    "last_plan_path": str(secret),
                    "last_output_video": str(secret),
                }, "alpha")
                state = operator.load_workspace_operator_session("alpha")

            self.assertIsNone(state["last_plan_path"])
            self.assertIsNone(state["last_output_video"])

    def test_agent_tools_receive_workspace_override_without_global_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace_dir = Path(tmp) / "alpha"
            workspace_dir.mkdir()
            with (
                patch("engine.runtime.get_workspace_dir", return_value=str(workspace_dir)),
                patch("engine.operator.load_session", return_value={"active_workspace": "global-workspace"}),
                patch("engine.operator.execute_local_tool", return_value="[OK]") as local_tool,
            ):
                from engine import llm_hub
                result = llm_hub._execute_tool("list_assets", {}, workspace="alpha")

        self.assertEqual(result, "[OK]")
        self.assertEqual(local_tool.call_args.args[2]["active_workspace"], "alpha")
        self.assertFalse(local_tool.call_args.kwargs["persist_session"])

    def test_inspect_media_tool_rejects_files_outside_workspace_and_attachments(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace_dir = root / "alpha"
            attachment_dir = root / "_attachments"
            outside_dir = root / "private"
            workspace_dir.mkdir()
            attachment_dir.mkdir()
            outside_dir.mkdir()
            outside_file = outside_dir / "private.mp4"
            outside_file.write_bytes(b"not a real video")
            with patch("engine.runtime.get_workspaces_dir", return_value=str(root)), \
                 patch("engine.inspect.inspect_media") as inspect_media:
                from engine import llm_hub
                result = llm_hub._execute_tool(
                    "inspect_media_file", {"path": str(outside_file)}, workspace="alpha"
                )

        self.assertIn("hanya boleh diperiksa", result)
        inspect_media.assert_not_called()

    def test_inspect_media_tool_accepts_uploaded_chat_attachment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace_dir = root / "alpha"
            attachment_dir = root / "_attachments"
            workspace_dir.mkdir()
            attachment_dir.mkdir()
            uploaded = attachment_dir / "clip.mp4"
            uploaded.write_bytes(b"test media")
            with patch("engine.runtime.get_workspaces_dir", return_value=str(root)), \
                 patch("engine.inspect.inspect_media", return_value={"status": "ok", "duration": 1.0}) as inspect_media:
                from engine import llm_hub
                result = llm_hub._execute_tool(
                    "inspect_media_file", {"path": str(uploaded)}, workspace="alpha"
                )

        self.assertIn('"duration": 1.0', result)
        inspect_media.assert_called_once_with(str(uploaded.resolve()))

    def test_artifact_tool_rejects_parent_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace_dir = root / "alpha"
            outside_dir = root / "outside"
            workspace_dir.mkdir()
            outside_dir.mkdir()
            with patch("engine.runtime.get_workspaces_dir", return_value=str(root)):
                from engine import llm_hub
                result = llm_hub._execute_tool(
                    "workspace_read_write_artifact",
                    {"path": "../outside/escape.txt", "content": "must not be written"},
                    workspace="alpha",
                )

            self.assertIn("Path artefak harus berada", result)
            self.assertFalse((outside_dir / "escape.txt").exists())

    def test_artifact_tool_rejects_symlink_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace_dir = root / "alpha"
            outside_dir = root / "outside"
            workspace_dir.mkdir()
            outside_dir.mkdir()
            (workspace_dir / "link").symlink_to(outside_dir, target_is_directory=True)
            with patch("engine.runtime.get_workspaces_dir", return_value=str(root)):
                from engine import llm_hub
                result = llm_hub._execute_tool(
                    "workspace_read_write_artifact",
                    {"path": "link/escape.txt", "content": "must not be written"},
                    workspace="alpha",
                )

            self.assertIn("Path artefak harus berada", result)
            self.assertFalse((outside_dir / "escape.txt").exists())

    def test_bridge_slash_command_cannot_change_global_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "beta").mkdir()
            session = {"active_workspace": "alpha"}
            with (
                patch.object(operator, "get_workspaces_dir", return_value=tmp),
                patch.object(operator, "save_session") as save_session,
            ):
                result = operator.handle_slash_command(
                    "/use beta",
                    session,
                    persist_session=True,
                    workspace_locked=True,
                    session_saver=save_session,
                )

        self.assertEqual(result["status"], "error")
        self.assertEqual(session["active_workspace"], "alpha")
        save_session.assert_not_called()


if __name__ == "__main__":
    unittest.main()
