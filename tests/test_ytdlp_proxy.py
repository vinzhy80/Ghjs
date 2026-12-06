import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import engine.fetch as fetch
import engine.media_fetcher as media_fetcher


PROXY_URL = "http://contentstudio:" + ("a" * 64) + "@127.0.0.1:18924"


class FakeYoutubeDL:
    instances = []

    def __init__(self, options):
        self.options = options
        self.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def extract_info(self, target, download=False):
        self.target = target
        self.download_flag = download
        return {
            "id": "video123",
            "title": "Proxy Test Video",
            "entries": [{
                "id": "video123",
                "title": "Proxy Test Video",
                "webpage_url": "https://www.youtube.com/watch?v=video123",
                "thumbnail": "https://i.ytimg.com/vi/video123/default.jpg",
                "duration": 45,
                "uploader": "Test Channel",
            }],
        }

    def download(self, urls):
        self.urls = urls
        target = self.options["outtmpl"]
        target = target.replace("%(title)s", "Proxy Test Video").replace("%(ext)s", "mp4")
        Path(target).write_bytes(b"fake-media")


class YtDlpProxyIntegrationTests(unittest.TestCase):
    def setUp(self):
        FakeYoutubeDL.instances.clear()

    def test_youtube_metadata_extraction_uses_authenticated_proxy(self):
        fake_module = SimpleNamespace(YoutubeDL=FakeYoutubeDL)
        with (
            patch.object(fetch, "HAS_YT_DLP", True),
            patch.object(fetch, "yt_dlp", fake_module),
            patch.object(fetch, "resolve_url", return_value="https://www.youtube.com/watch?v=video123"),
            patch.object(fetch, "validate_public_url", side_effect=lambda value: value),
            patch.object(fetch, "get_ytdlp_proxy_url", return_value=PROXY_URL),
        ):
            result = fetch.analyze_youtube_url("https://www.youtube.com/watch?v=video123")

        self.assertEqual(result["status"], "ok")
        self.assertEqual(len(FakeYoutubeDL.instances), 1)
        options = FakeYoutubeDL.instances[0].options
        self.assertEqual(options["proxy"], PROXY_URL)
        self.assertFalse(options["enable_file_urls"])

    def test_media_search_uses_authenticated_proxy(self):
        fake_module = SimpleNamespace(YoutubeDL=FakeYoutubeDL)
        with (
            patch.object(media_fetcher, "HAS_YT_DLP", True),
            patch.object(media_fetcher, "yt_dlp", fake_module),
            patch.object(media_fetcher, "get_ytdlp_proxy_url", return_value=PROXY_URL),
        ):
            results = media_fetcher._search_ytdlp("forest wildlife", 3)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], "video123")
        options = FakeYoutubeDL.instances[0].options
        self.assertEqual(options["proxy"], PROXY_URL)
        self.assertFalse(options["enable_file_urls"])

    def test_media_download_uses_authenticated_proxy_and_returns_validated_output(self):
        fake_module = SimpleNamespace(YoutubeDL=FakeYoutubeDL)
        with tempfile.TemporaryDirectory() as root:
            with (
                patch.object(media_fetcher, "HAS_YT_DLP", True),
                patch.object(media_fetcher, "yt_dlp", fake_module),
                patch.object(media_fetcher, "validate_public_url", side_effect=lambda value, **kwargs: value),
                patch.object(media_fetcher, "get_ytdlp_proxy_url", return_value=PROXY_URL),
                patch.object(media_fetcher, "get_root_dir", return_value=root),
                patch.object(media_fetcher, "_get_ffmpeg_bin", return_value="/usr/bin/ffmpeg"),
                patch.object(media_fetcher, "run_qa", return_value={"passed": True}),
            ):
                result = media_fetcher.download([
                    "--url", "https://www.youtube.com/watch?v=video123",
                    "--filename", "clip.mp4",
                ])

            self.assertTrue(result["ok"])
            self.assertTrue(Path(result["file"]).is_file())
            options = FakeYoutubeDL.instances[0].options
            self.assertEqual(options["proxy"], PROXY_URL)
            self.assertFalse(options["enable_file_urls"])

    def test_yt_dlp_cli_binary_download_path_has_been_removed(self):
        source = Path(media_fetcher.__file__).read_text(encoding="utf-8")
        self.assertNotIn("releases/latest/download/yt-dlp", source)
        self.assertNotIn("yt-dlp.zip", source)


if __name__ == "__main__":
    unittest.main()
