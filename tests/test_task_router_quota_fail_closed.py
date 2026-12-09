import unittest
from contextlib import ExitStack
from unittest.mock import patch

from engine import llm_hub
from engine.task_router import select_best_route, _quota_ok


def _provider(provider_id="gemini"):
    return {
        "id": provider_id,
        "label": provider_id,
        "kind": "direct",
        "configured": True,
        "models": [{
            "id": "free-model",
            "label": "Free model",
            "free": True,
            "capabilities": {"tools": False, "multimodal": False},
        }],
    }


def _profile():
    return {
        "task_type": "fast_chat",
        "label": "Chat",
        "requires_multimodal": False,
        "requires_tools": False,
    }


class QuotaFailClosedTests(unittest.TestCase):
    def test_final_router_fallback_never_selects_exhausted_provider(self):
        catalog = {
            "providers": [_provider()],
            "fallback_order": ["gemini"],
        }
        route = select_best_route(
            _profile(), catalog,
            {"providers": {"gemini": {"status": "exhausted"}}},
        )
        self.assertEqual(route["provider"], "")
        self.assertIn("no_provider_reason", route)

    def test_missing_quota_tracker_fails_closed(self):
        catalog = {
            "providers": [_provider()],
            "fallback_order": ["gemini"],
        }

        self.assertFalse(_quota_ok("gemini", None))
        route = select_best_route(_profile(), catalog)

        self.assertEqual(route["provider"], "")
        self.assertIn("status kuota", route["no_provider_reason"])

    def test_quota_lookup_exception_fails_closed(self):
        class BrokenQuota:
            def is_available(self, _provider):
                raise RuntimeError("ledger unavailable")

        self.assertFalse(_quota_ok("gemini", BrokenQuota()))

    def test_unknown_quota_status_fails_closed(self):
        catalog = {
            "providers": [_provider()],
            "fallback_order": ["gemini"],
        }
        route = select_best_route(
            _profile(), catalog,
            {"providers": {"gemini": {"status": "unavailable"}}},
        )
        self.assertEqual(route["provider"], "")

    def test_router_does_not_select_provider_when_quota_lookup_fails(self):
        catalog = {
            "providers": [_provider()],
            "fallback_order": ["gemini"],
        }

        class BrokenQuota:
            def is_available(self, _provider):
                raise RuntimeError("ledger unavailable")

        route = select_best_route(_profile(), catalog, BrokenQuota())
        self.assertEqual(route["provider"], "")

    def test_agent_skips_exhausted_last_candidate_instead_of_calling_it(self):
        route = {
            "provider": "gemini",
            "model": "free-model",
            "kind": "direct",
            "configured": True,
            "profile": _profile(),
        }
        with ExitStack() as stack:
            stack.enter_context(patch.object(llm_hub.pc, "load_config", return_value={"auto_fallback": True}))
            stack.enter_context(patch.object(llm_hub, "_sync_working_memory"))
            stack.enter_context(patch.object(llm_hub, "_prefetch_url_context", return_value=("", [])))
            stack.enter_context(patch.object(llm_hub, "_resolve_route", return_value=route))
            stack.enter_context(patch.object(llm_hub, "_fallback_chain_for", return_value=[]))
            stack.enter_context(patch.object(llm_hub, "_probe_candidate", return_value=(True, "")))
            stack.enter_context(patch.object(
                llm_hub.ut, "reserve_request",
                return_value=(False, {"status": "exhausted"}),
            ))
            direct_chat = stack.enter_context(patch.object(llm_hub, "direct_chat"))
            with self.assertRaises(llm_hub.HubError):
                llm_hub.run_agent_turn("hello", provider="auto")
            direct_chat.assert_not_called()


    def test_missing_quota_status_fails_closed(self):
        self.assertFalse(_quota_ok("gemini", {"providers": {"gemini": {}}}))

    def test_agent_skips_candidate_when_quota_result_is_malformed(self):
        route = {
            "provider": "gemini",
            "model": "free-model",
            "kind": "direct",
            "configured": True,
            "profile": _profile(),
        }
        with ExitStack() as stack:
            stack.enter_context(patch.object(llm_hub.pc, "load_config", return_value={"auto_fallback": True}))
            stack.enter_context(patch.object(llm_hub, "_sync_working_memory"))
            stack.enter_context(patch.object(llm_hub, "_prefetch_url_context", return_value=("", [])))
            stack.enter_context(patch.object(llm_hub, "_resolve_route", return_value=route))
            stack.enter_context(patch.object(llm_hub, "_fallback_chain_for", return_value=[]))
            stack.enter_context(patch.object(llm_hub, "_probe_candidate", return_value=(True, "")))
            stack.enter_context(patch.object(
                llm_hub.ut, "reserve_request",
                return_value=(False, None),
            ))
            direct_chat = stack.enter_context(patch.object(llm_hub, "direct_chat"))
            with self.assertRaises(llm_hub.HubError):
                llm_hub.run_agent_turn("hello", provider="auto")
            direct_chat.assert_not_called()


if __name__ == "__main__":
    unittest.main()
