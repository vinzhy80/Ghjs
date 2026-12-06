import os
import tempfile
import unittest
from unittest.mock import patch

from engine.safe_fs import (\n    UnsafeAgentPath,\n    atomic_write_agent_text,\n    require_regular_file,\n    resolve_agent_path,\n)


class AgentFilesystemPolicyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.temp.name)
        self.workspaces = os.path.join(self.root, "workspaces")
        os.makedirs(self.workspaces)
        self.workspace = os.path.join(self.workspaces, "demo")
        os.makedirs(self.workspace)
        self.policy = patch("engine.safe_fs.get_root_dir", return_value=self.root)
        self.policy.start()
        self.addCleanup(self.policy.stop)
        self.addCleanup(self.temp.cleanup)

    def resolve(self, value, **kwargs):
        return resolve_agent_path(value, **kwargs)

    def test_resolves_relative_and_absolute_paths_inside_root(self):
        expected = os.path.join(self.workspace, "project.json")
        self.assertEqual(self.resolve("workspaces/demo/project.json"), expected)
        self.assertEqual(self.resolve(expected), expected)

    def test_rejects_parent_traversal_outside_root(self):
        with self.assertRaises(UnsafeAgentPath):
            self.resolve("../outside.txt")

    def test_rejects_absolute_path_outside_root(self):
        with tempfile.TemporaryDirectory() as outside:
            with self.assertRaises(UnsafeAgentPath):
                self.resolve(os.path.join(outside, "secret.txt"))

    def test_rejects_symlink_component_even_when_target_is_inside_root(self):
        target = os.path.join(self.workspace, "real")
        os.makedirs(target)
        link = os.path.join(self.workspace, "linked")
        os.symlink(target, link)
        with self.assertRaises(UnsafeAgentPath):
            self.resolve("workspaces/demo/linked/file.txt")

    def test_rejects_symlink_escape(self):
        with tempfile.TemporaryDirectory() as outside:
            with open(os.path.join(outside, "secret.txt"), "w", encoding="utf-8") as f:
                f.write("secret")
            os.symlink(outside, os.path.join(self.workspace, "escape"))
            with self.assertRaises(UnsafeAgentPath):
                self.resolve("workspaces/demo/escape/secret.txt", must_exist=True)

    def test_rejects_sensitive_files_and_directories(self):
        for path in (
            ".env",
            ".env.production",
            ".git/config",
            ".cache/session.json",
            ".ssh/id_ed25519",
            "secrets/provider.json",
            "credentials/account.json",
            "certs/client.pem",
            "keys/provider.key",
        ):
            with self.subTest(path=path):
                with self.assertRaises(UnsafeAgentPath):
                    self.resolve(path)

    def test_root_is_readable_only_when_explicitly_allowed(self):
        with self.assertRaises(UnsafeAgentPath):
            self.resolve(".")
        self.assertEqual(self.resolve(".", allow_root=True), self.root)

    def test_must_exist_requires_existing_target(self):
        with self.assertRaises(UnsafeAgentPath):
            self.resolve("workspaces/demo/missing.json", must_exist=True)

    def test_additional_allowed_root_is_supported(self):
        external = tempfile.TemporaryDirectory()
        self.addCleanup(external.cleanup)
        path = os.path.join(external.name, "export.mp4")
        with open(path, "wb") as f:
            f.write(b"video")
        self.assertEqual(
            resolve_agent_path(path, allowed_roots=[self.root, external.name], must_exist=True),
            path,
        )


    def test_atomic_write_creates_and_replaces_files(self):
        target = os.path.join(self.workspace, "notes.txt")
        self.assertEqual(atomic_write_agent_text(target, "first"), target)
        self.assertEqual(atomic_write_agent_text(target, "second"), target)
        with open(target, "r", encoding="utf-8") as stream:
            self.assertEqual(stream.read(), "second")
        self.assertEqual(
            [name for name in os.listdir(self.workspace) if name.startswith(".cs-agent-")],
            [],
        )

    def test_atomic_write_rejects_symlink_target(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        protected = os.path.join(outside.name, "protected.txt")
        with open(protected, "w", encoding="utf-8") as stream:
            stream.write("keep")
        link = os.path.join(self.workspace, "linked.txt")
        os.symlink(protected, link)
        with self.assertRaises(UnsafeAgentPath):
            atomic_write_agent_text(link, "overwrite")
        with open(protected, "r", encoding="utf-8") as stream:
            self.assertEqual(stream.read(), "keep")
\n    def test_regular_file_guard_rejects_directories(self):
        with self.assertRaises(UnsafeAgentPath):
            require_regular_file(self.workspace)
        file_path = os.path.join(self.workspace, "note.txt")
        with open(file_path, "w", encoding="utf-8") as f:
            f.write("ok")
        require_regular_file(file_path)


if __name__ == "__main__":
    unittest.main()
