import unittest
import os
import stat
import tempfile
from unittest.mock import patch

from engine import router
from engine import llm_hub
from engine import provider_config


class DummyResponse:
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return b'{"candidates":[{"content":{"parts":[{"text":"ok"}]}}]}'


class RouterSecretHandlingTests(unittest.TestCase):
    def test_only_verified_zero_cost_models_are_auto_free(self):
        self.assertTrue(provider_config.is_free_model_for_auto("gemini", "gemini-3.8-flash"))
        self.assertTrue(provider_config.is_free_model_for_auto("gemini", "gemini-4-hydrogen"))
        self.assertFalse(provider_config.is_free_model_for_auto("gemini", "gemini-4-carbon"))
        self.assertTrue(provider_config.is_free_model_for_auto("openrouter", "openrouter/free"))
        self.assertTrue(provider_config.is_free_model_for_auto("openrouter", "nvidia/nemotron:free"))
        self.assertFalse(provider_config.is_free_model_for_auto("openrouter", "nvidia/nemotron"))
        self.assertFalse(provider_config.is_free_model_for_auto("cerebras", "gpt-oss-120b"))
        self.assertFalse(provider_config.is_free_model_for_auto("custom", "my-model"))

    def test_unsandboxed_cli_agents_are_disabled_by_default(self):
        with patch.dict(os.environ, {"CONTENTSTUDIO_ENABLE_UNSANDBOXED_CLI": "0"}):
            with self.assertRaises(router.HubError if hasattr(router, "HubError") else llm_hub.HubError):
                llm_hub.run_cli_agent("antigravity", "default", "", "test", workspace="test-workspace")

    def test_explicit_empty_environment_is_respected(self):
        self.assertEqual(router.parse_keys_for_provider("gemini", env_vars={}), [])

    def test_key_identifier_does_not_expose_key_suffix(self):
        secret = "AIzaSyExampleSecretValue1234"
        key_id = router.get_key_id(secret, 0)
        self.assertNotIn(secret[-4:], key_id)
        self.assertTrue(key_id.startswith("key_1_"))

    def test_provider_config_is_private_and_round_trips(self):
        with tempfile.TemporaryDirectory() as root, patch.object(provider_config, "get_root_dir", return_value=root):
            config = provider_config.default_config()
            config["keys"]["gemini"] = "test-secret-value"
            self.assertTrue(provider_config.save_config(config))
            config_path = provider_config.get_config_path()
            self.assertEqual(stat.S_IMODE(os.stat(config_path).st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(config_path)).st_mode), 0o700)
            loaded = provider_config.load_config()
            self.assertEqual(loaded["keys"]["gemini"], "test-secret-value")

    def test_corrupt_provider_config_fails_closed_instead_of_resetting(self):
        with tempfile.TemporaryDirectory() as root, patch.object(provider_config, "get_root_dir", return_value=root):
            config_path = provider_config.get_config_path()
            os.makedirs(os.path.dirname(config_path), exist_ok=True)
            with open(config_path, "w", encoding="utf-8") as handle:
                handle.write("{broken")
            with self.assertRaisesRegex(RuntimeError, "rusak"):
                provider_config.load_config()

    def test_provider_config_symlink_escape_is_rejected(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as outside, patch.object(provider_config, "get_root_dir", return_value=root):
            config_dir = os.path.join(root, os.path.dirname(provider_config.CONFIG_REL_PATH))
            os.makedirs(root, exist_ok=True)
            os.symlink(outside, config_dir)
            self.assertFalse(provider_config.save_config(provider_config.default_config()))
            self.assertEqual(os.listdir(outside), [])


    def test_llm_hub_gemini_endpoint_uses_header_authentication(self):
        with patch.object(llm_hub.pc, "resolve_key", return_value="hub-secret"), \
             patch.object(llm_hub.pc, "resolve_base_url", return_value="https://generativelanguage.googleapis.com/v1beta"):
            url, headers = llm_hub._endpoint("gemini", "test-model", {}, stream=True)
        self.assertNotIn("key=", url)
        self.assertEqual(headers.get("x-goog-api-key"), "hub-secret")
        self.assertIn("alt=sse", url)

    def test_gemini_key_is_sent_in_header_not_url(self):
        captured = {}

        def fake_open_request(request, **_kwargs):
            captured["request"] = request
            return DummyResponse()

        with patch.object(router, "open_request", side_effect=fake_open_request):
            result = router.call_gemini_api("test-secret-key", "hello")

        request = captured["request"]
        self.assertEqual(request.headers.get("X-goog-api-key"), "test-secret-key")
        self.assertNotIn("key=", request.full_url)
        self.assertEqual(result, "ok")


if __name__ == "__main__":
    unittest.main()
