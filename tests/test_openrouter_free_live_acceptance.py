import unittest

from scripts.verify_openrouter_free_live import extract_generation_id, zero_price


class OpenRouterLiveAcceptanceHelpersTests(unittest.TestCase):
    def test_zero_price_requires_an_explicit_numeric_zero(self):
        for value in ("0", "0.0", "0.000000", 0, 0.0):
            with self.subTest(value=value):
                self.assertTrue(zero_price(value))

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


if __name__ == "__main__":
    unittest.main()
