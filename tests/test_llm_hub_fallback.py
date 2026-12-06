import unittest
from unittest.mock import patch

from engine import llm_hub


class FreeProviderFallbackTests(unittest.TestCase):
    def _base_patches(self):
        return [
            patch.object(llm_hub.pc, "load_config", return_value={}),
            patch.object(llm_hub, "_sync_working_memory"),
            patch.object(llm_hub, "_prefetch_url_context", return_value=("", [])),
            patch.object(llm_hub, "_resolve_route", return_value={
                "provider": "gemini",
                "model": "gemini-3.5-flash-lite",
                "kind": "direct",
                "configured": True,
                "profile": {"task_type": "fast_chat"},
            }),
            patch.object(llm_hub, "_fallback_chain_for", return_value=[
                {"provider": "openrouter", "model": "openrouter/free", "kind": "direct"}
            ]),
            patch.object(llm_hub, "_probe_candidate", return_value=(True, "")),
            patch.object(llm_hub.cm, "build_handoff_payload", return_value={
                "messages": [], "contents": [], "system": "", "handoff_block": ""
            }),
            patch.object(llm_hub.cm, "record_turn"),
            patch.object(llm_hub.cm, "add_completed_step"),
            patch.object(llm_hub.ut, "record_usage"),
            patch.object(llm_hub.ut, "mark_retry_after"),
            patch.object(llm_hub, "_emit_meta"),
            patch.object(llm_hub, "_emit_think"),
            patch.object(llm_hub, "_emit_step"),
        ]

    def test_quota_or_429_falls_back_only_to_an_allowlisted_free_provider(self):
        calls = []
        def fake_direct_chat(provider, model, *args, **kwargs):
            calls.append((provider, model))
            if provider == "gemini":
                raise llm_hub.HubError(429, "free quota exhausted", provider="gemini")
            return {
                "content": "reply from free fallback",
                "model": "openrouter/free",
                "tokens": 25,
                "tool_steps": [],
                "multimodal": False,
            }

        patches = self._base_patches()
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], \
             patches[6], patches[7], patches[8], patches[9], patches[10], patches[11], \
             patches[12], patches[13], patch.object(llm_hub, "direct_chat", side_effect=fake_direct_chat), \
             patch.object(llm_hub.ut, "quota_status", return_value={"status": "available"}):
            result = llm_hub.run_agent_turn("Write a short wildlife brief", provider="auto")

        self.assertEqual(calls, [
            ("gemini", "gemini-3.5-flash-lite"),
            ("openrouter", "openrouter/free"),
        ])
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["provider"], "openrouter")
        self.assertEqual(result["reply"], "reply from free fallback")
        self.assertEqual(result["meta"]["switchedFrom"], "gemini")

    def test_exhausted_primary_quota_is_skipped_without_calling_it(self):
        calls = []
        def fake_direct_chat(provider, model, *args, **kwargs):
            calls.append(provider)
            return {
                "content": "fallback response",
                "model": model,
                "tokens": 10,
                "tool_steps": [],
                "multimodal": False,
            }

        patches = self._base_patches()
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], \
             patches[6], patches[7], patches[8], patches[9], patches[10], patches[11], \
             patches[12], patches[13], patch.object(llm_hub, "direct_chat", side_effect=fake_direct_chat), \
             patch.object(llm_hub.ut, "quota_status", side_effect=[
                 {"status": "exhausted"}, {"status": "available"}
             ]):
            result = llm_hub.run_agent_turn("Write a short wildlife brief", provider="auto")

        self.assertEqual(calls, ["openrouter"])
        self.assertEqual(result["provider"], "openrouter")


if __name__ == "__main__":
    unittest.main()
