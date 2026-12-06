import unittest

from engine.provider_config import get_model


class ExplicitModelSelectionTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "verified_models": {
                "gemini": [
                    {"id": "model-a", "label": "Model A"},
                    {"id": "model-b", "label": "Model B"},
                ]
            }
        }

    def test_smart_auto_selects_first_verified_model(self):
        self.assertEqual(get_model("gemini", "smart-auto", self.config)["id"], "model-a")

    def test_default_selects_first_verified_model(self):
        self.assertEqual(get_model("gemini", "default", self.config)["id"], "model-a")

    def test_explicit_existing_model_is_preserved(self):
        self.assertEqual(get_model("gemini", "model-b", self.config)["id"], "model-b")

    def test_removed_explicit_model_is_not_silently_replaced(self):
        self.assertIsNone(get_model("gemini", "removed-model", self.config))


if __name__ == "__main__":
    unittest.main()
