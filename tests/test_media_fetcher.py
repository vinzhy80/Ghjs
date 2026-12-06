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
