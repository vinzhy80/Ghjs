import unittest
from unittest.mock import patch

from engine import fetch


class PinnedTransportTests(unittest.TestCase):
    def test_https_handler_uses_context_without_private_check_hostname_attribute(self):
        handler = fetch._PinnedHTTPSHandler()
        self.assertFalse(hasattr(handler, "_check_hostname"))

        captured = {}

        class FakeResponse:
            pass

        def fake_do_open(connection_factory, request):
            captured["connection"] = connection_factory("example.com")
            captured["request"] = request
            return FakeResponse()

        request = __import__("urllib.request", fromlist=["Request"]).Request(
            "https://example.com/resource"
        )
        with patch.object(fetch, "_resolve_public_http_target", return_value=(None, "93.184.216.34")):
            with patch.object(handler, "do_open", side_effect=fake_do_open):
                result = handler.https_open(request)

        self.assertIsInstance(captured["connection"], fetch._PinnedHTTPSConnection)
        self.assertIs(captured["connection"]._context, handler._context)
        self.assertIsNotNone(result)


if __name__ == "__main__":
    unittest.main()
