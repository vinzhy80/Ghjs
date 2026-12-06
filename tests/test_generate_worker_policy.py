import base64
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from engine.assets import generate_worker as worker


class _FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


class GenerateWorkerPolicyTests(unittest.TestCase):
    def test_saved_paid_keys_do_not_change_default_provider(self):
        with tempfile.TemporaryDirectory() as temp:
            output = os.path.join(temp, "image.png")

            def fake_pollinations(_prompt, path, _width, _height, _seed):
                with open(path, "wb") as handle:
                    handle.write(b"image-data")

            with patch.dict(os.environ, {
                "GEMINI_API_KEY": "gemini-key",
                "OPENAI_API_KEY": "openai-key",
            }, clear=False), \
                 patch.object(worker, "_pollinations", side_effect=fake_pollinations), \
                 patch.object(worker, "_gemini") as gemini, \
                 patch.object(worker, "_openai") as openai:
                result = worker.generate_image(output, "a wildlife scene")

            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["provider"], "pollinations")
            gemini.assert_not_called()
            openai.assert_not_called()

    def test_pollinations_failure_does_not_trigger_paid_provider_fallback(self):
        with tempfile.TemporaryDirectory() as temp:
            output = os.path.join(temp, "image.png")
            with patch.dict(os.environ, {
                "GEMINI_API_KEY": "gemini-key",
                "OPENAI_API_KEY": "openai-key",
            }, clear=False), \
                 patch.object(worker, "_pollinations", side_effect=RuntimeError("legacy endpoint unavailable")), \
                 patch.object(worker, "_gemini") as gemini, \
                 patch.object(worker, "_openai") as openai:
                result = worker.generate_image(output, "a wildlife scene")
            self.assertEqual(result["status"], "error")
            self.assertIn("pollinations", result["message"].lower())
            gemini.assert_not_called()
            openai.assert_not_called()

    def test_paid_image_provider_requires_explicit_opt_in(self):
        with tempfile.TemporaryDirectory() as temp:
            output = os.path.join(temp, "image.png")
            with patch.dict(os.environ, {
                "GEMINI_API_KEY": "gemini-key",
                "ALLOW_PAID_IMAGE_PROVIDERS": "0",
            }, clear=False), patch.object(worker, "_gemini") as gemini:
                result = worker.generate_image(
                    output, "a wildlife scene", force_provider="gemini"
                )
            self.assertEqual(result["status"], "error")
            self.assertIn("opt-in eksplisit", result["message"])
            gemini.assert_not_called()

    def test_explicit_paid_provider_runs_only_after_opt_in(self):
        with tempfile.TemporaryDirectory() as temp:
            output = os.path.join(temp, "image.png")

            def fake_gemini(_prompt, path, _seed):
                with open(path, "wb") as handle:
                    handle.write(b"image-data")

            with patch.dict(os.environ, {
                "GEMINI_API_KEY": "gemini-key",
                "ALLOW_PAID_IMAGE_PROVIDERS": "1",
            }, clear=False), patch.object(worker, "_gemini", side_effect=fake_gemini):
                result = worker.generate_image(
                    output, "a wildlife scene", force_provider="gemini"
                )
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["provider"], "gemini")

    def test_gemini_image_key_is_sent_in_header_not_url(self):
        with tempfile.TemporaryDirectory() as temp:
            output = os.path.join(temp, "image.png")
            image_bytes = b"test-image-bytes"
            payload = {
                "candidates": [{
                    "content": {
                        "parts": [{
                            "inlineData": {
                                "data": base64.b64encode(image_bytes).decode("ascii")
                            }
                        }]
                    }
                }]
            }
            captured = []

            def fake_urlopen(request, timeout=90):
                captured.append(request)
                return _FakeResponse(payload)

            with patch.dict(os.environ, {"GEMINI_API_KEY": "secret-image-key"}, clear=False), \
                 patch("engine.assets.generate_worker.urllib.request.urlopen", side_effect=fake_urlopen):
                worker._gemini("a prompt", output, 123)

            request = captured[0]
            self.assertNotIn("secret-image-key", request.full_url)
            headers = {key.lower(): value for key, value in request.header_items()}
            self.assertEqual(headers.get("x-goog-api-key"), "secret-image-key")
            with open(output, "rb") as handle:
                self.assertEqual(handle.read(), image_bytes)

    def test_worker_contract_does_not_claim_paid_providers_as_default(self):
        contract = worker.worker_contract()
        self.assertEqual(contract["providers"], ["pollinations"])
        self.assertTrue(contract["requires_paid_opt_in"])
        self.assertEqual(contract["provider_status"], "legacy_best_effort")


if __name__ == "__main__":
    unittest.main()
