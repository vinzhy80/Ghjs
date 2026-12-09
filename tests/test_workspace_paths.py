import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import studio_cli
from engine.assets import local_worker, router, stock_worker
from engine.reference_dna import default_dna, save_reference_dna
from engine.workspace_paths import get_workspace_path, validate_workspace_name


class WorkspacePathValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.content_root = Path(self.temp.name) / "ContentStudio"
        self.workspaces = self.content_root / "workspaces"
        self.workspaces.mkdir(parents=True)
        (self.workspaces / "demo").mkdir()

    def use_workspace_root(self):
        return patch(
            "engine.workspace_paths.get_workspaces_dir",
            return_value=str(self.workspaces),
        )

    def test_valid_workspace_resolves_as_direct_child(self):
        with self.use_workspace_root():
            self.assertEqual(
                Path(get_workspace_path("demo")),
                self.workspaces / "demo",
            )
            self.assertEqual(validate_workspace_name(" demo "), "demo")

    def test_traversal_and_malformed_names_are_rejected(self):
        invalid_names = (
            "",
            " ",
            ".",
            "..",
            "../demo",
            "demo/..",
            "/tmp/demo",
            r"demo\\..\\other",
            "demo\nother",
        )
        with self.use_workspace_root():
            for name in invalid_names:
                with self.subTest(name=name):
                    with self.assertRaises(ValueError):
                        get_workspace_path(name)

    def test_symlinked_workspace_is_rejected(self):
        outside = Path(self.temp.name) / "outside"
        outside.mkdir()
        (self.workspaces / "linked").symlink_to(outside, target_is_directory=True)
        with self.use_workspace_root():
            with self.assertRaisesRegex(ValueError, "symlink"):
                get_workspace_path("linked")

    def test_symlinked_workspaces_root_is_rejected(self):
        alias = Path(self.temp.name) / "workspaces-link"
        alias.symlink_to(self.workspaces, target_is_directory=True)
        with patch("engine.workspace_paths.get_workspaces_dir", return_value=str(alias)):
            with self.assertRaisesRegex(ValueError, "symlink"):
                get_workspace_path("demo")

    def test_reference_dna_cannot_write_to_parent_of_workspaces(self):
        parent_dna = self.content_root / "reference_dna.json"
        with self.use_workspace_root():
            with self.assertRaises(ValueError):
                save_reference_dna("..", default_dna())
        self.assertFalse(parent_dna.exists())

    def test_path_helpers_and_asset_workers_reject_parent_aliases(self):
        with self.use_workspace_root():
            operations = (
                lambda: studio_cli.get_workspace_dir("../demo"),
                lambda: studio_cli.get_project_memory_path("../demo"),
                lambda: router.project_dir(".."),
                lambda: router.resolve_assets(".."),
                lambda: local_worker.project_dir("../demo"),
                lambda: stock_worker.used_assets_path(".."),
            )
            for operation in operations:
                with self.subTest(operation=operation):
                    with self.assertRaises(ValueError):
                        operation()

    def test_cli_reference_dna_reports_invalid_project_without_writing(self):
        parent_dna = self.content_root / "reference_dna.json"
        with self.use_workspace_root():
            result = studio_cli.cmd_save_reference_dna("../demo", aspect_ratio="16:9")
        self.assertEqual(result["status"], "error")
        self.assertIn("workspace", result["message"].lower())
        self.assertFalse(parent_dna.exists())


if __name__ == "__main__":
    unittest.main()
