import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from engine import media_fetcher


class MediaQaFailClosedTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.video = Path(self.temp.name) / "sample.mp4"
        self.video.write_bytes(b"media-fixture")

    def probe(self, payload, returncode=0, stderr=""):
        return SimpleNamespace(returncode=returncode, stdout=json.dumps(payload), stderr=stderr)

    def run_qa(self, result):
        with patch.object(media_fetcher, "_get_ffprobe_bin", return_value="ffprobe"), \
             patch.object(media_fetcher, "_get_ffmpeg_bin", return_value="ffmpeg"), \
             patch.object(media_fetcher.subprocess, "run", return_value=result):
            return media_fetcher.run_qa(str(self.video))

    def test_ffprobe_nonzero_is_not_a_pass(self):
        result = self.run_qa(SimpleNamespace(returncode=1, stdout="", stderr="invalid data"))
        self.assertFalse(result["ok"], repr(result))
        self.assertFalse(result["passed"], repr(result))
        self.assertIn("Probe media gagal", result["issues"][0])

    def test_empty_or_missing_stream_json_is_not_a_pass(self):
        result = self.run_qa(self.probe({"format": {"duration": "12"}}))
        self.assertFalse(result["passed"], repr(result))
        self.assertIn("Probe media gagal", result["issues"][0])

    def test_format_duration_without_video_stream_is_not_a_video(self):
        result = self.run_qa(self.probe({"streams": [], "format": {"duration": "12"}}))
        self.assertTrue(result["ok"], repr(result))
        self.assertFalse(result["passed"], repr(result))
        self.assertIn("Video stream wajib tidak ditemukan", result["issues"])

    def test_valid_audio_only_file_passes_without_video_stream(self):
        audio = Path(self.temp.name) / "voice.mp3"
        audio.write_bytes(b"audio-fixture")
        payload = {
            "streams": [{"codec_type": "audio", "codec_name": "mp3", "sample_rate": "24000", "channels": 1}],
            "format": {"duration": "5.25"}
        }
        with patch.object(media_fetcher, "_get_ffprobe_bin", return_value="ffprobe"), \
             patch.object(media_fetcher, "_get_ffmpeg_bin", return_value="ffmpeg"), \
             patch.object(media_fetcher.subprocess, "run", return_value=self.probe(payload)):
            result = media_fetcher.run_qa(str(audio))
        self.assertIn("hasAudio", result, repr(result))
        self.assertTrue(result["ok"], repr(result))
        self.assertTrue(result["passed"], repr(result))
        self.assertTrue(result["hasAudio"])
        self.assertEqual(result["durationSec"], 5.25)

    def test_valid_video_without_audio_is_allowed(self):
        payload = {
            "streams": [{"codec_type": "video", "codec_name": "h264", "width": 1280, "height": 720}],
            "format": {"duration": "5.0"}
        }
        with patch.object(media_fetcher, "_get_ffprobe_bin", return_value="ffprobe"), \
             patch.object(media_fetcher, "_get_ffmpeg_bin", return_value="ffmpeg"), \
             patch.object(media_fetcher.subprocess, "run", return_value=self.probe(payload)):
            result = media_fetcher.run_qa(str(self.video))
        self.assertIn("hasAudio", result, repr(result))
        self.assertTrue(result["ok"], repr(result))
        self.assertTrue(result["passed"], repr(result))
        self.assertFalse(result["hasAudio"])

    def test_malformed_json_is_not_a_pass(self):
        malformed = SimpleNamespace(returncode=0, stdout="{not-json", stderr="")
        result = self.run_qa(malformed)
        self.assertFalse(result["ok"], repr(result))
        self.assertFalse(result["passed"], repr(result))


    def test_qa_cli_returns_nonzero_when_media_is_rejected(self):
        with patch.object(media_fetcher, "run_qa", return_value={"ok": True, "passed": False, "issues": ["invalid"]}):
            with patch("sys.stdout"):
                with self.assertRaises(SystemExit) as raised:
                    media_fetcher.qa(["--file", str(self.video)])
        self.assertEqual(raised.exception.code, 1)

    def test_qa_cli_returns_zero_only_when_media_passes(self):
        with patch.object(media_fetcher, "run_qa", return_value={"ok": True, "passed": True, "issues": []}):
            with patch("sys.stdout"):
                with self.assertRaises(SystemExit) as raised:
                    media_fetcher.qa(["--file", str(self.video)])
        self.assertEqual(raised.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
