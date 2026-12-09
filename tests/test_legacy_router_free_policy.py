import json
import multiprocessing
import os
import queue
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from unittest.mock import patch

from engine import router


class _FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload




def _acquire_router_state_lock_in_child(cache_dir, result_queue):
    with router._state_file_lock(cache_dir):
        result_queue.put("acquired")


class LegacyRouterFreePolicyTests(unittest.TestCase):
    def test_task_chains_do_not_auto_route_to_groq(self):
        for task, chain in router.TASK_CHAINS.items():
            self.assertNotIn("groq", chain, task)
            self.assertTrue(set(chain).issubset({"gemini", "openrouter"}))

    def test_route_call_reports_remaining_time_when_all_keys_are_already_cooling_down(self):
        fixed_now = 1_000.0
        keys = {"gemini": "gemini-secret", "openrouter": "openrouter-secret"}
        state = {"providers": {}}
        for provider, key in keys.items():
            state["providers"][provider] = {
                "keys": {
                    router.get_key_id(key, 0): {"cooldown_until": fixed_now + 45}
                }
            }

        with (
            patch("engine.router.load_env", return_value={}),
            patch("engine.router.load_state", return_value=state),
            patch(
                "engine.router.parse_keys_for_provider",
                side_effect=lambda provider, _env: [keys[provider]],
            ),
            patch("engine.router.time.time", return_value=fixed_now),
        ):
            with self.assertRaisesRegex(RuntimeError, "45 detik"):
                router.route_call("json", "prompt", raise_on_error=True)

    def test_route_call_reports_cooldown_created_by_failed_provider_attempts(self):
        fixed_now = 2_000.0
        keys = {"gemini": "gemini-secret", "openrouter": "openrouter-secret"}
        state = {"providers": {}}

        def mark_cooldown(provider, key, index, error_msg, retry_after=None, cache_dir=None):
            provider_state = state.setdefault("providers", {}).setdefault(provider, {"keys": {}})
            provider_state["keys"][router.get_key_id(key, index)] = {
                "cooldown_until": fixed_now + 65,
                "reason": error_msg,
            }

        with (
            patch("engine.router.load_env", return_value={}),
            patch("engine.router.load_state", side_effect=lambda _cache_dir=None: state),
            patch(
                "engine.router.parse_keys_for_provider",
                side_effect=lambda provider, _env: [keys[provider]],
            ),
            patch("engine.router.enforce_pacing"),
            patch("engine.router.mark_key_cooldown", side_effect=mark_cooldown),
            patch("engine.router.call_gemini_api", side_effect=RuntimeError("provider unavailable")),
            patch("engine.router.call_openrouter_api", side_effect=RuntimeError("provider unavailable")),
            patch("engine.router.time.time", return_value=fixed_now),
        ):
            with self.assertRaisesRegex(RuntimeError, "65 detik"):
                router.route_call("json", "prompt", raise_on_error=True)

    def test_retry_after_supports_delta_seconds_and_http_dates(self):
        now = datetime(2026, 12, 6, 12, 0, 0, tzinfo=timezone.utc)
        self.assertEqual(router.parse_retry_after_seconds("120", now), 120)
        future = format_datetime(now + timedelta(seconds=75), usegmt=True)
        past = format_datetime(now - timedelta(seconds=75), usegmt=True)
        self.assertEqual(router.parse_retry_after_seconds(future, now), 75)
        self.assertEqual(router.parse_retry_after_seconds(past, now), 0)
        self.assertIsNone(router.parse_retry_after_seconds("invalid", now))

    def test_router_key_identifiers_do_not_expose_key_suffixes(self):
        key = "secret-api-key-1234"
        key_id = router.get_key_id(key, 0)
        self.assertNotIn("1234", key_id)
        self.assertNotIn(key, key_id)
        self.assertTrue(key_id.startswith("key_1_"))

    def test_production_router_reads_keys_saved_by_settings_ui(self):
        cfg = {"keys": {"gemini": "settings-key"}, "custom": {}}
        with patch("engine.provider_config.load_config", return_value=cfg):
            keys = router.parse_keys_for_provider(
                "gemini", {"GEMINI_API_KEY": "legacy-key,second-env-key"}
            )
        self.assertEqual(keys, ["settings-key", "legacy-key", "second-env-key"])

    def test_default_openrouter_models_are_free_variants(self):
        self.assertTrue(router.DEFAULT_MODELS["openrouter_text"].endswith(":free"))
        self.assertTrue(router.DEFAULT_MODELS["openrouter_vision"].endswith(":free"))

    def test_gemini_generation_uses_header_not_url_key(self):
        captured = []
        response = _FakeResponse({
            "candidates": [{"content": {"parts": [{"text": "ok"}]}}]
        })

        def fake_open_request(request, **_kwargs):
            captured.append(request)
            return response

        with patch("engine.router.open_request", side_effect=fake_open_request):
            result = router.call_gemini_api("secret-gemini", "prompt")

        self.assertEqual(result, "ok")
        request = captured[0]
        self.assertNotIn("secret-gemini", request.full_url)
        headers = {key.lower(): value for key, value in request.header_items()}
        self.assertEqual(headers.get("x-goog-api-key"), "secret-gemini")

    def test_gemini_tool_calling_uses_header_not_url_key(self):
        captured = []
        response = _FakeResponse({
            "candidates": [{"content": {"parts": [{"text": "tool result"}]}}]
        })

        def fake_open_request(request, **_kwargs):
            captured.append(request)
            return response

        with patch("engine.router.open_request", side_effect=fake_open_request):
            result = router.call_gemini_tools(
                "secret-gemini", [{"role": "user", "content": "hello"}], []
            )

        self.assertEqual(result["content"], "tool result")
        request = captured[0]
        self.assertNotIn("secret-gemini", request.full_url)
        headers = {key.lower(): value for key, value in request.header_items()}
        self.assertEqual(headers.get("x-goog-api-key"), "secret-gemini")

    def test_auto_tool_calling_never_tries_groq(self):
        env = {
            "GEMINI_API_KEY": "gemini-key",
            "GROQ_API_KEY": "groq-key",
            "OPENROUTER_API_KEY": "openrouter-key",
        }
        with patch("engine.router.load_env", return_value=env), \
             patch("engine.router.enforce_pacing"), \
             patch("engine.router.mark_key_cooldown"), \
             patch("engine.router.call_gemini_tools", side_effect=RuntimeError("temporary")), \
             patch("engine.router.call_openrouter_tools", return_value={"provider": "openrouter"}) as openrouter, \
             patch("engine.router.call_groq_tools") as groq:
            result = router.chat_with_tools([], [], provider=None)

        self.assertEqual(result["provider"], "openrouter")
        openrouter.assert_called_once()
        groq.assert_not_called()


class LegacyRouterStatePersistenceTests(unittest.TestCase):
    def test_missing_state_uses_empty_default(self):
        with tempfile.TemporaryDirectory() as cache_dir:
            self.assertEqual(router.load_state(cache_dir), {"providers": {}})

    def test_corrupt_existing_state_fails_closed_and_preserves_original_bytes(self):
        with tempfile.TemporaryDirectory() as cache_dir:
            path = router.get_state_file_path(cache_dir)
            original = b'{"providers": '
            with open(path, "wb") as f:
                f.write(original)

            with self.assertRaisesRegex(RuntimeError, "request dihentikan"):
                router.load_state(cache_dir)

            with open(path, "rb") as f:
                self.assertEqual(f.read(), original)

    def test_invalid_nested_provider_state_is_rejected(self):
        with tempfile.TemporaryDirectory() as cache_dir:
            path = router.get_state_file_path(cache_dir)
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"providers": {"gemini": {"keys": []}}}, f)

            with self.assertRaisesRegex(RuntimeError, "tidak dapat dibaca"):
                router.load_state(cache_dir)

    def test_save_state_publishes_valid_json_without_temporary_files(self):
        state = {
            "providers": {
                "gemini": {
                    "last_call_ts": 123.0,
                    "keys": {
                        "key_1_test": {
                            "cooldown_until": 456.0,
                            "cooldown_duration": 65,
                        }
                    },
                }
            }
        }
        with tempfile.TemporaryDirectory() as cache_dir:
            router.save_state(state, cache_dir)
            path = router.get_state_file_path(cache_dir)
            with open(path, "r", encoding="utf-8") as f:
                self.assertEqual(json.load(f), state)
            self.assertFalse(any(name.startswith(".quota_state-") for name in os.listdir(cache_dir)))

    def test_failed_atomic_replace_raises_and_preserves_previous_state(self):
        with tempfile.TemporaryDirectory() as cache_dir:
            path = router.get_state_file_path(cache_dir)
            original = b'{"providers":{"gemini":{"last_call_ts":10,"keys":{}}}}'
            with open(path, "wb") as f:
                f.write(original)

            with patch("engine.router.os.replace", side_effect=OSError("disk unavailable")):
                with self.assertRaisesRegex(RuntimeError, "gagal disimpan"):
                    router.save_state({"providers": {"gemini": {"last_call_ts": 20, "keys": {}}}}, cache_dir)

            with open(path, "rb") as f:
                self.assertEqual(f.read(), original)
            self.assertFalse(any(name.startswith(".quota_state-") for name in os.listdir(cache_dir)))

    def test_pacing_persistence_failure_aborts_before_provider_request(self):
        keys = {"gemini": "gemini-secret", "openrouter": "openrouter-secret"}
        with tempfile.TemporaryDirectory() as cache_dir:
            with (
                patch("engine.router.load_env", return_value={}),
                patch(
                    "engine.router.parse_keys_for_provider",
                    side_effect=lambda provider, _env: [keys[provider]],
                ),
                patch("engine.router.os.replace", side_effect=OSError("disk unavailable")),
                patch("engine.router.call_gemini_api") as gemini_call,
            ):
                with self.assertRaisesRegex(RuntimeError, "gagal disimpan"):
                    router.route_call("json", "prompt", raise_on_error=True, cache_dir=cache_dir)

            gemini_call.assert_not_called()


class LegacyRouterPacingSerializationTests(unittest.TestCase):
    def test_concurrent_pacing_calls_reserve_distinct_provider_slots(self):
        with tempfile.TemporaryDirectory() as cache_dir:
            barrier = threading.Barrier(2)
            errors = []
            sleep_calls = []
            sleep_guard = threading.Lock()

            def worker():
                try:
                    barrier.wait(timeout=5)
                    router.enforce_pacing("gemini", 5.0, cache_dir)
                except Exception as exc:
                    errors.append(exc)

            def fake_sleep(seconds):
                with sleep_guard:
                    sleep_calls.append(seconds)

            with (
                patch("engine.router.time.time", return_value=100.0),
                patch("engine.router.time.sleep", side_effect=fake_sleep),
            ):
                workers = [threading.Thread(target=worker) for _ in range(2)]
                for worker_thread in workers:
                    worker_thread.start()
                for worker_thread in workers:
                    worker_thread.join(timeout=5)

            self.assertFalse(any(worker_thread.is_alive() for worker_thread in workers))
            self.assertEqual(errors, [])
            self.assertEqual(sleep_calls, [5.0])
            state = router.load_state(cache_dir)
            self.assertEqual(state["providers"]["gemini"]["last_call_ts"], 105.0)

    def test_state_lock_serializes_across_processes(self):
        if "fork" not in multiprocessing.get_all_start_methods():
            self.skipTest("POSIX fork is required for this process-lock regression")
        with tempfile.TemporaryDirectory() as cache_dir:
            context = multiprocessing.get_context("fork")
            result_queue = context.Queue()
            child = context.Process(
                target=_acquire_router_state_lock_in_child,
                args=(cache_dir, result_queue),
            )
            with router._state_file_lock(cache_dir):
                child.start()
                with self.assertRaises(queue.Empty):
                    result_queue.get(timeout=0.25)
            child.join(timeout=5)
            self.assertFalse(child.is_alive())
            self.assertEqual(child.exitcode, 0)
            self.assertEqual(result_queue.get(timeout=1), "acquired")


if __name__ == "__main__":
    unittest.main()
