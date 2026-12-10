import json
import urllib.parse
import unittest
from unittest.mock import patch

from engine import media_fetcher


class WikimediaSearchTests(unittest.TestCase):
    def test_search_uses_file_namespace_user_agent_and_pinned_public_transport(self):
        payload = {
            "query": {
                "pages": {
                    "123": {
                        "pageid": 123,
                        "title": "File:Landscape.jpg",
                        "imageinfo": [{
                            "url": "https://upload.wikimedia.org/landscape.jpg",
                            "thumburl": "https://upload.wikimedia.org/thumb/landscape.jpg",
                            "width": 1920,
                            "height": 1080,
                        }],
                    }
                }
            }
        }

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return json.dumps(payload).encode("utf-8")

        captured = {}

        def fake_open(request, timeout):
            captured["request"] = request
            captured["timeout"] = timeout
            return Response()

        with patch("engine.fetch._safe_urlopen", side_effect=fake_open):
            results = media_fetcher._search_wikimedia("nature landscape", 4)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["provider"], "wikimedia")
        self.assertEqual(results[0]["downloadUrl"], "https://upload.wikimedia.org/landscape.jpg")
        self.assertEqual(captured["timeout"], 15)
        self.assertIn("ContentStudio", captured["request"].get_header("User-agent"))
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(captured["request"].full_url).query)
        self.assertEqual(query["gsrnamespace"], ["6"])
        self.assertEqual(query["gsrsearch"], ["nature landscape"])


if __name__ == "__main__":
    unittest.main()
