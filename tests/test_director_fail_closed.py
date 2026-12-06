import unittest
from unittest.mock import patch

from engine.director import apply_hard_guardrails


class DirectorFailClosedTests(unittest.TestCase):
    def setUp(self):
        self.media = [{
            "path": "/tmp/verified-clip.mp4",
            "filename": "verified-clip.mp4",
            "is_image": False,
            "duration": 4.0,
            "aspect": "16:9",
            "has_video": True,
        }]

    def test_empty_scene_plan_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "tidak boleh dibuat"):
            apply_hard_guardrails(
                plan={"segments": []},
                workspace="test-workspace",
                project="test-project",
                media_specs=self.media,
                target_duration=4.0,
            )

    def test_unverified_media_reference_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "tidak tersedia/terverifikasi"):
            apply_hard_guardrails(
                plan={"segments": [{"source": "/tmp/not-in-the-media-list.mp4",
                                    "start": 0, "end": 4}]},
                workspace="test-workspace",
                project="test-project",
                media_specs=self.media,
                target_duration=4.0,
            )

    def test_output_contract_uses_workspace_ratio_not_vertical_default(self):
        with patch("engine.director.get_production_output_contract",
                   return_value=("1:1", "1080x1080")):
            result = apply_hard_guardrails(
                plan={"segments": [{"source": "/tmp/verified-clip.mp4",
                                    "start": 0, "end": 4}]},
                workspace="test-workspace",
                project="test-project",
                media_specs=self.media,
                target_duration=4.0,
            )
        self.assertEqual(result["output"]["aspect"], "1:1")
        self.assertEqual(result["output"]["resolution"], "1080x1080")


if __name__ == "__main__":
    unittest.main()
