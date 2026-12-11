import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import studio_cli
from engine.reference_dna import default_dna


class StudioCliSceneContractTests(unittest.TestCase):
    def run_split(self, narration, dna, project="scene_contract_qa"):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / project
            scripts = workspace / "scripts"
            scripts.mkdir(parents=True)
            (scripts / "main.txt").write_text(narration, encoding="utf-8")
            persisted = {}

            def save_project(_name, payload):
                persisted.clear()
                persisted.update(payload)

            with patch.object(studio_cli, "get_workspace_dir", return_value=str(workspace)), \
                 patch.object(studio_cli, "read_project_json", return_value={"aspect_ratio": dna["aspect_ratio"]}), \
                 patch.object(studio_cli, "write_project_json", side_effect=save_project), \
                 patch("engine.reference_dna.load_reference_dna", return_value=dna), \
                 patch.object(studio_cli, "emit_step"), \
                 patch.object(studio_cli, "emit_ui_sync"):
                result = studio_cli.cmd_script_split_scenes(project)

            return result, persisted

    def test_split_scenes_emits_complete_deterministic_scene_contract(self):
        dna = default_dna("9:16", "short")
        dna["visual_style_anchor"] = "documentary natural light, neutral palette"
        narration = (
            "Photographs preserve family memories across generations.\n\n"
            "Encrypted storage protects digital photos from accidental loss.\n\n"
            "Separate backup copies make recovery possible after hardware failure."
        )
        first, saved = self.run_split(narration, dna)
        second, _ = self.run_split(narration, dna)

        self.assertEqual(first["status"], "ok")
        self.assertEqual(first["scenes_count"], 3)
        self.assertEqual(saved["stage"], "visual")
        for index, scene in enumerate(first["scenes"]):
            with self.subTest(scene=index):
                self.assertEqual(scene["source_type"], "stock")
                self.assertTrue(scene["visual_goal"])
                self.assertEqual(scene["prompt"], scene["visual_goal"])
                self.assertGreater(len(scene["keywords"]), 0)
                self.assertFalse({"hook", "problem", "solution"} & set(scene["keywords"]))
                self.assertEqual(scene["style_anchor"], dna["visual_style_anchor"])
                self.assertIsInstance(scene["seed"], int)
                self.assertGreaterEqual(scene["seed"], 0)
                self.assertIsNone(scene["chapter"])
                self.assertEqual(scene["seed"], second["scenes"][index]["seed"])
        self.assertEqual(saved["scenes"], first["scenes"])

    def test_long_form_scene_contract_assigns_chapters_and_honors_source_priority(self):
        dna = default_dna("16:9", "long")
        dna["sources_priority"] = ["generate", "stock", "clip"]
        paragraphs = [
            f"Scene {index} shows a distinct visual change in the story."
            for index in range(1, 7)
        ]
        result, _ = self.run_split("\n\n".join(paragraphs), dna)

        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["scenes_count"], 6)
        self.assertEqual([scene["source_type"] for scene in result["scenes"]], ["generate"] * 6)
        self.assertEqual(
            [scene["chapter"] for scene in result["scenes"]],
            ["Bab 1", "Bab 1", "Bab 1", "Bab 1", "Bab 1", "Bab 2"],
        )
        self.assertTrue(all(scene["keywords"] for scene in result["scenes"]))

    def test_empty_script_is_rejected_without_mutating_project(self):
        dna = default_dna("16:9", "short")
        result, saved = self.run_split("   \n\n ", dna)
        self.assertEqual(result["status"], "error")
        self.assertIn("Naskah kosong", result["message"])
        self.assertEqual(saved, {})


if __name__ == "__main__":
    unittest.main()
