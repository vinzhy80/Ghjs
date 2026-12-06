import unittest

from engine.task_router import select_best_route


def model(model_id="test-model", tools=False, multimodal=False, free=True):
    return {
        "id": model_id,
        "label": model_id,
        "free": free,
        "capabilities": {
            "tools": tools,
            "multimodal": multimodal,
            "reasoning": True,
        },
    }


def provider(provider_id, kind="direct", models=None):
    return {
        "id": provider_id,
        "label": provider_id,
        "kind": kind,
        "configured": True,
        "models": models or [model()],
    }


class FreeOnlyAutoRoutingTests(unittest.TestCase):
    def test_free_provider_wins_and_paid_or_custom_never_enter_fallback(self):
        catalog = {
            "providers": [
                provider("antigravity", kind="cli"),
                provider("custom"),
                provider("gemini"),
            ],
            "fallback_order": ["antigravity", "custom", "gemini"],
        }
        route = select_best_route(
            {"task_type": "fast_chat", "label": "Chat cepat",
             "requires_multimodal": False, "requires_tools": False},
            catalog,
        )
        self.assertEqual(route["provider"], "gemini")
        self.assertEqual(route["fallback_chain"], [])

    def test_auto_returns_clear_unavailable_when_only_paid_or_custom_exist(self):
        catalog = {
            "providers": [
                provider("antigravity", kind="cli"),
                provider("custom"),
            ],
            "fallback_order": ["antigravity", "custom"],
        }
        route = select_best_route(
            {"task_type": "deep_creative", "label": "Riset",
             "requires_multimodal": False, "requires_tools": False},
            catalog,
        )
        self.assertEqual(route["provider"], "")
        self.assertIn("provider gratis", route["no_provider_reason"])

    def test_non_free_model_is_never_selected_automatically(self):
        catalog = {
            "providers": [provider("gemini", models=[model("gemini-4-carbon", free=False)])],
            "fallback_order": ["gemini"],
        }
        route = select_best_route(
            {"task_type": "fast_chat", "label": "Chat",
             "requires_multimodal": False, "requires_tools": False},
            catalog,
        )
        self.assertEqual(route["provider"], "")

    def test_pipeline_requires_tools_capability(self):
        catalog = {
            "providers": [
                provider("gemini", models=[model(tools=False)]),
                provider("groq", models=[model("tool-model", tools=True)]),
            ],
            "fallback_order": ["gemini", "groq"],
        }
        route = select_best_route(
            {"task_type": "pipeline_execution", "label": "Produksi",
             "requires_multimodal": False, "requires_tools": True},
            catalog,
        )
        self.assertEqual(route["provider"], "groq")
        self.assertTrue(route["capabilities"]["tools"])

    def test_exhausted_quota_is_not_selected(self):
        catalog = {"providers": [provider("gemini")], "fallback_order": ["gemini"]}
        route = select_best_route(
            {"task_type": "fast_chat", "label": "Chat",
             "requires_multimodal": False, "requires_tools": False},
            catalog,
            {"providers": {"gemini": {"status": "exhausted"}}},
        )
        self.assertEqual(route["provider"], "")

    def test_quota_lookup_error_fails_closed(self):
        class BrokenQuota:
            def is_available(self, _provider):
                raise RuntimeError("quota store unavailable")

        catalog = {"providers": [provider("gemini")], "fallback_order": ["gemini"]}
        route = select_best_route(
            {"task_type": "fast_chat", "label": "Chat",
             "requires_multimodal": False, "requires_tools": False},
            catalog,
            BrokenQuota(),
        )
        self.assertEqual(route["provider"], "")


if __name__ == "__main__":
    unittest.main()
