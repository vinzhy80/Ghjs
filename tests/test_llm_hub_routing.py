import unittest
from unittest.mock import patch

from engine import llm_hub


class ExplicitProviderRoutingTests(unittest.TestCase):
    @patch("engine.llm_hub.ut.summary", return_value={})
    @patch("engine.llm_hub.pc.is_configured", return_value=False)
    def test_unconfigured_explicit_provider_fails_when_fallback_disabled(
        self, _configured, _summary
    ):
        with self.assertRaises(llm_hub.HubError) as caught:
            llm_hub._resolve_route(
                "gemini", None, "medium", "test prompt", [], "", {"auto_fallback": False}
            )
        self.assertIn("belum dikonfigurasi", str(caught.exception))
        self.assertEqual(caught.exception.provider, "gemini")

    @patch("engine.llm_hub.ut.summary", return_value={})
    @patch("engine.llm_hub.pc.is_configured", return_value=True)
    @patch("engine.llm_hub.pc.get_model", return_value=None)
    def test_missing_explicit_model_fails_when_fallback_disabled(
        self, _get_model, _configured, _summary
    ):
        with self.assertRaises(llm_hub.HubError) as caught:
            llm_hub._resolve_route(
                "gemini", "removed-model", "medium", "test prompt", [], "", {"auto_fallback": False}
            )
        self.assertIn("tidak tersedia", str(caught.exception))
        self.assertEqual(caught.exception.provider, "gemini")

    @patch("engine.llm_hub.ut.summary", return_value={})
    @patch("engine.llm_hub.pc.is_configured", return_value=False)
    @patch(
        "engine.llm_hub.pc.get_model",
        side_effect=lambda provider, model, cfg: {"id": "antigravity-default"}
        if provider == "antigravity" else None,
    )
    @patch(
        "engine.llm_hub.tr.classify_task",
        return_value={"task_type": "general", "label": "General"},
    )
    def test_unconfigured_explicit_provider_can_fallback_when_enabled(
        self, _classify, _get_model, _configured, _summary
    ):
        route = llm_hub._resolve_route(
            "gemini", None, "medium", "test prompt", [], "", {"auto_fallback": True}
        )
        self.assertEqual(route["provider"], "antigravity")
        self.assertEqual(route["model"], "antigravity-default")


if __name__ == "__main__":
    unittest.main()
