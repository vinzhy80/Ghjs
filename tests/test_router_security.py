import unittest
from unittest.mock import patch

from engine import router
from engine import llm_hub


class DummyResponse:
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return b'{"candidates":[{"content":{"parts":[{"text":"ok"}]}}]}'


class RouterSecretHandlingTests(unittest.TestCase):
    def test_explicit_empty_environment_is_respected(self):
        self.assertEqual(router.parse_keys_for_provider("gemini", env_vars={}), [])

    def test_key_identifier_does_not_expose_key_suffix(self):
        secret = "AIzaSyExampleSecretValue1234"
        key_id = router.get_key_id(secret, 0)
        self.assertNotIn(secret[-4:], key_id)
        self.assertTrue(key_id.startswith("key_1_"))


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
