import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import context_manager as cm
from engine import llm_hub


class ContextManagerPersistenceContractTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)
        self.state_path = self.root / "session_state.json"
        self.path_patch = patch.object(
            cm,
            "session_state_path",
            return_value=str(self.state_path),
        )
        self.path_patch.start()
        self.addCleanup(self.path_patch.stop)
        self.attachment = self.root / "sample.png"
        self.attachment.write_bytes(b"visual fixture")

    def test_record_turn_raises_when_atomic_persistence_returns_false(self):
        with patch.object(cm, "save_state", return_value=False):
            with self.assertRaises(cm.ContextPersistenceError) as caught:
                cm.record_turn("user", "continue the project", session_id="s1")

        self.assertEqual(caught.exception.operation, "record_turn")

    def test_working_memory_and_completed_step_propagate_persistence_failure(self):
        with patch.object(cm, "save_state", return_value=False):
            with self.assertRaises(cm.ContextPersistenceError) as caught:
                cm.refresh_working_memory(
                    session_id="s1",
                    project="demo",
                    patch={"current_goal": "render a video"},
                )
        self.assertEqual(caught.exception.operation, "refresh_working_memory")

        with patch.object(cm, "save_state", return_value=False):
            with self.assertRaises(cm.ContextPersistenceError):
                cm.add_completed_step("scene assets resolved", "s1", "demo")

    def test_visual_memory_and_analysis_propagate_persistence_failure(self):
        with patch.object(cm, "save_state", return_value=False):
            with self.assertRaises(cm.ContextPersistenceError) as caught:
                cm.record_visual_memory(
                    str(self.attachment),
                    "A person standing in a studio",
                    session_id="s1",
                )
        self.assertEqual(caught.exception.operation, "record_visual_memory")

        with patch.object(cm, "save_state", return_value=False):
            with self.assertRaises(cm.ContextPersistenceError):
                cm.record_visual_analysis(
                    [str(self.attachment)],
                    "A person standing in a studio",
                    session_id="s1",
                )

    def test_save_state_keeps_boolean_failure_contract_for_legacy_callers(self):
        state = cm.default_state("s1", "demo")
        with patch.object(cm.os, "replace", side_effect=PermissionError("replace denied")):
            self.assertFalse(cm.save_state(state, "s1", "demo"))
        self.assertFalse(self.state_path.exists())
        self.assertFalse(list(self.root.glob("*.tmp")))

    def test_malformed_json_is_preserved_and_never_normalized_to_empty_state(self):
        original = b'{"recent_turns": ['
        self.state_path.write_bytes(original)

        with self.assertRaises(cm.ContextStateCorruptionError) as caught:
            cm.load_state("s1")

        self.assertEqual(caught.exception.reason, "invalid_json")
        self.assertEqual(self.state_path.read_bytes(), original)
        self.assertFalse(list(self.root.glob("*.tmp")))

    def test_non_object_json_root_is_rejected_without_overwriting_original(self):
        original = b'[{"role":"user","content":"keep this"}]'
        self.state_path.write_bytes(original)

        with self.assertRaises(cm.ContextStateCorruptionError) as caught:
            cm.load_state("s1")

        self.assertEqual(caught.exception.reason, "root_not_object")
        self.assertEqual(self.state_path.read_bytes(), original)

    def test_malformed_nested_memory_schema_is_rejected_without_data_loss(self):
        original = b'{"working_memory":{"completed_steps":"not-a-list"},"recent_turns":[]}'
        self.state_path.write_bytes(original)

        with self.assertRaises(cm.ContextStateCorruptionError) as caught:
            cm.load_state("s1")

        self.assertEqual(caught.exception.reason, "completed_steps_not_list")
        self.assertEqual(self.state_path.read_bytes(), original)

    def test_low_level_save_state_cannot_replace_corrupt_existing_file(self):
        original = b'{"recent_turns":truncated}'
        self.state_path.write_bytes(original)

        self.assertFalse(cm.save_state(cm.default_state("s1"), "s1"))
        self.assertEqual(self.state_path.read_bytes(), original)
        self.assertFalse(list(self.root.glob("*.tmp")))

    def test_record_turn_cannot_overwrite_corrupt_session_state(self):
        original = b'{"recent_turns":broken}'
        self.state_path.write_bytes(original)

        with self.assertRaises(cm.ContextStateCorruptionError):
            cm.record_turn("user", "new prompt", session_id="s1")

        self.assertEqual(self.state_path.read_bytes(), original)

    def test_handoff_uses_empty_untrusted_context_but_preserves_corrupt_file(self):
        original = b'{"working_memory":false}'
        self.state_path.write_bytes(original)

        payload = cm.build_handoff_payload("s1", "openai", "test-model")

        self.assertEqual(payload["state"]["recent_turns"], [])
        self.assertTrue(all(
            message.get("role") == "system" for message in payload["messages"]
        ))
        self.assertEqual(self.state_path.read_bytes(), original)

    def test_context_sync_surfaces_corrupt_state_to_chat_warning_path(self):
        original = b'{"visual_memory":null}'
        self.state_path.write_bytes(original)

        self.assertFalse(llm_hub._sync_working_memory("", "s1"))
        self.assertEqual(self.state_path.read_bytes(), original)

    def test_read_permission_failure_is_not_replaced_with_default_state(self):
        original = b'{"recent_turns":[]}'
        self.state_path.write_bytes(original)
        with patch("builtins.open", side_effect=PermissionError("read denied")):
            with self.assertRaises(cm.ContextPersistenceError) as caught:
                cm.load_state("s1")

        self.assertEqual(caught.exception.operation, "load_state")
        self.assertEqual(self.state_path.read_bytes(), original)

    def test_successful_context_updates_are_still_readable_after_restart(self):
        cm.record_turn("user", "make a 16:9 explainer", session_id="s1", project="demo")
        cm.refresh_working_memory(
            "s1",
            "demo",
            {"aspect_ratio": "16:9", "completed_steps": ["script approved"]},
        )
        restored = cm.load_state("s1", "demo")

        self.assertEqual(restored["recent_turns"][-1]["content"], "make a 16:9 explainer")
        self.assertEqual(restored["working_memory"]["aspect_ratio"], "16:9")
        self.assertIn("script approved", restored["working_memory"]["completed_steps"])


class AgentHubContextPersistenceTests(unittest.TestCase):
    def test_working_memory_sync_converts_typed_save_failure_to_false(self):
        with patch.object(
            llm_hub.cm,
            "refresh_working_memory",
            side_effect=cm.ContextPersistenceError("refresh_working_memory"),
        ):
            self.assertFalse(llm_hub._sync_working_memory("", "s1"))

    def run_turn(self, sync_ok=True, record_turn_error=False):
        route = {
            "provider": "groq",
            "model": "llama-test",
            "kind": "direct",
            "configured": True,
            "profile": {"task_type": "fast_chat", "label": "Chat"},
            "fallback_chain": [],
        }
        record_side_effect = (
            cm.ContextPersistenceError("record_turn") if record_turn_error else None
        )
        event_payloads = []

        with patch.object(llm_hub.pc, "load_config", return_value={}), \
             patch.object(llm_hub, "_sync_working_memory", return_value=sync_ok), \
             patch.object(llm_hub, "_prefetch_url_context", return_value=("", [])), \
             patch.object(llm_hub, "_resolve_route", return_value=route), \
             patch.object(llm_hub, "_fallback_chain_for", return_value=[]), \
             patch.object(llm_hub, "_probe_candidate", return_value=(True, "")), \
             patch.object(llm_hub, "_base_system_prompt", return_value="system"), \
             patch.object(llm_hub.cm, "build_handoff_payload", return_value={"handoff_block": "context"}), \
             patch.object(llm_hub.ut, "reserve_request", return_value=(True, {"status": "reserved"})), \
             patch.object(llm_hub, "direct_chat", return_value={
                 "content": "The render plan is ready.",
                 "model": "llama-test",
                 "tokens": 12,
                 "tool_steps": [],
                 "multimodal": False,
             }), \
             patch.object(llm_hub.ut, "record_usage"), \
             patch.object(
                 llm_hub.cm,
                 "record_turn",
                 side_effect=record_side_effect,
                 return_value={"recent_turns": []},
             ), \
             patch.object(llm_hub, "_emit_meta"), \
             patch.object(llm_hub, "_emit_step"):
            return llm_hub.run_agent_turn(
                user_prompt="prepare the render plan",
                workspace="demo",
                session_id="s1",
                provider="groq",
                event_callback=event_payloads.append,
            ), event_payloads

    def test_memory_write_failure_does_not_discard_successful_ai_reply(self):
        result, events = self.run_turn(sync_ok=True, record_turn_error=True)

        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["reply"], "The render plan is ready.")
        self.assertFalse(result["meta"]["memory_persisted"])
        self.assertIn("Memori sesi gagal disimpan", result["meta"]["memory_warning"])
        self.assertTrue(any(
            event.get("type") == "meta" and event.get("memory_persisted") is False
            for event in events
        ))

    def test_working_memory_sync_failure_is_reported_even_when_turn_save_succeeds(self):
        result, _events = self.run_turn(sync_ok=False, record_turn_error=False)

        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["reply"], "The render plan is ready.")
        self.assertFalse(result["meta"]["memory_persisted"])
        self.assertIn("Memori sesi gagal disimpan", result["meta"]["memory_warning"])

    def test_successful_memory_persistence_has_no_warning(self):
        result, _events = self.run_turn(sync_ok=True, record_turn_error=False)

        self.assertEqual(result["status"], "ok")
        self.assertTrue(result["meta"]["memory_persisted"])
        self.assertEqual(result["meta"]["memory_warning"], "")


if __name__ == "__main__":
    unittest.main()
