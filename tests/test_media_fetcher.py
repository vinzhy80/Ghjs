import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from engine import media_fetcher


class FakeResponse:
    def __init__(self, payload):
        self.stream = io.BytesIO(payload)
        self.headers = {}

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def geturl(self):
        return "https://github.com/yt-dlp/yt-dlp/releases/download/test/yt-dlp"

    def read(self, size=-1):
        return self.stream.read(size)


class MediaFetcherIntegrityTests(unittest.TestCase):
    def test_ytdlp_pin_matches_published_stable_release(self):
        self.assertEqual(media_fetcher.YTDLP_VERSION, "2026.11.23")
        self.assertEqual(
            media_fetcher.YTDLP_SHA256,
            "e8665ed64d6b9172773e812f891fb707a0cb1ee8d9ef4fc1acb00cabee4c5256",
        )

    def test_verified_download_is_written_atomically(self):
        payload = b"verified-binary-payload"
        expected = hashlib.sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "yt-dlp"
            with patch("engine.media_fetcher.urllib.request.urlopen", return_value=FakeResponse(payload)):
                media_fetcher._download_file(
                    "https://github.com/yt-dlp/yt-dlp/releases/download/test/yt-dlp",
                    dest,
                    expected_sha256=expected,
                )
            self.assertEqual(dest.read_bytes(), payload)
            self.assertFalse(Path(str(dest) + ".part").exists())

    def test_checksum_failure_preserves_existing_binary(self):
        payload = b"tampered-binary"
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "yt-dlp"
            dest.write_bytes(b"previous-working-binary")
            with patch("engine.media_fetcher.urllib.request.urlopen", return_value=FakeResponse(payload)):
                with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                    media_fetcher._download_file(
                        "https://github.com/yt-dlp/yt-dlp/releases/download/test/yt-dlp",
                        dest,
                        expected_sha256="0" * 64,
                    )
            self.assertEqual(dest.read_bytes(), b"previous-working-binary")
            self.assertFalse(Path(str(dest) + ".part").exists())

    def test_update_failure_does_not_delete_previous_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp)
            dest = cache_dir / "yt-dlp"
            dest.write_bytes(b"previous-working-binary")
            with patch("engine.media_fetcher._ensure_cache_bin", return_value=cache_dir), patch(
                "engine.media_fetcher._download_file",
                side_effect=RuntimeError("network unavailable"),
            ):
                with self.assertRaisesRegex(RuntimeError, "network unavailable"):
                    media_fetcher.update_ytdlp()
            self.assertEqual(dest.read_bytes(), b"previous-working-binary")

    def _run_audio_qa(self, audio_streams):
        with tempfile.TemporaryDirectory() as tmp:
            audio_path = Path(tmp) / "voice.mp3"
            audio_path.write_bytes(b"ID3" + (b"\\x00" * 9000))
            responses = [
                SimpleNamespace(returncode=0, stdout=json.dumps({"streams": []}), stderr=""),
                SimpleNamespace(returncode=0, stdout=json.dumps({"format": {"duration": "12.0"}}), stderr=""),
                SimpleNamespace(returncode=0, stdout=json.dumps({"streams": audio_streams}), stderr=""),
            ]
            with patch("engine.media_fetcher._get_ffprobe_bin", return_value="ffprobe"), patch(
                "engine.media_fetcher._get_ffmpeg_bin", return_value="ffmpeg"
            ), patch("engine.media_fetcher.subprocess.run", side_effect=responses):
                return media_fetcher.run_qa(str(audio_path))

    def test_pexels_video_search_selects_matching_orientation_and_hd_file(self):
        payload = {
            "videos": [{
                "id": 42,
                "url": "https://www.pexels.com/video/forest-42/",
                "image": "https://images.pexels.com/forest.jpg",
                "duration": 18,
                "user": {"name": "Wildlife Creator"},
                "video_files": [
                    {"width": 720, "height": 1280, "quality": "sd", "file_type": "video/mp4", "link": "https://videos.pexels.com/sd.mp4"},
                    {"width": 1080, "height": 1920, "quality": "hd", "file_type": "video/mp4", "link": "https://videos.pexels.com/hd.mp4"},
                    {"width": 2160, "height": 3840, "quality": "hd", "file_type": "video/mp4", "link": "https://videos.pexels.com/4k.mp4"},
                ],
                "video_pictures": [],
            }]
        }
        response = io.BytesIO(json.dumps(payload).encode("utf-8"))
        with patch("engine.media_fetcher.urllib.request.urlopen", return_value=response):
            results = media_fetcher._search_pexels_videos("forest", 3, "pexels-key", "portrait")

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["provider"], "pexels")
        self.assertEqual(results[0]["type"], "video")
        self.assertEqual(results[0]["width"], 1080)
        self.assertEqual(results[0]["height"], 1920)
        self.assertEqual(results[0]["downloadUrl"], "https://videos.pexels.com/hd.mp4")
        self.assertEqual(results[0]["author"], "Wildlife Creator")
        self.assertEqual(results[0]["sourceUrl"], "https://www.pexels.com/video/forest-42/")
        self.assertEqual(results[0]["licenseName"], "Pexels License")
        self.assertEqual(results[0]["licenseUrl"], "https://www.pexels.com/license/")

    def test_pixabay_video_search_selects_medium_video_and_thumbnail(self):
        payload = {
            "hits": [{
                "id": 73,
                "pageURL": "https://pixabay.com/videos/id-73/",
                "tags": "forest deer",
                "duration": 14,
                "user": "Nature Creator",
                "videos": {
                    "large": {"width": 3840, "height": 2160, "url": "https://cdn.pixabay.com/large.mp4", "thumbnail": "https://cdn.pixabay.com/large.jpg"},
                    "medium": {"width": 1920, "height": 1080, "url": "https://cdn.pixabay.com/medium.mp4", "thumbnail": "https://cdn.pixabay.com/medium.jpg"},
                    "small": {"width": 1280, "height": 720, "url": "https://cdn.pixabay.com/small.mp4", "thumbnail": "https://cdn.pixabay.com/small.jpg"},
                },
            }]
        }
        response = io.BytesIO(json.dumps(payload).encode("utf-8"))
        with patch("engine.media_fetcher.urllib.request.urlopen", return_value=response):
            results = media_fetcher._search_pixabay_videos("deer", 3, "pixabay-key", "landscape")

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["provider"], "pixabay")
        self.assertEqual(results[0]["width"], 1920)
        self.assertEqual(results[0]["height"], 1080)
        self.assertEqual(results[0]["downloadUrl"], "https://cdn.pixabay.com/medium.mp4")
        self.assertEqual(results[0]["thumbnailUrl"], "https://cdn.pixabay.com/medium.jpg")
        self.assertEqual(results[0]["sourceUrl"], "https://pixabay.com/videos/id-73/")
        self.assertEqual(results[0]["licenseName"], "Pixabay License")
        self.assertEqual(results[0]["licenseUrl"], "https://pixabay.com/service/license-summary/")

    def test_wikimedia_search_filters_noncommercial_and_unverified_licenses(self):
        payload = {
            "query": {
                "pages": {
                    "1": {
                        "pageid": 1,
                        "title": "File:Licensed deer.jpg",
                        "fullurl": "https://commons.wikimedia.org/wiki/File:Licensed_deer.jpg",
                        "imageinfo": [{
                            "url": "https://upload.wikimedia.org/deer.jpg",
                            "thumburl": "https://upload.wikimedia.org/deer-thumb.jpg",
                            "width": 1920,
                            "height": 1080,
                            "extmetadata": {
                                "LicenseShortName": {"value": "CC BY-SA 4.0"},
                                "LicenseUrl": {"value": "https://creativecommons.org/licenses/by-sa/4.0/"},
                                "Artist": {"value": "<a href='https://example.org'>Jane Doe</a>"},
                            },
                        }],
                    },
                    "2": {
                        "pageid": 2,
                        "title": "File:NC deer.jpg",
                        "fullurl": "https://commons.wikimedia.org/wiki/File:NC_deer.jpg",
                        "imageinfo": [{"extmetadata": {"LicenseShortName": {"value": "CC BY-NC 4.0"}}}],
                    },
                    "3": {
                        "pageid": 3,
                        "title": "File:Unknown deer.jpg",
                        "fullurl": "https://commons.wikimedia.org/wiki/File:Unknown_deer.jpg",
                        "imageinfo": [{"extmetadata": {}}],
                    },
                }
            }
        }
        response = io.BytesIO(json.dumps(payload).encode("utf-8"))
        with patch("engine.media_fetcher.urllib.request.urlopen", return_value=response):
            results = media_fetcher._search_wikimedia("deer", 6)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["licenseName"], "CC BY-SA 4.0")
        self.assertEqual(results[0]["author"], "Jane Doe")
        self.assertEqual(results[0]["sourceUrl"], "https://commons.wikimedia.org/wiki/File:Licensed_deer.jpg")

    def test_auto_photo_search_prioritizes_stock_providers_before_wikimedia(self):
        with (
            patch.object(media_fetcher, "_load_stock_keys", return_value=("pexels-key", "pixabay-key")),
            patch.object(media_fetcher, "_search_pexels", return_value=[{"provider": "pexels"}]),
            patch.object(media_fetcher, "_search_pixabay", return_value=[{"provider": "pixabay"}]),
            patch.object(media_fetcher, "_search_wikimedia", return_value=[{"provider": "wikimedia"}]),
        ):
            results = media_fetcher.search_media("wildlife", media_type="photo", limit=6, source="auto")

        self.assertEqual([item["provider"] for item in results], ["pexels", "pixabay", "wikimedia"])

    def test_auto_video_search_prioritizes_free_stock_sources_before_ytdlp(self):
        with (
            patch.object(media_fetcher, "_load_stock_keys", return_value=("pexels-key", "pixabay-key")),
            patch.object(media_fetcher, "_search_pexels_videos", return_value=[{"provider": "pexels"}]),
            patch.object(media_fetcher, "_search_pixabay_videos", return_value=[{"provider": "pixabay"}]),
            patch.object(media_fetcher, "_search_ytdlp", return_value=[{"provider": "ytdlp"}]),
        ):
            results = media_fetcher.search_media("wildlife", media_type="video", limit=6, source="auto")

        self.assertEqual([item["provider"] for item in results], ["pexels", "pixabay", "ytdlp"])

    def test_audio_qa_rejects_file_without_audio_stream(self):
        result = self._run_audio_qa([])
        self.assertFalse(result["passed"])
        self.assertTrue(any("Stream audio" in issue for issue in result["issues"]))

    def test_audio_qa_accepts_verified_audio_stream(self):
        result = self._run_audio_qa([{"codec_name": "mp3"}])
        self.assertTrue(result["passed"], result["issues"])
        self.assertTrue(result["hasAudio"])


if __name__ == "__main__":
    unittest.main()
