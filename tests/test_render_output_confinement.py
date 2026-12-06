import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.build import resolve_plan_input_path, resolve_plan_output_dir, validate_plan


class RenderOutputConfinementTests(unittest.TestCase):
    def _runtime_patches(self, workspaces_root, output_root):
        return (
            patch("engine.runtime.get_workspaces_dir", return_value=str(workspaces_root)),
            patch("engine.runtime.get_output_base_dir", return_value=str(output_root)),
        )

    def test_media_inputs_are_limited_to_workspace_and_import_roots(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspaces = root / "workspaces"
            workspace = workspaces / "alpha"
            (workspace / "plans").mkdir(parents=True)
            assets = root / "assets"
            inbox = root / "inbox"
            output = root / "output"
            library_media = root / "library" / "media"
            for folder in (assets, inbox, output, library_media):
                folder.mkdir(parents=True)
            plan_file = workspace / "plans" / "plan.json"
            plan_file.write_text("{}", encoding="utf-8")
            workspace_media = workspace / "animal.mp4"
            asset_media = assets / "animal.mp4"
            inbox_media = inbox / "voice.mp3"
            output_media = output / "previous.mp4"
            library_media_file = library_media / "downloaded.mp4"
            for path in (workspace_media, asset_media, inbox_media, output_media, library_media_file):
                path.write_bytes(b"media")

            with (
                patch("engine.runtime.get_workspaces_dir", return_value=str(workspaces)),
                patch("engine.runtime.get_assets_dir", return_value=str(assets)),
                patch("engine.runtime.get_inbox_dir", return_value=str(inbox)),
                patch("engine.runtime.get_output_base_dir", return_value=str(output)),
                patch("engine.runtime.get_root_dir", return_value=str(root)),
            ):
                resolved = [
                    resolve_plan_input_path(str(path), str(plan_file))
                    for path in (workspace_media, asset_media, inbox_media, output_media, library_media_file)
                ]

            self.assertEqual(resolved, [str(path.resolve()) for path in (workspace_media, asset_media, inbox_media, output_media, library_media_file)])

    def test_media_input_cannot_read_private_files_or_symlink_escapes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspaces = root / "workspaces"
            workspace = workspaces / "alpha"
            (workspace / "plans").mkdir(parents=True)
            assets = root / "assets"
            inbox = root / "inbox"
            output = root / "output"
            private = root / "private"
            for folder in (assets, inbox, output, private):
                folder.mkdir()
            plan_file = workspace / "plans" / "plan.json"
            plan_file.write_text("{}", encoding="utf-8")
            secret = private / "secret.txt"
            secret.write_text("private", encoding="utf-8")
            link = workspace / "secret-link.txt"
            link.symlink_to(secret)

            with (
                patch("engine.runtime.get_workspaces_dir", return_value=str(workspaces)),
                patch("engine.runtime.get_assets_dir", return_value=str(assets)),
                patch("engine.runtime.get_inbox_dir", return_value=str(inbox)),
                patch("engine.runtime.get_output_base_dir", return_value=str(output)),
                patch("engine.runtime.get_root_dir", return_value=str(root)),
            ):
                for path in (secret, link):
                    with self.subTest(path=path):
                        with self.assertRaisesRegex(ValueError, "di luar workspace"):
                            resolve_plan_input_path(str(path), str(plan_file))

    def test_malformed_plan_structure_fails_preflight_without_raising(self):
        self.assertFalse(validate_plan(None, "/tmp/invalid-plan.json"))
        self.assertFalse(validate_plan({"output": []}, "/tmp/invalid-plan.json"))

    def test_allows_output_inside_plan_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspaces = root / "workspaces"
            workspace = workspaces / "alpha"
            (workspace / "plans").mkdir(parents=True)
            output = root / "configured-output"
            output.mkdir()
            plan_file = workspace / "plans" / "plan.json"
            target = workspace / "renders"
            plan_file.write_text("{}", encoding="utf-8")

            p1, p2 = self._runtime_patches(workspaces, output)
            with p1, p2:
                resolved = resolve_plan_output_dir(
                    {"output": {"out_dir": str(target)}},
                    str(plan_file),
                )

            self.assertEqual(resolved, str(target.resolve()))

    def test_relative_output_dir_resolves_inside_plan_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspaces = root / "workspaces"
            workspace = workspaces / "alpha"
            (workspace / "plans").mkdir(parents=True)
            output = root / "configured-output"
            output.mkdir()
            plan_file = workspace / "plans" / "plan.json"
            plan_file.write_text("{}", encoding="utf-8")

            p1, p2 = self._runtime_patches(workspaces, output)
            with p1, p2:
                resolved = resolve_plan_output_dir(
                    {"output": {"out_dir": "renders"}},
                    str(plan_file),
                )

            self.assertEqual(resolved, str((workspace / "renders").resolve()))

    def test_relative_output_traversal_cannot_reach_another_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspaces = root / "workspaces"
            alpha = workspaces / "alpha"
            beta = workspaces / "beta"
            (alpha / "plans").mkdir(parents=True)
            beta.mkdir(parents=True)
            output = root / "configured-output"
            output.mkdir()
            plan_file = alpha / "plans" / "plan.json"
            plan_file.write_text("{}", encoding="utf-8")

            p1, p2 = self._runtime_patches(workspaces, output)
            with p1, p2:
                with self.assertRaises(ValueError):
                    resolve_plan_output_dir(
                        {"output": {"out_dir": "../beta/renders"}},
                        str(plan_file),
                    )

    def test_rejects_output_inside_a_different_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspaces = root / "workspaces"
            alpha = workspaces / "alpha"
            beta = workspaces / "beta"
            (alpha / "plans").mkdir(parents=True)
            beta.mkdir(parents=True)
            output = root / "configured-output"
            output.mkdir()
            plan_file = alpha / "plans" / "plan.json"
            plan_file.write_text("{}", encoding="utf-8")

            p1, p2 = self._runtime_patches(workspaces, output)
            with p1, p2:
                with self.assertRaisesRegex(ValueError, "output root ContentStudio"):
                    resolve_plan_output_dir(
                        {"output": {"out_dir": str(beta / "renders")}},
                        str(plan_file),
                    )

    def test_default_output_uses_configured_output_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspaces = root / "workspaces"
            workspace = workspaces / "alpha"
            (workspace / "plans").mkdir(parents=True)
            output = root / "configured-output"
            output.mkdir()
            plan_file = workspace / "plans" / "plan.json"
            plan_file.write_text("{}", encoding="utf-8")

            p1, p2 = self._runtime_patches(workspaces, output)
            with p1, p2:
                resolved = resolve_plan_output_dir(
                    {"output": {"out_dir": "./out"}},
                    str(plan_file),
                )

            self.assertEqual(resolved, str(output.resolve()))

    def test_rejects_arbitrary_output_for_non_workspace_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspaces = root / "workspaces"
            workspaces.mkdir()
            output = root / "configured-output"
            output.mkdir()
            plan_file = root / "legacy-plan.json"
            plan_file.write_text("{}", encoding="utf-8")

            p1, p2 = self._runtime_patches(workspaces, output)
            with p1, p2:
                with self.assertRaises(ValueError):
                    resolve_plan_output_dir(
                        {"output": {"out_dir": str(root / "arbitrary")}},
                        str(plan_file),
                    )


if __name__ == "__main__":
    unittest.main()
