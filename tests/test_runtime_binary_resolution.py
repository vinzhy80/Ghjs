import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.runtime import get_ffmpeg_bin, get_ffprobe_bin


class RuntimeBinaryResolutionTests(unittest.TestCase):
    def test_ffmpeg_prefers_binary_in_active_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "bin" / "ffmpeg"
            binary.parent.mkdir()
            binary.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            binary.chmod(0o755)
            with patch.dict(os.environ, {"PREFIX": tmp}, clear=True), patch("shutil.which", return_value=None):
                self.assertEqual(get_ffmpeg_bin(), str(binary))

    def test_ffprobe_prefers_binary_in_active_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "bin" / "ffprobe"
            binary.parent.mkdir()
            binary.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            binary.chmod(0o755)
            with patch.dict(os.environ, {"PREFIX": tmp}, clear=True), patch("shutil.which", return_value=None):
                self.assertEqual(get_ffprobe_bin(), str(binary))

    def test_explicit_binary_override_has_priority(self):
        with tempfile.TemporaryDirectory() as tmp:
            override = Path(tmp) / "custom-ffmpeg"
            override.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            override.chmod(0o755)
            with patch.dict(os.environ, {"PREFIX": "/unused", "FFMPEG_BIN": str(override)}, clear=True):
                self.assertEqual(get_ffmpeg_bin(), str(override))


if __name__ == "__main__":
    unittest.main()
