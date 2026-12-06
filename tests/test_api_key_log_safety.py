import unittest

from engine.router import get_key_id


class ApiKeyLogSafetyTests(unittest.TestCase):
    def test_key_identifier_does_not_expose_key_suffix(self):
        secret = "AIzaSyDUMMYSECRET1234"
        identifier = get_key_id(secret, 0)
        self.assertNotIn(secret[-4:], identifier)
        self.assertTrue(identifier.startswith("key_1_"))


if __name__ == "__main__":
    unittest.main()
