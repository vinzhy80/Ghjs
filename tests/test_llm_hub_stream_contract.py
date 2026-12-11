import json
import unittest
from unittest.mock import patch

from engine import llm_hub


class _FakeSseResponse:
    def __init__(self, lines, content_type="text/event-stream", body=b""):
        self.lines = lines
        self.headers = {"content-type": content_type}
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def __iter__(self):
        return iter(self.lines)

    def read(self):
        return self.body


def _data_event(payload):
    return b"data: " + json.dumps(payload).encode("utf-8") + b"\n\n"


class ProviderStreamTerminalContractTests(unittest.TestCase):
    def _urlopen(self, response):
        return patch("engine.llm_hub.urllib.request.urlopen", return_value=response)

    def _headers_tracker(self):
        return patch.object(llm_hub.ut, "update_from_headers")

    def test_openai_compatible_stream_requires_done_sentinel(self):
        response = _FakeSseResponse([
            _data_event({"choices": [{"delta": {"content": "partial"}}]}),
        ])
        with self._headers_tracker(), self._urlopen(response):
            with self.assertRaisesRegex(llm_hub.HubError, "sebelum penanda selesai"):
                llm_hub._stream_openai(
                    "https://provider.invalid/chat/completions", {}, {}, "groq"
                )

    def test_openai_compatible_stream_accepts_done_sentinel(self):
        response = _FakeSseResponse([
            _data_event({"choices": [{"delta": {"content": "complete"}}]}),
            b"data: [DONE]\n\n",
        ])
        with self._headers_tracker(), self._urlopen(response):
            result = llm_hub._stream_openai(
                "https://provider.invalid/chat/completions", {}, {}, "groq"
            )
        self.assertEqual(result["content"], "complete")

    def test_gemini_stream_requires_finish_reason(self):
        response = _FakeSseResponse([
            _data_event({"candidates": [{
                "content": {"parts": [{"text": "partial"}]},
                "modelVersion": "gemini-test",
            }]}),
        ])
        with self._headers_tracker(), self._urlopen(response):
            with self.assertRaisesRegex(llm_hub.HubError, "sebelum penanda selesai"):
                llm_hub._stream_gemini(
                    "https://provider.invalid/generateContent", {}, {}
                )

    def test_gemini_stream_accepts_terminal_finish_reason(self):
        response = _FakeSseResponse([
            _data_event({"candidates": [{
                "content": {"parts": [{"text": "complete"}]},
                "finishReason": "STOP",
                "modelVersion": "gemini-test",
            }]}),
        ])
        with self._headers_tracker(), self._urlopen(response):
            result = llm_hub._stream_gemini(
                "https://provider.invalid/streamGenerateContent", {}, {}
            )
        self.assertEqual(result["content"], "complete")

    def test_gemini_continuation_is_not_a_terminal_reason(self):
        response = _FakeSseResponse([
            _data_event({"candidates": [{
                "content": {"parts": [{"text": "partial"}]},
                "finishReason": "CONTINUATION",
            }]}),
        ])
        with self._headers_tracker(), self._urlopen(response):
            with self.assertRaisesRegex(llm_hub.HubError, "sebelum penanda selesai"):
                llm_hub._stream_gemini(
                    "https://provider.invalid/streamGenerateContent", {}, {}
                )

    def test_openrouter_processing_comment_relays_bridge_progress(self):
        response = _FakeSseResponse([
            b": OPENROUTER PROCESSING\\n",
            b"\\n",
            _data_event({"choices": [{"delta": {"content": "still working"}}]}),
            b"data: [DONE]\\n",
        ])
        with self._headers_tracker(), self._urlopen(response), \
             patch.object(llm_hub, "_emit_step") as emit_step:
            result = llm_hub._stream_openai(
                "https://openrouter.ai/api/v1/chat/completions", {}, {}, "custom"
            )
        self.assertEqual(result["content"], "still working")
        emit_step.assert_called_once_with("custom masih memproses respons dari server.")

    def test_openrouter_mid_stream_error_is_raised_instead_of_empty_success(self):
        response = _FakeSseResponse([
            _data_event({
                "id": "cmpl-test",
                "error": {
                    "code": "server_error",
                    "message": "Provider disconnected unexpectedly",
                },
                "choices": [{"delta": {"content": ""}, "finish_reason": "error"}],
            }),
            b"data: [DONE]\\n",
        ])
        with self._headers_tracker(), self._urlopen(response):
            with self.assertRaises(llm_hub.HubError) as raised:
                llm_hub._stream_openai(
                    "https://openrouter.ai/api/v1/chat/completions", {}, {}, "custom"
                )
        self.assertEqual(raised.exception.status, 502)
        self.assertIn("Provider disconnected unexpectedly", str(raised.exception))

    def test_stream_error_http_status_is_preserved_for_rate_limit_fallback(self):
        response = _FakeSseResponse([
            _data_event({
                "error": {"code": 429, "message": "Rate limit exceeded"},
                "choices": [{"delta": {}, "finish_reason": "error"}],
            }),
        ])
        with self._headers_tracker(), self._urlopen(response):
            with self.assertRaises(llm_hub.HubError) as raised:
                llm_hub._stream_openai(
                    "https://openrouter.ai/api/v1/chat/completions", {}, {}, "custom"
                )
        self.assertEqual(raised.exception.status, 429)

    def test_stream_error_json_fallback_is_not_treated_as_success(self):
        body = json.dumps({
            "error": {"code": 503, "message": "No available providers"},
        }).encode("utf-8")
        response = _FakeSseResponse([], content_type="application/json", body=body)
        with self._headers_tracker(), self._urlopen(response):
            with self.assertRaisesRegex(llm_hub.HubError, "No available providers"):
                list(llm_hub._post_sse("custom", "https://provider.invalid/chat", {}, {}))

    def test_non_sse_json_fallback_remains_supported(self):
        body = json.dumps({
            "candidates": [{
                "content": {"parts": [{"text": "json response"}]},
                "finishReason": "STOP",
            }]
        }).encode("utf-8")
        response = _FakeSseResponse([], content_type="application/json", body=body)
        with self._headers_tracker(), self._urlopen(response):
            result = llm_hub._stream_gemini(
                "https://provider.invalid/generateContent", {}, {}
            )
        self.assertEqual(result["content"], "json response")


if __name__ == "__main__":
    unittest.main()
