import io
import unittest
from unittest.mock import patch

from engine import llm_hub, router


class GeminiAuthenticationTests(unittest.TestCase):
    def test_native_gemini_key_is_header_only(self):
        secret = "test-secret-do-not-leak"
        with patch.object(llm_hub.pc, "resolve_key", return_value=secret), \
             patch.object(llm_hub.pc, "resolve_base_url", return_value="https://generativelanguage.googleapis.com/v1beta"):
            url, headers = llm_hub._endpoint("gemini", "gemini-3.8-flash", {})
        self.assertNotIn(secret, url)
        self.assertIn("x-goog-api-key", headers)
        self.assertEqual(headers["x-goog-api-key"], secret)
        self.assertNotIn("Authorization", headers)


    def test_legacy_router_uses_header_not_query_for_gemini_key(self):
        secret = "router-secret-do-not-leak"
        captured = {}

        def fake_open_request(request, **kwargs):
            captured["url"] = request.full_url
            captured["headers"] = dict(request.header_items())
            return io.BytesIO(b'{"candidates":[{"content":{"parts":[{"text":"ok"}]}}]}')

        with patch.object(router, "open_request", side_effect=fake_open_request):
            result = router.call_gemini_api(secret, "Say OK")
        self.assertEqual(result, "ok")
        self.assertNotIn(secret, captured["url"])
        self.assertEqual(captured["headers"].get("X-goog-api-key"), secret)

    def test_retry_policy_covers_transient_and_quota_failures_only(self):
        for status in (0, 402, 408, 409, 429, 500, 502, 503, 504):
            self.assertTrue(llm_hub._is_retryable(llm_hub.HubError(status, "temporary")))
        for status in (400, 401, 403, 404):
            self.assertFalse(llm_hub._is_retryable(llm_hub.HubError(status, "permanent")))

    def test_non_gemini_provider_keeps_bearer_auth(self):
        secret = "test-provider-secret"
        headers = llm_hub._headers_for("groq", secret, "openai/gpt-oss-120b")
        self.assertEqual(headers["Authorization"], f"Bearer {secret}")
        self.assertNotIn("x-goog-api-key", headers)


if __name__ == "__main__":
    unittest.main()
