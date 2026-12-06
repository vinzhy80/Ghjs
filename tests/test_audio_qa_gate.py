import os
import tempfile
import unittest
from unittest.mock import patch

from engine.assets.qa_gate import verify_asset


class AudioAssetQATests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.audio_path = os.path.join(self.temp_dir.name, "sample.mp3")
        with open(self.audio_path, "wb") as handle:
            handle.write(b"ID3" + (b"\x00" * 9000))

    @patch("engine.assets.qa_gate.probe_media", return_value=None)
    def test_rejects_audio_when_ffprobe_cannot_validate_it(self, _probe):
        ok, reason = verify_asset(self.audio_path, "audio")
        self.assertFalse(ok)
        self.assertIn("ffprobe", reason)

    @patch(
        "engine.assets.qa_gate.probe_media",
        return_value={
            "streams": [{"codec_type": "video"}],
            "video": {"codec_type": "video"},
            "audio": None,
            "width": 640,
            "height": 360,
            "duration": 2.0,
            "format": {},
        },
    )
    def test_rejects_media_without_an_audio_stream(self, _probe):
        ok, reason = verify_asset(self.audio_path, "audio")
        self.assertFalse(ok)
        self.assertIn("stream audio", reason)

    @patch(
        "engine.assets.qa_gate.probe_media",
        return_value={
            "streams": [{"codec_type": "audio", "codec_name": "mp3"}],
            "video": None,
            "audio": {"codec_type": "audio", "codec_name": "mp3"},
            "width": 0,
            "height": 0,
            "duration": 2.0,
            "format": {},
        },
    )
    def test_accepts_audio_with_a_verified_audio_stream_and_duration(self, _probe):
        ok, reason = verify_asset(self.audio_path, "audio")
        self.assertTrue(ok, reason)
        self.assertIn("Aset valid", reason)


if __name__ == "__main__":
    unittest.main()
