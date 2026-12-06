import os
import unittest
from unittest.mock import patch

from engine.egress import get_ytdlp_proxy_url, redact_egress_secret


class AuthenticatedEgressTests(unittest.TestCase):
    def test_requires_a_valid_bridge_token(self):
        with patch.dict(os.environ, {"BRIDGE_AUTH_TOKEN": ""}):
            with self.assertRaises(RuntimeError):
                get_ytdlp_proxy_url()

    def test_builds_loopback_proxy_url_without_external_host(self):
        token = "a" * 64
        self.assertEqual(
            get_ytdlp_proxy_url(token),
            f"http://contentstudio:{token}@127.0.0.1:18924",
        )

    def test_rejects_short_or_malformed_tokens(self):
        for token in ("short", "g" * 64, "a" * 63, "a" * 65):
            with self.subTest(token=token[:8]):
                with self.assertRaises(RuntimeError):
                    get_ytdlp_proxy_url(token)

    def test_redacts_proxy_secret_from_diagnostics(self):
        token = "b" * 64
        proxy_url = get_ytdlp_proxy_url(token)
        message = redact_egress_secret("Connection failed via " + proxy_url, token)
        self.assertNotIn(token, message)
        self.assertNotIn("contentstudio:[REDACTED]@", message)
        self.assertIn("127.0.0.1:18924", message)


if __name__ == "__main__":
    unittest.main()
