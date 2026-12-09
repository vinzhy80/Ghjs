import unittest
from unittest.mock import patch

from engine import llm_hub


class LlmHubQuotaFailClosedTests(unittest.TestCase):
    def _route(self):
        return {
            "provider": "gemini",
            "model": "gemini-test",
            "kind": "direct",
            "configured": True,
            "profile": {"task_type": "fast_chat"},
        }

    def _patch_route(self, quota_result):
        return [
            patch.object(llm_hub.pc, "load_config", return_value={"auto_fallback": True}),
            patch.object(llm_hub, "_sync_working_memory"),
            patch.object(llm_hub, "_prefetch_url_context", return_value=("", [])),
            patch.object(llm_hub, "_resolve_route", return_value=self._route()),
            patch.object(llm_hub, "_fallback_chain_for", return_value=[]),
            patch.object(llm_hub, "_probe_candidate", return_value=(True, "")),
            patch.object(
                llm_hub.ut,
                "reserve_request",
                side_effect=quota_result if isinstance(quota_result, Exception) else None,
                return_value=(False, quota_result) if not isinstance(quota_result, Exception) else None,
            ),
        ], patch.object(llm_hub, "direct_chat", return_value={"text": "should not run"})

    def test_last_candidate_exhausted_is_never_called(self):
        patches, direct = self._patch_route({"status": "exhausted"})
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], direct as direct_mock:
            with self.assertRaisesRegex(llm_hub.HubError, "kuota tidak tersedia"):
                llm_hub.run_agent_turn("buat ringkasan", provider="auto")
        direct_mock.assert_not_called()

    def test_quota_lookup_exception_is_not_permission_to_call_provider(self):
        patches, direct = self._patch_route(RuntimeError("ledger corrupt"))
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], direct as direct_mock:
            with self.assertRaisesRegex(llm_hub.HubError, "kuota tidak tersedia"):
                llm_hub.run_agent_turn("buat ringkasan", provider="auto")
        direct_mock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
