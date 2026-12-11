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

        captured = {}

        def fake_request(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            return json.dumps(payload).encode("utf-8")

        with patch.object(media_fetcher, "_curl_request", side_effect=fake_request):
            results = media_fetcher._search_wikimedia("nature landscape", 4)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["provider"], "wikimedia")
        self.assertEqual(results[0]["downloadUrl"], "https://upload.wikimedia.org/landscape.jpg")
        self.assertEqual(captured["timeout"], 15)
        self.assertEqual(captured["headers"]["User-Agent"], "ContentStudio/3.6 (Wikimedia Commons media search)")
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(captured["url"]).query)
        self.assertEqual(query["gsrnamespace"], ["6"])
        self.assertEqual(query["gsrsearch"], ["nature landscape"])


if __name__ == "__main__":
    unittest.main()
