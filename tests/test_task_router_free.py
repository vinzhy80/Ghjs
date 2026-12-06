import unittest

from engine.task_router import select_best_route


def model(model_id):
    return {"id": model_id, "label": model_id, "capabilities": {
        "multimodal": True, "tools": True, "reasoning": True, "speed": "deep"
    }}


class FreeAutoRoutingTests(unittest.TestCase):
    def test_paid_or_unverified_providers_are_not_auto_selected(self):
        catalog = {
            "providers": [
                {"id": "groq", "configured": True, "kind": "direct", "models": [model("paid-model")]},
                {"id": "cerebras", "configured": True, "kind": "direct", "models": [model("paid-model")]},
                {"id": "antigravity", "configured": True, "kind": "cli", "models": [model("default")]},
                {"id": "custom", "configured": True, "kind": "direct", "models": [model("custom-model")]},
            ],
            "fallback_order": ["groq", "cerebras", "antigravity", "custom"],
        }
        profile = {"task_type": "fast_chat", "requires_multimodal": False, "requires_tools": False, "label": "Chat cepat"}
        route = select_best_route(profile, catalog)
        self.assertEqual(route["provider"], "")
        self.assertIn("gratis", route["no_provider_reason"].lower())

    def test_auto_fallback_contains_only_free_allowlisted_providers(self):
        catalog = {
            "providers": [
                {"id": "groq", "configured": True, "kind": "direct", "models": [model("paid-model")]},
                {"id": "gemini", "configured": True, "kind": "direct", "models": [model("gemini-3.5-flash-lite")]},
                {"id": "openrouter", "configured": True, "kind": "direct", "models": [model("openrouter/free")]},
                {"id": "antigravity", "configured": True, "kind": "cli", "models": [model("default")]},
            ],
            "fallback_order": ["groq", "antigravity", "openrouter", "gemini"],
        }
        profile = {"task_type": "fast_chat", "requires_multimodal": False, "requires_tools": False, "label": "Chat cepat"}
        route = select_best_route(profile, catalog)
        self.assertEqual(route["provider"], "gemini")
        self.assertEqual([x["provider"] for x in route["fallback_chain"]], ["openrouter"])


if __name__ == "__main__":
    unittest.main()
