import unittest
from unittest.mock import patch

from engine import router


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

    def test_gemini_key_is_sent_in_header_not_url(self):
        captured = {}

        def fake_open_request(request, **_kwargs):
            captured["request"] = request
            return DummyResponse()

        with patch.object(router, "open_request", side_effect=fake_open_request):
            result = router.call_gemini_api("test-secret-key", "hello")

        request = captured["request"]
        self.assertEqual(request.headers.get("x-goog-api-key"), "test-secret-key")
        self.assertNotIn("key=", request.full_url)
        self.assertEqual(result, "ok")


if __name__ == "__main__":
    unittest.main()
