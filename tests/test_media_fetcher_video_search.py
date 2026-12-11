import json
import urllib.parse
import unittest
from unittest.mock import patch

from engine import media_fetcher


class VideoSearchProviderTests(unittest.TestCase):
    def test_wikimedia_video_search_uses_filetype_video_and_rejects_nonvideo_files(self):
        payload = {
            "query": {
                "pages": [
                    {
                        "pageid": 101,
                        "title": "File:Forest sample.webm",
                        "imageinfo": [{
                            "url": "https://upload.wikimedia.org/wikipedia/commons/1/1a/Forest_sample.webm",
                            "thumburl": "https://upload.wikimedia.org/wikipedia/commons/thumb/1/1a/Forest_sample.webm/400px-Forest_sample.webm.jpg",
                            "mime": "video/webm",
                            "mediatype": "VIDEO",
                            "width": 1920,
                            "height": 1080,
                            "user": "CommonsCreator",
                        }],
                    },
                    {
                        "pageid": 102,
                        "title": "File:Wrong host.mp4",
                        "imageinfo": [{
                            "url": "https://evil.example/wrong.mp4",
                            "mime": "video/mp4",
                            "mediatype": "VIDEO",
                        }],
                    },
                    {
                        "pageid": 103,
                        "title": "File:Not a video.jpg",
                        "imageinfo": [{
                            "url": "https://upload.wikimedia.org/wikipedia/commons/0/00/photo.jpg",
                            "mime": "image/jpeg",
                            "mediatype": "BITMAP",
                        }],
                    },
                ],
            },
        }
        captured = {}

        def fake_request(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            return json.dumps(payload).encode("utf-8")

        with patch.object(media_fetcher, "_curl_request", side_effect=fake_request):
            results = media_fetcher._search_wikimedia_videos("nature footage", 5)

        self.assertEqual(len(results), 1)
        item = results[0]
        self.assertEqual(item["provider"], "wikimedia")
        self.assertEqual(item["type"], "video")
        self.assertEqual(item["author"], "CommonsCreator")
        self.assertEqual(item["downloadUrl"], payload["query"]["pages"][0]["imageinfo"][0]["url"])
        params = urllib.parse.parse_qs(urllib.parse.urlsplit(captured["url"]).query)
        self.assertEqual(params["gsrnamespace"], ["6"])
        self.assertEqual(params["gsrsearch"], ["filetype:video nature footage"])
        self.assertIn("mediatype", params["iiprop"][0])
        self.assertEqual(captured["timeout"], 20)

    def test_pexels_video_search_prefers_mp4_under_full_hd_and_keeps_attribution(self):
        payload = {
            "videos": [{
                "id": 42,
                "url": "https://www.pexels.com/video/sample-42/",
                "image": "https://images.pexels.com/videos/42/cover.jpg",
                "duration": 12,
                "user": {"name": "Pexels Creator"},
                "video_files": [
                    {"file_type": "video/webm", "link": "https://cdn.pexels.example/video.webm", "width": 1920, "height": 1080},
                    {"file_type": "video/mp4", "link": "https://player.vimeo.com/external/hd.mp4", "width": 3840, "height": 2160},
                    {"file_type": "video/mp4", "link": "https://player.vimeo.com/external/medium.mp4", "width": 1920, "height": 1080},
                    {"file_type": "video/mp4", "link": "https://player.vimeo.com/external/sd.mp4", "width": 640, "height": 360},
                ],
            }],
        }
        captured = {}

        def fake_request(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            return json.dumps(payload).encode("utf-8")

        with patch.object(media_fetcher, "_curl_request", side_effect=fake_request):
            results = media_fetcher._search_pexels_videos("forest", 3, "secret-pexels-key", "landscape")

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["downloadUrl"], "https://player.vimeo.com/external/medium.mp4")
        self.assertEqual(results[0]["author"], "Pexels Creator")
        self.assertEqual(results[0]["sourcePageUrl"], payload["videos"][0]["url"])
        self.assertNotIn("secret-pexels-key", captured["url"])
        self.assertEqual(captured["headers"]["Authorization"], "secret-pexels-key")
        params = urllib.parse.parse_qs(urllib.parse.urlsplit(captured["url"]).query)
        self.assertEqual(params["orientation"], ["landscape"])
        self.assertEqual(params["per_page"], ["3"])

    def test_pixabay_video_search_uses_video_endpoint_and_medium_mp4(self):
        payload = {
            "hits": [{
                "id": 7,
                "tags": "forest, river",
                "duration": 18,
                "user": "Pixabay Creator",
                "pageURL": "https://pixabay.com/videos/forest-river-7/",
                "videos": {
                    "medium": {
                        "url": "https://cdn.pixabay.com/video/medium.mp4",
                        "thumbnail": "https://cdn.pixabay.com/video/medium.jpg",
                        "width": 1920,
                        "height": 1080,
                    },
                    "large": {
                        "url": "https://cdn.pixabay.com/video/large.mp4",
                        "width": 3840,
                        "height": 2160,
                    },
                },
            }],
        }
        captured = {}

        def fake_request(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            return json.dumps(payload).encode("utf-8")

        with patch.object(media_fetcher, "_curl_request", side_effect=fake_request):
            results = media_fetcher._search_pixabay_videos("forest river", 4, "secret-pixabay-key")

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["downloadUrl"], payload["hits"][0]["videos"]["medium"]["url"])
        self.assertEqual(results[0]["sourcePageUrl"], payload["hits"][0]["pageURL"])
        params = urllib.parse.parse_qs(urllib.parse.urlsplit(captured["url"]).query)
        self.assertEqual(params["q"], ["forest river"])
        self.assertEqual(params["safesearch"], ["true"])
        self.assertEqual(params["per_page"], ["4"])
        self.assertEqual(params["key"], ["secret-pixabay-key"])

    def test_auto_video_search_falls_back_to_keyless_wikimedia_when_ytdlp_is_unavailable(self):
        wikimedia_result = {
            "id": "commons-200",
            "provider": "wikimedia",
            "type": "video",
            "downloadUrl": "https://upload.wikimedia.org/video.webm",
        }
        with patch.object(media_fetcher, "_load_stock_keys", return_value=(None, None)), \
             patch.object(media_fetcher, "_search_ytdlp", side_effect=RuntimeError("yt-dlp belum terpasang")), \
             patch.object(media_fetcher, "_search_wikimedia_videos", return_value=[wikimedia_result]) as wikimedia, \
             patch.object(media_fetcher, "_log_step"):
            results = media_fetcher.search_media("nature footage", "video", 5)
        self.assertEqual(results, [wikimedia_result])
        wikimedia.assert_called_once_with("nature footage", 5)

    def test_auto_video_search_falls_back_to_keyless_wikimedia_when_youtube_is_blocked(self):
        wikimedia_result = {
            "id": "commons-101",
            "provider": "wikimedia",
            "type": "video",
            "downloadUrl": "https://upload.wikimedia.org/video.webm",
        }
        with patch.object(media_fetcher, "_load_stock_keys", return_value=(None, None)), \
             patch.object(media_fetcher, "_search_ytdlp", side_effect=RuntimeError("Sign in to confirm you're not a bot")), \
             patch.object(media_fetcher, "_search_wikimedia_videos", return_value=[wikimedia_result]) as wikimedia, \
             patch.object(media_fetcher, "_log_step"):
            results = media_fetcher.search_media("nature footage", "video", 5)

        self.assertEqual(results, [wikimedia_result])
        wikimedia.assert_called_once_with("nature footage", 5)

    def test_explicit_missing_provider_key_returns_actionable_error(self):
        with patch.object(media_fetcher, "_load_stock_keys", return_value=(None, None)):
            with self.assertRaisesRegex(RuntimeError, "API key Pexels belum dikonfigurasi"):
                media_fetcher.search_media("nature", "video", 2, source="pexels")


if __name__ == "__main__":
    unittest.main()
