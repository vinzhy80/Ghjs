import unittest

from scripts.verify_openrouter_free_live import zero_price


class OpenRouterLiveAcceptanceHelpersTests(unittest.TestCase):
    def test_zero_price_requires_an_explicit_numeric_zero(self):
        for value in ("0", "0.0", "0.000000", 0, 0.0):
            with self.subTest(value=value):
                self.assertTrue(zero_price(value))

    def test_nonzero_unknown_and_boolean_prices_are_rejected(self):
        for value in ("0.0001", "1", None, "", True, False, "free"):
            with self.subTest(value=value):
                self.assertFalse(zero_price(value))


if __name__ == "__main__":
    unittest.main()
