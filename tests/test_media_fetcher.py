import tempfile
import unittest
from pathlib import Path

from engine.media_fetcher import (
    _ensure_safe_subdir,
    _valid_timestamp,
    _validate_public_media_url,
)


class MediaFetcherSecurityTests(unittest.TestCase):
    def test_rejects_non_https_and_unsupported_hosts(self):
        for value in (
            "http://youtube.com/watch?v=abc",
            "file:///etc/passwd",
            "https://127.0.0.1/private",
            "https://localhost/admin",
            "https://example.com/video.mp4",
        ):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    _validate_public_media_url(value)

    def test_rejects_workspace_subdirectory_symlink_escape(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "workspace"
            outside = Path(temp) / "outside"
            root.mkdir()
            outside.mkdir()
            (root / "assets").symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                _ensure_safe_subdir(root, "assets")

    def test_timestamp_validation(self):
        self.assertTrue(_valid_timestamp("00:00:10"))
        self.assertTrue(_valid_timestamp("1:02:03.500"))
        self.assertTrue(_valid_timestamp("15.25"))
        self.assertFalse(_valid_timestamp("10;rm -rf /"))
        self.assertFalse(_valid_timestamp("../secret"))


if __name__ == "__main__":
    unittest.main()
