import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.build import resolve_plan_output_dir


class RenderOutputConfinementTests(unittest.TestCase):
    def _runtime_patches(self, workspaces_root, output_root):
        return (
            patch("engine.runtime.get_workspaces_dir", return_value=str(workspaces_root)),
            patch("engine.runtime.get_output_base_dir", return_value=str(output_root)),
        )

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
