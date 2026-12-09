import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import llm_hub


class ArtifactWorkspaceConfinementTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.workspaces = self.root / "workspaces"
        self.workspaces.mkdir()
        (self.workspaces / "selected").mkdir()
        (self.workspaces / "other").mkdir()
        self.outside = self.root / "outside.txt"
        self.outside.write_text("outside-original", encoding="utf-8")
        self.runtime_patch = patch(
            "engine.runtime.get_workspaces_dir",
            return_value=str(self.workspaces),
        )
        self.runtime_patch.start()
        self.addCleanup(self.runtime_patch.stop)

    def tearDown(self):
        self.temp.cleanup()

    def _tool(self, args, workspace="selected"):
        return llm_hub._execute_tool(
            "workspace_read_write_artifact",
            args,
            workspace=workspace,
        )

    def test_reads_and_atomically_writes_only_a_workspace_root_file(self):
        saved = self._tool({"path": "naskah.md", "content": "naskah baru"})
        self.assertTrue(saved.startswith("[OK]"), saved)
        self.assertEqual(
            (self.workspaces / "selected" / "naskah.md").read_text(encoding="utf-8"),
            "naskah baru",
        )
        self.assertEqual(
            self._tool({"path": "naskah.md"}),
            "naskah baru",
        )

    def test_explicit_empty_content_is_a_write_not_a_read(self):
        self.assertTrue(self._tool({"path": "empty.md", "content": "awal"}).startswith("[OK]"))
        result = self._tool({"path": "empty.md", "content": ""})
        self.assertTrue(result.startswith("[OK]"), result)
        self.assertEqual(self._tool({"path": "empty.md"}), "")

    def test_rejects_absolute_and_nested_artifact_paths(self):
        invalid_paths = [
            "../outside.txt",
            "../../outside.txt",
            "/tmp/outside.txt",
            "nested/inside.md",
            r"..\outside.txt",
            "\x00",
        ]
        for name in invalid_paths:
            with self.subTest(name=repr(name)):
                result = self._tool({"path": name, "content": "must-not-write"})
                self.assertTrue(result.startswith("[ERR]"), result)
        self.assertEqual(self.outside.read_text(encoding="utf-8"), "outside-original")

    def test_rejects_workspace_traversal_and_absolute_workspace_paths(self):
        for workspace in ("..", "../outside", str(self.root), r"..\outside"):
            with self.subTest(workspace=workspace):
                result = self._tool(
                    {"path": "created.txt", "content": "must-not-write"},
                    workspace=workspace,
                )
                self.assertTrue(result.startswith("[ERR]"), result)
        self.assertFalse((self.root / "created.txt").exists())

    def test_rejects_internal_attachment_storage_as_a_workspace(self):
        (self.workspaces / "_attachments").mkdir()
        result = self._tool(
            {"path": "upload.txt", "content": "must-not-write"},
            workspace="_attachments",
        )
        self.assertTrue(result.startswith("[ERR]"), result)
        self.assertFalse((self.workspaces / "_attachments" / "upload.txt").exists())

    def test_rejects_workspace_symlink(self):
        link = self.workspaces / "linked"
        try:
            link.symlink_to(self.root, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"directory symlinks are unavailable: {exc}")

        result = self._tool(
            {"path": "escape.txt", "content": "must-not-write"},
            workspace="linked",
        )
        self.assertTrue(result.startswith("[ERR]"), result)
        self.assertFalse((self.root / "escape.txt").exists())

    def test_rejects_artifact_symlinks_for_both_reads_and_writes(self):
        target = self.root / "protected.txt"
        target.write_text("do-not-change", encoding="utf-8")
        link = self.workspaces / "selected" / "linked.txt"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"file symlinks are unavailable: {exc}")

        read_result = self._tool({"path": "linked.txt"})
        write_result = self._tool({"path": "linked.txt", "content": "overwrite"})
        self.assertTrue(read_result.startswith("[ERR]"), read_result)
        self.assertTrue(write_result.startswith("[ERR]"), write_result)
        self.assertEqual(target.read_text(encoding="utf-8"), "do-not-change")

    def test_rejects_workspace_metadata_file_for_read_and_write(self):
        metadata = self.workspaces / "selected" / "project.json"
        original = '{"name":"selected","stage":"script"}'
        metadata.write_text(original, encoding="utf-8")

        read_result = self._tool({"path": "project.json"})
        write_result = self._tool({"path": "project.json", "content": '{"name":"overwritten"}'})
        self.assertTrue(read_result.startswith("[ERR]"), read_result)
        self.assertTrue(write_result.startswith("[ERR]"), write_result)
        self.assertEqual(metadata.read_text(encoding="utf-8"), original)

    def test_rejects_non_regular_existing_targets(self):
        fifo = self.workspaces / "selected" / "pipe.md"
        try:
            os.mkfifo(fifo)
        except (OSError, AttributeError) as exc:
            self.skipTest(f"named pipes are unavailable: {exc}")
        result = self._tool({"path": "pipe.md", "content": "not a file"})
        self.assertTrue(result.startswith("[ERR]"), result)
        self.assertTrue(fifo.exists())

    def test_artifact_size_is_bounded(self):
        result = self._tool({
            "path": "too-large.md",
            "content": "x" * (llm_hub.ARTIFACT_MAX_BYTES + 1),
        })
        self.assertTrue(result.startswith("[ERR]"), result)
        self.assertFalse((self.workspaces / "selected" / "too-large.md").exists())


class ArtifactToolWorkspaceDispatchTests(unittest.TestCase):
    def test_provider_tool_calls_receive_the_explicit_workspace(self):
        tool_call = {
            "content": "",
            "reasoning": "",
            "tool_calls": [{
                "id": "call_1",
                "name": "workspace_read_write_artifact",
                "arguments": {"path": "storyboard.json"},
            }],
            "tokens": 1,
        }
        completed = {"content": "selesai", "reasoning": "", "tool_calls": [], "tokens": 1}

        for provider in ("openai", "gemini"):
            with self.subTest(provider=provider):
                parser_name = "_parse_gemini_response" if provider == "gemini" else "_parse_openai_response"
                handoff = (
                    {"contents": [], "system": "system prompt"}
                    if provider == "gemini"
                    else {"messages": [], "system": "system prompt"}
                )
                with patch.object(llm_hub, "_endpoint", return_value=("https://example.invalid", {})), \
                     patch.object(llm_hub, "_post_json", return_value={}), \
                     patch.object(llm_hub, parser_name, side_effect=[tool_call, completed]), \
                     patch.object(llm_hub, "_execute_tool", return_value="[OK] artifact") as execute:
                    result = llm_hub.direct_chat(
                        provider=provider,
                        model="gemini-flash" if provider == "gemini" else "gpt-test",
                        handoff=handoff,
                        user_prompt="Simpan artefak",
                        cfg={},
                        workspace="selected",
                    )

                self.assertEqual(result["content"], "selesai")
                execute.assert_called_once()
                self.assertEqual(execute.call_args.kwargs.get("workspace"), "selected")


if __name__ == "__main__":
    unittest.main()
