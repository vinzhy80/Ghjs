import unittest

from engine.provider_config import get_model


class ExplicitModelSelectionTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "verified_models": {
                "gemini": [
                    {"id": "gemini-3.8-flash", "label": "Gemini 3.8 Flash"},
                    {"id": "gemini-3.5-flash-lite", "label": "Gemini 3.5 Flash-Lite"},
                ]
            }
        }

    def test_smart_auto_selects_first_verified_model(self):
        self.assertEqual(get_model("gemini", "smart-auto", self.config)["id"], "gemini-3.8-flash")

    def test_default_selects_first_verified_model(self):
        self.assertEqual(get_model("gemini", "default", self.config)["id"], "gemini-3.8-flash")

    def test_explicit_existing_model_is_preserved(self):
        self.assertEqual(get_model("gemini", "gemini-3.5-flash-lite", self.config)["id"], "gemini-3.5-flash-lite")

    def test_removed_explicit_model_is_not_silently_replaced(self):
        self.assertIsNone(get_model("gemini", "removed-model", self.config))


if __name__ == "__main__":
    unittest.main()
