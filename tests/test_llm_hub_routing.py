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

    def test_master_cli_tool_contract_exposes_voice_and_audio_commands(self):
        tool = next(
            item["function"]
            for item in llm_hub.TOOL_SCHEMAS
            if item.get("function", {}).get("name") == "run_studio_cli"
        )
        description = tool["description"].lower()
        self.assertIn("voice generate/master", description)
        self.assertIn("audio/bgm", description)
        self.assertIn("media assign", description)

    def test_unconfigured_explicit_provider_falls_back_to_free_router_when_enabled(self):
        fallback = {
            "provider": "gemini",
            "model": "gemini-3.8-flash",
            "kind": "direct",
            "task_type": "fast_chat",
            "label": "Chat",
            "profile": {"task_type": "fast_chat", "label": "Chat"},
            "fallback_chain": [],
        }
        with patch("engine.llm_hub.ut.summary", return_value={}), \
             patch("engine.llm_hub.pc.is_configured", return_value=False), \
             patch("engine.llm_hub.tr.classify_task",
                   return_value={"task_type": "fast_chat", "label": "Chat"}), \
             patch("engine.llm_hub.tr.select_best_route", return_value=fallback):
            route = llm_hub._resolve_route(
                "groq", None, "medium", "test prompt", [], "", {"auto_fallback": True}
            )
        self.assertEqual(route["provider"], "gemini")
        self.assertEqual(route["model"], "gemini-3.8-flash")

    def test_antigravity_cli_is_rejected_inside_content_studio(self):
        with self.assertRaises(llm_hub.HubError) as caught:
            llm_hub._resolve_route(
                "antigravity", None, "medium", "test prompt", [], "", {"auto_fallback": True}
            )
        self.assertIn("dinonaktifkan", str(caught.exception))

    def test_antigravity_cli_runner_is_defensively_blocked(self):
        with self.assertRaises(llm_hub.HubError) as caught:
            llm_hub.run_cli_agent("antigravity", "default", "", "test prompt")
        self.assertIn("tidak dapat dipanggil", str(caught.exception))



if __name__ == "__main__":
    unittest.main()
