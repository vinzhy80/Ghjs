import unittest

from engine.provider_config import (
    is_free_gemini_chat_model,
    is_openrouter_free_model,
    GEMINI_FAST_MODEL,
    GEMINI_FAST_FALLBACK,
    GEMINI_VISION_MODEL,
    GEMINI_VISION_FALLBACKS,
    GEMINI_DEEP_MODELS,
)
from engine.router import DEFAULT_MODELS


class FreeModelCatalogTests(unittest.TestCase):
    def test_only_confirmed_gemini_free_chat_models_are_allowed(self):
        self.assertTrue(is_free_gemini_chat_model("gemini-3.8-flash"))
        self.assertTrue(is_free_gemini_chat_model("gemini-3.7-flash"))
        self.assertTrue(is_free_gemini_chat_model("gemini-3.6-flash"))
        self.assertTrue(is_free_gemini_chat_model("gemini-3.5-flash-lite"))
        self.assertTrue(is_free_gemini_chat_model("gemini-3.1-flash-lite"))
        self.assertFalse(is_free_gemini_chat_model("gemini-4-carbon"))
        self.assertFalse(is_free_gemini_chat_model("gemini-3.1-pro-preview"))

    def test_all_automatic_gemini_defaults_and_fallbacks_are_allowlisted(self):
        defaults = [
            GEMINI_FAST_MODEL,
            GEMINI_FAST_FALLBACK,
            GEMINI_VISION_MODEL,
            *GEMINI_VISION_FALLBACKS,
            *GEMINI_DEEP_MODELS,
            DEFAULT_MODELS["gemini"],
            DEFAULT_MODELS["gemini_fast"],
            DEFAULT_MODELS["gemini_fast_fallback"],
            DEFAULT_MODELS["gemini_vision"],
            DEFAULT_MODELS["gemini_vision_fallback"],
            DEFAULT_MODELS["gemini_deep"],
        ]
        self.assertTrue(all(is_free_gemini_chat_model(model) for model in defaults))

    def test_openrouter_requires_free_variant_or_free_router(self):
        self.assertTrue(is_openrouter_free_model("openrouter/free"))
        self.assertTrue(is_openrouter_free_model("nvidia/some-model:free"))
        self.assertFalse(is_openrouter_free_model("openai/gpt-oss-120b"))
        self.assertFalse(is_openrouter_free_model("some-model-with-free-in-name"))


if __name__ == "__main__":
    unittest.main()
