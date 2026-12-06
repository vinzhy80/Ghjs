import io
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.assets import clip_worker


class FakeHttpResponse(io.BytesIO):
    def getheader(self, name):
        return None


class FakeClipYoutubeDL:
    instances = []

    def __init__(self, options):
        self.options = options
        self.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def download(self, targets):
        self.targets = targets
        Path(self.options["outtmpl"]).write_bytes(b"clip-bytes")
        return 0

    def extract_info(self, target, download=False):
        self.target = target
        self.download_flag = download
        return {
            "thumbnail": "https://images.example/public-thumbnail.jpg",
            "thumbnails": [],
        }


class ClipWorkerEgressTests(unittest.TestCase):
    def setUp(self):
        FakeClipYoutubeDL.instances.clear()
        self.fake_module = types.SimpleNamespace(YoutubeDL=FakeClipYoutubeDL)

    def test_scene_clip_download_uses_authenticated_proxy(self):
        fake_utils = types.ModuleType("yt_dlp.utils")
        fake_utils.download_range_func = lambda info, ranges: {"ranges": ranges}
        with tempfile.TemporaryDirectory() as root:
            raw_path = os.path.join(root, "scene.mp4")
            with (
                patch.object(clip_worker, "resolve_ytdlp", return_value=self.fake_module),
                patch.object(clip_worker, "validate_public_url", side_effect=lambda value, **kwargs: value),
                patch.object(clip_worker, "get_ytdlp_proxy_url", return_value="http://contentstudio:token@127.0.0.1:18924"),
                patch.dict(sys.modules, {"yt_dlp.utils": fake_utils}),
            ):
                ok, result = clip_worker._download_section(
                    "https://www.youtube.com/watch?v=video123",
                    raw_path,
                    1.0,
                    8.0,
                )
            self.assertTrue(ok)
            self.assertEqual(result, raw_path)
            options = FakeClipYoutubeDL.instances[0].options
            self.assertEqual(options["proxy"], "http://contentstudio:token@127.0.0.1:18924")
            self.assertFalse(options["enable_file_urls"])
            self.assertEqual(options["max_filesize"], 90 * 1024 * 1024)
            self.assertEqual(options["download_ranges"]["ranges"], [(1.0, 8.0)])

    def test_thumbnail_metadata_and_download_use_authenticated_proxy(self):
        fake_response = FakeHttpResponse(b"x" * 2048)
        with tempfile.TemporaryDirectory() as root:
            out_path = os.path.join(root, "still.png")
            with (
                patch.object(clip_worker, "resolve_ytdlp", return_value=self.fake_module),
                patch.object(clip_worker, "validate_public_url", side_effect=lambda value, **kwargs: value),
                patch.object(clip_worker, "get_ytdlp_proxy_url", return_value="http://contentstudio:token@127.0.0.1:18924"),
                patch.object(clip_worker, "open_request", return_value=fake_response),
                patch("engine.assets.stock_worker._normalize_image"),
            ):
                result = clip_worker.fetch_still_from_url(
                    "https://www.youtube.com/watch?v=video123",
                    out_path,
                    "16:9",
                )
            self.assertEqual(result["status"], "ok", result)
            self.assertTrue(Path(result["file"]).is_file())
            options = FakeClipYoutubeDL.instances[0].options
            self.assertEqual(options["proxy"], "http://contentstudio:token@127.0.0.1:18924")
            self.assertFalse(options["enable_file_urls"])


if __name__ == "__main__":
    unittest.main()
