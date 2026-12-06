import os
import tempfile
import unittest
from unittest.mock import patch

from engine.runtime import get_ffmpeg_bin, get_ffprobe_bin


class RuntimeMediaBinaryResolutionTests(unittest.TestCase):
    def _make_executable(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as stream:
            stream.write("#!/bin/sh\nexit 0\n")
        os.chmod(path, 0o755)
        return path

    def test_resolves_ffmpeg_from_active_termux_prefix(self):
        with tempfile.TemporaryDirectory() as root:
            prefix = os.path.join(root, "usr")
            expected = self._make_executable(os.path.join(prefix, "bin", "ffmpeg"))
            with patch.dict(os.environ, {"PREFIX": prefix, "TERMUX_PREFIX": prefix}, clear=False):
                with patch("shutil.which", return_value=None):
                    self.assertEqual(get_ffmpeg_bin(), os.path.realpath(expected))

    def test_resolves_ffprobe_from_active_termux_prefix(self):
        with tempfile.TemporaryDirectory() as root:
            prefix = os.path.join(root, "usr")
            expected = self._make_executable(os.path.join(prefix, "bin", "ffprobe"))
            with patch.dict(os.environ, {"PREFIX": prefix, "TERMUX_PREFIX": prefix}, clear=False):
                with patch("shutil.which", return_value=None):
                    self.assertEqual(get_ffprobe_bin(), os.path.realpath(expected))

    def test_ignores_non_executable_environment_override(self):
        with tempfile.TemporaryDirectory() as root:
            candidate = os.path.join(root, "ffmpeg")
            with open(candidate, "w", encoding="utf-8") as stream:
                stream.write("not executable")
            with patch.dict(os.environ, {"FFMPEG_BIN": candidate}, clear=False):
                with patch("shutil.which", return_value=None):
                    self.assertEqual(get_ffmpeg_bin(), "ffmpeg")


if __name__ == "__main__":
    unittest.main()
