import unittest

from engine import llm_hub, provider_config


class ReasoningCapabilityTests(unittest.TestCase):
    def test_custom_endpoint_defaults_to_no_reasoning_effort(self):
        config = {
            "custom": {
                "base_url": "https://openrouter.ai/api/v1",
                "api_key": "test-key",
                "model_id": "google/gemma-4-26b-a4b-it:free",
            },
        }
        model = provider_config.provider_models("custom", config)[0]
        self.assertFalse(model["capabilities"]["reasoning"])
        self.assertFalse(
            llm_hub._model_supports_reasoning_effort("custom", model["id"], config)
        )

    def test_custom_endpoint_can_explicitly_enable_reasoning_effort(self):
        config = {
            "custom": {
                "base_url": "https://provider.example/v1",
                "api_key": "test-key",
                "model_id": "reasoning-model",
                "reasoning": True,
            },
        }
        model = provider_config.provider_models("custom", config)[0]
        self.assertTrue(model["capabilities"]["reasoning"])
        self.assertTrue(
            llm_hub._model_supports_reasoning_effort("custom", model["id"], config)
        )

    def test_openrouter_reasoning_effort_requires_catalogue_capability(self):
        config = {
            "keys": {"openrouter": "test-key"},
            "verified_models": {
                "openrouter": [{
                    "id": "google/gemma-4-26b-a4b-it:free",
                    "pricing_evidence": {
                        "source": "openrouter_models_api",
                        "prompt": "0",
                        "completion": "0",
                        "verified_at": "2026-12-11T00:00:00Z",
                    },
                    "capability_evidence": {
                        "source": "openrouter_models_api",
                        "modality": "text",
                        "supported_parameters": ["tools", "tool_choice"],
                    },
                }],
            },
        }
        self.assertFalse(
            llm_hub._model_supports_reasoning_effort(
                "openrouter", "google/gemma-4-26b-a4b-it:free", config
            )
        )

    def test_openrouter_reasoning_effort_is_enabled_only_for_reasoning_models(self):
        config = {
            "keys": {"openrouter": "test-key"},
            "verified_models": {
                "openrouter": [{
                    "id": "reasoning-model:free",
                    "pricing_evidence": {
                        "source": "openrouter_models_api",
                        "prompt": "0",
                        "completion": "0",
                        "verified_at": "2026-12-11T00:00:00Z",
                    },
                    "capability_evidence": {
                        "source": "openrouter_models_api",
                        "modality": "text",
                        "supported_parameters": ["tools", "tool_choice", "reasoning"],
                    },
                }],
            },
        }
        self.assertTrue(
            llm_hub._model_supports_reasoning_effort("openrouter", "reasoning-model:free", config)
        )

    def test_unknown_custom_provider_capabilities_fail_closed(self):
        config = {
            "custom": {
                "base_url": "https://provider.example/v1",
                "api_key": "test-key",
                "model_id": "unknown-model",
            },
        }
        self.assertFalse(
            llm_hub._model_supports_reasoning_effort("custom", "unknown-model", config)
        )


if __name__ == "__main__":
    unittest.main()
