import unittest
from unittest.mock import patch

from engine import llm_hub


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

    def test_non_gemini_provider_keeps_bearer_auth(self):
        secret = "test-provider-secret"
        headers = llm_hub._headers_for("groq", secret, "openai/gpt-oss-120b")
        self.assertEqual(headers["Authorization"], f"Bearer {secret}")
        self.assertNotIn("x-goog-api-key", headers)


if __name__ == "__main__":
    unittest.main()
