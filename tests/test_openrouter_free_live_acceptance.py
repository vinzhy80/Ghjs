import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from scripts.verify_openrouter_free_live import (
    extract_answer_text,
    extract_generation_id,
    is_zero_cost_tool_model,
    main,
    zero_price,
)


class OpenRouterLiveAcceptanceHelpersTests(unittest.TestCase):
    def test_zero_price_requires_an_explicit_numeric_zero(self):
        for value in ("0", "0.0", "0.000000", 0, 0.0):
            with self.subTest(value=value):
                self.assertTrue(zero_price(value))

    def test_extract_answer_text_supports_text_blocks_and_rejects_non_text(self):
        self.assertEqual(
            "hello world",
            extract_answer_text([
                {"type": "text", "text": "hello"},
                {"type": "output_text", "text": "world"},
                {"type": "image", "url": "ignored"},
            ]),
        )
        self.assertEqual("", extract_answer_text(None))
        self.assertEqual("", extract_answer_text([{"type": "image", "url": "ignored"}]))

    def test_generation_header_takes_precedence_over_chat_completion_id(self):
        self.assertEqual(
            "gen-authoritative",
            extract_generation_id({"id": "chatcmpl-legacy"}, {"x-generation-id": "gen-authoritative"}),
        )

    def test_generation_body_id_is_used_only_when_it_is_a_generation_id(self):
        self.assertEqual("gen-body", extract_generation_id({"id": "gen-body"}, {}))
        self.assertEqual("", extract_generation_id({"id": "chatcmpl-legacy"}, {}))

    def test_nonzero_unknown_and_boolean_prices_are_rejected(self):
        for value in ("0.0001", "1", None, "", True, False, "free"):
            with self.subTest(value=value):
                self.assertFalse(zero_price(value))

    def test_free_model_must_explicitly_advertise_tool_support(self):
        pricing = {"prompt": "0", "completion": "0"}
        self.assertTrue(is_zero_cost_tool_model({
            "id": "vendor/tool-capable:free",
            "pricing": pricing,
            "supported_parameters": ["tools", "temperature"],
        }))
        self.assertFalse(is_zero_cost_tool_model({
            "id": "vendor/text-only:free",
            "pricing": pricing,
            "supported_parameters": ["temperature", "max_tokens"],
        }))
        self.assertFalse(is_zero_cost_tool_model({
            "id": "vendor/paid-tool-model",
            "pricing": pricing,
            "supported_parameters": ["tools"],
        }))
        self.assertFalse(is_zero_cost_tool_model({
            "id": "vendor/unknown-capability:free",
            "pricing": pricing,
        }))

    def test_zero_paid_spend_budget_still_attempts_zero_priced_free_model(self):
        key_data = {
            "data": {
                "usage": 0,
                "limit": 0,
                "limit_remaining": 0,
                "is_free_tier": True,
            }
        }
        models = {
            "data": [{
                "id": "vendor/acceptance-model:free",
                "name": "Acceptance Free Model",
                "pricing": {"prompt": "0", "completion": "0"},
                "supported_parameters": ["tools"],
            }]
        }
        completion = {
            "id": "chatcmpl-acceptance",
            "model": "vendor/acceptance-model:free",
            "choices": [{"message": {"content": "CONTENTSTUDIO_FREE_PROVIDER_OK"}}],
            "usage": {"prompt_tokens": 6, "completion_tokens": 1, "total_tokens": 7},
        }
        generation = {
            "data": {"total_cost": "0", "model": "vendor/acceptance-model:free"}
        }
        responses = [
            (key_data, {}),
            (models, {}),
            (completion, {"X-Generation-Id": "gen-acceptance"}),
            (generation, {}),
            (key_data, {}),
        ]

        output = io.StringIO()
        with patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-key"}):
            with patch("scripts.verify_openrouter_free_live.request_json", side_effect=responses) as request:
                with redirect_stdout(output):
                    result = main()

        report = json.loads(output.getvalue())
        self.assertEqual(result, 0)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["generation_cost_usd"], "0")
        self.assertIn("tools", report["catalog_candidates"][0]["supported_parameters"])
        self.assertEqual(request.call_args_list[2].args[:2], ("POST", "/chat/completions"))
        self.assertTrue(request.call_args_list[2].args[3]["model"].endswith(":free"))

    def test_completion_usage_cost_is_used_as_actual_billing_evidence(self):
        key_data = {"data": {"limit_remaining": 0, "is_free_tier": True}}
        models = {
            "data": [{
                "id": "vendor/acceptance-model:free",
                "pricing": {"prompt": "0", "completion": "0"},
                "supported_parameters": ["tools"],
            }]
        }
        completion = {
            "id": "gen-completion-usage",
            "model": "vendor/acceptance-model:free",
            "choices": [{"message": {"content": "CONTENTSTUDIO_FREE_PROVIDER_OK"}}],
            "usage": {
                "prompt_tokens": 6,
                "completion_tokens": 1,
                "total_tokens": 7,
                "cost": "0",
            },
        }
        output = io.StringIO()
        responses = [
            (key_data, {}),
            (models, {}),
            (completion, {}),
            (key_data, {}),
        ]
        with patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-key"}):
            with patch(
                "scripts.verify_openrouter_free_live.request_json",
                side_effect=responses,
            ) as request:
                with redirect_stdout(output):
                    result = main()

        report = json.loads(output.getvalue())
        self.assertEqual(result, 0)
        self.assertEqual(report["generation_cost_usd"], "0")
        self.assertEqual(report["cost_evidence_source"], "completion_usage")
        self.assertEqual(request.call_count, 4)
        self.assertEqual(report["selected_model"], "vendor/acceptance-model:free")

    def test_nonzero_completion_usage_cost_is_rejected(self):
        key_data = {"data": {"limit_remaining": 0, "is_free_tier": True}}
        models = {
            "data": [{
                "id": "vendor/acceptance-model:free",
                "pricing": {"prompt": "0", "completion": "0"},
                "supported_parameters": ["tools"],
            }]
        }
        completion = {
            "id": "gen-completion-usage",
            "model": "vendor/acceptance-model:free",
            "choices": [{"message": {"content": "CONTENTSTUDIO_FREE_PROVIDER_OK"}}],
            "usage": {
                "prompt_tokens": 6,
                "completion_tokens": 1,
                "total_tokens": 7,
                "cost": "0.0001",
            },
        }
        with patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-key"}):
            with patch(
                "scripts.verify_openrouter_free_live.request_json",
                side_effect=[
                    (key_data, {}),
                    (models, {}),
                    (completion, {}),
                ],
            ) as request:
                with self.assertRaisesRegex(RuntimeError, "Biaya aktual request bukan nol"):
                    main()

        self.assertEqual(request.call_count, 3)

    def test_paid_or_unlisted_response_model_is_rejected_even_if_reported_cost_is_zero(self):
        key_data = {"data": {"limit_remaining": 0, "is_free_tier": True}}
        models = {
            "data": [{
                "id": "vendor/acceptance-model:free",
                "pricing": {"prompt": "0", "completion": "0"},
                "supported_parameters": ["tools"],
            }]
        }
        completion = {
            "id": "gen-outside-free-chain",
            "model": "vendor/paid-model",
            "choices": [{"message": {"content": "CONTENTSTUDIO_FREE_PROVIDER_OK"}}],
            "usage": {
                "prompt_tokens": 6,
                "completion_tokens": 1,
                "total_tokens": 7,
                "cost": "0",
            },
        }
        with patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-key"}):
            with patch(
                "scripts.verify_openrouter_free_live.request_json",
                side_effect=[
                    (key_data, {}),
                    (models, {}),
                    (completion, {}),
                ],
            ) as request:
                with self.assertRaisesRegex(RuntimeError, "di luar rantai kandidat :free"):
                    main()

        self.assertEqual(request.call_count, 3)

    def test_actual_provider_402_remains_a_hard_failure(self):
        key_data = {"data": {"limit_remaining": 0, "is_free_tier": True}}
        models = {
            "data": [{
                "id": "vendor/acceptance-model:free",
                "pricing": {"prompt": "0", "completion": "0"},
                "supported_parameters": ["tools"],
            }]
        }
        with patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-key"}):
            with patch(
                "scripts.verify_openrouter_free_live.request_json",
                side_effect=[
                    (key_data, {}),
                    (models, {}),
                    RuntimeError("OpenRouter HTTP 402: account credit restriction"),
                ],
            ) as request:
                with self.assertRaisesRegex(RuntimeError, "OpenRouter HTTP 402"):
                    main()

        self.assertEqual(request.call_count, 3)
        self.assertEqual(request.call_args_list[2].args[:2], ("POST", "/chat/completions"))


if __name__ == "__main__":
    unittest.main()
