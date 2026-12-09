import io
import json
import unittest
from unittest.mock import patch

from engine import llm_hub, provider_config as pc, task_router


class _FakeResponse:
    status = 200

    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


class FreeProviderPolicyTests(unittest.TestCase):
    def test_gemini_catalog_discards_paid_and_unknown_cached_models(self):
        cfg = {
            "verified_models": {
                "gemini": [
                    {"id": "gemini-4-hydrogen", "free": False},
                    {"id": "gemini-3.8-flash", "free": False},
                    {"id": "gemini-4-carbon", "free": True},
                    {"id": "gemini-4-argon", "free": True},
                    {"id": "unknown-model", "free": True},
                ]
            }
        }
        models = pc.provider_models("gemini", cfg)
        ids = {model["id"] for model in models}
        self.assertEqual(ids, {"gemini-4-hydrogen", "gemini-3.8-flash"})
        self.assertTrue(all(model["free"] for model in models))
        self.assertTrue(all(model["auto_free"] is False for model in models))
        self.assertTrue(all(model["billing_tier_status"] == "unknown" for model in models))

        # Explicit manual model selection remains available; only Auto Router
        # is blocked while the project billing tier cannot be proven.
        selected = pc.get_model("gemini", "gemini-3.8-flash", cfg)
        self.assertIsNotNone(selected)
        self.assertTrue(selected["free"])
        self.assertFalse(selected["auto_free"])

    def test_openrouter_catalog_rejects_cached_suffix_without_zero_price_evidence(self):
        cfg = {
            "verified_models": {
                "openrouter": [
                    {"id": "vendor/paid-model", "free": True},
                    {"id": "vendor/free-model:free", "free": True},
                ]
            }
        }
        models = pc.provider_models("openrouter", cfg)
        self.assertEqual({model["id"] for model in models}, {"openrouter/free"})
        self.assertTrue(all(model["free"] for model in models))

    def test_openrouter_catalog_requires_both_cached_prices_to_be_zero(self):
        verified_at = int(pc.time.time())
        cfg = {
            "verified_models": {
                "openrouter": [
                    {
                        "id": "vendor/free-model:free",
                        "pricing_evidence": {
                            "source": "openrouter_models_api",
                            "prompt": "0",
                            "completion": "0",
                            "verified_at": verified_at,
                        },
                    },
                    {
                        "id": "vendor/newly-paid:free",
                        "pricing_evidence": {
                            "source": "openrouter_models_api",
                            "prompt": "0",
                            "completion": "0.000001",
                            "verified_at": verified_at,
                        },
                    },
                    {
                        "id": "vendor/missing-price:free",
                        "pricing_evidence": {
                            "source": "openrouter_models_api",
                            "prompt": "0",
                            "verified_at": verified_at,
                        },
                    },
                ]
            }
        }
        models = pc.provider_models("openrouter", cfg)
        ids = {model["id"] for model in models}
        self.assertEqual(ids, {"vendor/free-model:free", "openrouter/free"})
        self.assertTrue(all(model["free"] for model in models))

    def test_openrouter_cached_price_evidence_must_be_recent(self):
        now = 1_800_000_000
        cases = [
            ("vendor/fresh:free", now - 60),
            ("vendor/expired:free", now - pc.OPENROUTER_PRICING_EVIDENCE_TTL_SECONDS - 1),
            ("vendor/future:free", now + 1),
            ("vendor/boolean-time:free", False),
            ("vendor/missing-time:free", None),
        ]
        verified = []
        for model_id, verified_at in cases:
            evidence = {
                "source": "openrouter_models_api",
                "prompt": "0",
                "completion": "0",
            }
            if verified_at is not None:
                evidence["verified_at"] = verified_at
            verified.append({"id": model_id, "pricing_evidence": evidence})

        with patch("engine.provider_config.time.time", return_value=now):
            models = pc.provider_models("openrouter", {
                "verified_models": {"openrouter": verified}
            })

        model_ids = {model["id"] for model in models}
        self.assertEqual(model_ids, {"vendor/fresh:free", "openrouter/free"})

    def test_openrouter_requires_zero_prompt_and_completion_prices(self):
        self.assertTrue(pc._is_openrouter_free_model({
            "id": "vendor/model:free",
            "pricing": {"prompt": "0", "completion": "0"},
        }))
        self.assertFalse(pc._is_openrouter_free_model({
            "id": "vendor/model:free",
            "pricing": {"prompt": "0", "completion": "0.2"},
        }))
        self.assertFalse(pc._is_openrouter_free_model({
            "id": "vendor/model",
            "pricing": {"prompt": "0", "completion": "0"},
        }))
        self.assertFalse(pc._is_openrouter_free_model({
            "id": "vendor/model:free",
            "pricing": {"prompt": False, "completion": "0"},
        }))

    def test_groq_cerebras_and_custom_models_are_not_claimed_as_free(self):
        cfg = {
            "verified_models": {
                "groq": [{"id": "openai/gpt-oss-120b", "free": True}],
                "cerebras": [{"id": "qwen-3-235b", "free": True}],
            },
            "custom": {"model_id": "paid-custom", "base_url": "https://example.invalid"},
        }
        for provider in ("groq", "cerebras", "custom"):
            models = pc.provider_models(provider, cfg)
            self.assertTrue(models)
            self.assertTrue(all(model["free"] is False for model in models))

    def test_auto_router_excludes_gemini_when_project_free_tier_is_unverified(self):
        catalog = {
            "providers": [
                {
                    "id": "groq", "kind": "direct", "configured": True,
                    "models": [{"id": "paid-groq", "free": False,
                                "capabilities": {"multimodal": False, "tools": True}}],
                },
                {
                    "id": "gemini", "kind": "direct", "configured": True,
                    "models": [{"id": "gemini-3.5-flash-lite", "free": True,
                                "auto_free": False, "billing_tier_status": "unknown",
                                "capabilities": {"multimodal": False, "tools": False}}],
                },
            ],
            "fallback_order": ["groq", "gemini"],
        }
        route = task_router.select_best_route(
            {"task_type": "fast_chat", "label": "Chat", "requires_multimodal": False,
             "requires_tools": False},
            catalog,
        )
        self.assertEqual(route["provider"], "")
        self.assertIn("Belum ada model AI gratis", route["no_provider_reason"])

    @patch("engine.provider_config.is_configured", return_value=False)
    def test_auto_router_does_not_fall_back_to_a_paid_only_provider(self, _configured):
        catalog = {
            "providers": [{
                "id": "groq", "kind": "direct", "configured": True,
                "models": [{"id": "paid-groq", "free": False,
                            "capabilities": {"multimodal": False, "tools": True}}],
            }],
            "fallback_order": ["groq"],
        }
        route = task_router.select_best_route(
            {"task_type": "fast_chat", "label": "Chat", "requires_multimodal": False,
             "requires_tools": False},
            catalog,
        )
        self.assertEqual(route["provider"], "")
        self.assertIn("Belum ada model AI gratis", route["no_provider_reason"])

    def test_legacy_antigravity_selection_migrates_to_auto(self):
        cfg = pc._merge_defaults({
            "active_provider": "antigravity",
            "active_model": "default",
            "fallback_order": ["antigravity", "gemini"],
        })
        self.assertEqual(cfg["active_provider"], "auto")
        self.assertEqual(cfg["active_model"], "smart-auto")
        self.assertNotIn("antigravity", cfg["fallback_order"])

    def test_antigravity_is_not_a_supported_provider(self):
        self.assertNotIn("antigravity", pc.PROVIDER_IDS)
        self.assertEqual(pc.provider_models("antigravity", pc.default_config()), [])

    def test_changing_provider_key_invalidates_old_verified_model_catalog(self):
        cfg = pc.default_config()
        cfg["keys"]["gemini"] = "old-key"
        cfg["verified_models"]["gemini"] = [{"id": "gemini-3.8-flash", "free": True}]
        with patch("engine.provider_config.load_config", return_value=cfg), \
             patch("engine.provider_config.save_config", return_value=True):
            pc.apply_settings({"keys": {"gemini": "new-key"}})
        self.assertEqual(cfg["keys"]["gemini"], "new-key")
        self.assertEqual(cfg["verified_models"]["gemini"], [])

    def test_gemini_model_discovery_uses_header_and_free_allowlist(self):
        cfg = pc.default_config()
        payload = {
            "models": [
                {"name": "models/gemini-3.8-flash", "displayName": "Gemini 3.8 Flash",
                 "supportedGenerationMethods": ["generateContent"], "inputTokenLimit": 100000},
                {"name": "models/gemini-4-hydrogen", "displayName": "Gemini 4 Hydrogen",
                 "supportedGenerationMethods": ["generateContent"], "inputTokenLimit": 100000},
                {"name": "models/gemini-4-carbon", "displayName": "Gemini 4 Carbon",
                 "supportedGenerationMethods": ["generateContent"], "inputTokenLimit": 100000},
            ]
        }
        captured = []

        def fake_urlopen(request, timeout=15):
            captured.append(request)
            return _FakeResponse(payload)

        with patch("engine.provider_config.load_config", return_value=cfg), \
             patch("engine.provider_config.save_config", return_value=True), \
             patch("engine.provider_config.urllib.request.urlopen", side_effect=fake_urlopen):
            result = pc.verify_and_fetch_models("gemini", api_key="secret-gemini-key")

        self.assertTrue(result["ok"])
        self.assertEqual({m["id"] for m in result["models"]},
                         {"gemini-3.8-flash", "gemini-4-hydrogen"})
        request = captured[0]
        self.assertNotIn("secret-gemini-key", request.full_url)
        headers = {key.lower(): value for key, value in request.header_items()}
        self.assertEqual(headers.get("x-goog-api-key"), "secret-gemini-key")
        self.assertTrue(all(
            model["capabilities"] == pc._caps()
            for model in result["models"]
        ), "generateContent alone must not be treated as image or tool capability evidence")

    @patch("engine.llm_hub.pc.resolve_key", return_value="secret-gemini-key")
    @patch("engine.llm_hub.pc.resolve_base_url",
           return_value="https://generativelanguage.googleapis.com/v1beta")
    def test_gemini_generation_uses_only_x_goog_api_key_header(self, _base, _key):
        url, headers = llm_hub._endpoint(
            "gemini", "gemini-3.8-flash", {}, stream=True
        )
        self.assertIn(":streamGenerateContent?alt=sse", url)
        self.assertNotIn("secret-gemini-key", url)
        self.assertEqual(headers.get("x-goog-api-key"), "secret-gemini-key")
        self.assertNotIn("Authorization", headers)


    def test_cached_capability_flags_without_evidence_are_forced_off(self):
        cfg = {
            "verified_models": {
                "gemini": [{
                    "id": "gemini-3.8-flash", "free": True,
                    "capabilities": {"multimodal": True, "tools": True, "reasoning": True},
                }],
                "groq": [{
                    "id": "groq-model", "free": True,
                    "capabilities": {"multimodal": True, "tools": True, "reasoning": True},
                }],
                "cerebras": [{
                    "id": "cerebras-model", "free": True,
                    "capabilities": {"multimodal": True, "tools": True, "reasoning": True},
                }],
                "openrouter": [{
                    "id": "vendor/legacy:free", "free": True,
                    "capabilities": {"multimodal": True, "tools": True, "reasoning": True},
                }],
            },
            "custom": {"model_id": "custom", "base_url": "https://example.invalid", "multimodal": True},
        }
        for provider in ("gemini", "groq", "cerebras"):
            models = pc.provider_models(provider, cfg)
            self.assertTrue(models)
            self.assertTrue(all(model["capabilities"] == pc._caps() for model in models))

        openrouter_models = pc.provider_models("openrouter", cfg)
        self.assertTrue(openrouter_models)
        self.assertTrue(all(
            model["capabilities"] == pc._caps()
            for model in openrouter_models if model["id"] != "openrouter/free"
        ))
        free_router = next(model for model in openrouter_models if model["id"] == "openrouter/free")
        self.assertTrue(free_router["capabilities"]["multimodal"])
        self.assertTrue(free_router["capabilities"]["tools"])
        self.assertFalse(pc.provider_models("custom", cfg)[0]["capabilities"]["tools"])

    def test_openrouter_free_router_covers_multimodal_and_tool_profiles(self):
        cfg = pc.default_config()
        cfg["verified_models"] = {"openrouter": []}
        models = pc.provider_models("openrouter", cfg)
        free_router = next(model for model in models if model["id"] == "openrouter/free")

        self.assertTrue(free_router["free"])
        self.assertTrue(free_router["capabilities"]["multimodal"])
        self.assertTrue(free_router["capabilities"]["tools"])
        self.assertFalse(free_router["capabilities"]["reasoning"])

        catalog = {
            "providers": [{
                "id": "openrouter",
                "label": "OpenRouter",
                "kind": "direct",
                "configured": True,
                "models": models,
            }],
            "fallback_order": ["openrouter"],
        }
        visual_route = task_router.select_best_route(
            {
                "task_type": "multimodal_visual",
                "label": "Visual",
                "requires_multimodal": True,
                "requires_tools": False,
            },
            catalog,
            {"providers": {"openrouter": {"status": "ok"}}},
        )
        pipeline_route = task_router.select_best_route(
            {
                "task_type": "pipeline_execution",
                "label": "Pipeline",
                "requires_multimodal": False,
                "requires_tools": True,
            },
            catalog,
            {"providers": {"openrouter": {"status": "ok"}}},
        )

        self.assertEqual(visual_route["model"], "openrouter/free")
        self.assertEqual(pipeline_route["model"], "openrouter/free")
        self.assertEqual(visual_route["fallback_chain"], [])
        self.assertEqual(pipeline_route["fallback_chain"], [])

    def test_openrouter_capabilities_require_explicit_model_catalog_evidence(self):
        cfg = pc.default_config()
        payload = {
            "data": [
                {
                    "id": "vendor/vision:free",
                    "name": "Vision Free",
                    "pricing": {"prompt": "0", "completion": "0"},
                    "architecture": {"modality": "text+image->text"},
                    "supported_parameters": ["tools", "tool_choice", "reasoning"],
                    "context_length": 64000,
                },
                {
                    "id": "vendor/text:free",
                    "name": "Text Free",
                    "pricing": {"prompt": "0", "completion": "0"},
                    "architecture": {"modality": "text->text"},
                    "supported_parameters": ["response_format"],
                    "context_length": 32000,
                },
                {
                    "id": "vendor/paid:free",
                    "name": "Not Free",
                    "pricing": {"prompt": "0", "completion": "0.1"},
                    "architecture": {"modality": "text+image->text"},
                    "supported_parameters": ["tools"],
                },
            ]
        }
        requests = []

        def fake_urlopen(request, timeout=15):
            requests.append(request.full_url)
            if request.full_url.endswith("/auth/key"):
                return _FakeResponse({"data": {}})
            return _FakeResponse(payload)

        with (
            patch("engine.provider_config.load_config", return_value=cfg),
            patch("engine.provider_config.save_config", return_value=True),
            patch("engine.provider_config.urllib.request.urlopen", side_effect=fake_urlopen),
            patch("engine.provider_config.time.time", return_value=1_800_000_000),
        ):
            result = pc.verify_and_fetch_models("openrouter", api_key="secret-openrouter-key")

        self.assertTrue(result["ok"])
        by_id = {model["id"]: model for model in result["models"]}
        self.assertEqual(set(by_id), {"vendor/vision:free", "vendor/text:free", "openrouter/free"})
        self.assertTrue(by_id["vendor/vision:free"]["capabilities"]["multimodal"])
        self.assertTrue(by_id["vendor/vision:free"]["capabilities"]["tools"])
        self.assertTrue(by_id["vendor/vision:free"]["capabilities"]["reasoning"])
        self.assertFalse(by_id["vendor/text:free"]["capabilities"]["multimodal"])
        self.assertFalse(by_id["vendor/text:free"]["capabilities"]["tools"])
        self.assertTrue(by_id["openrouter/free"]["capabilities"]["multimodal"])
        self.assertTrue(by_id["openrouter/free"]["capabilities"]["tools"])
        self.assertFalse(by_id["openrouter/free"]["capabilities"]["reasoning"])
        self.assertEqual(
            by_id["vendor/vision:free"]["pricing_evidence"],
            {"source": "openrouter_models_api", "prompt": "0", "completion": "0", "verified_at": 1_800_000_000},
        )
        self.assertEqual(
            by_id["vendor/text:free"]["pricing_evidence"],
            {"source": "openrouter_models_api", "prompt": "0", "completion": "0", "verified_at": 1_800_000_000},
        )
        self.assertNotIn("secret-openrouter-key", " ".join(requests))


if __name__ == "__main__":
    unittest.main()
