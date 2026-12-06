import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.media_fetcher import (
    safe_download_filename,
    redact_url_for_log,
    safe_workspace_dir,
    validate_download_url,
)


class MediaDownloadSafetyTests(unittest.TestCase):
    def test_only_http_and_https_urls_are_accepted(self):
        self.assertEqual(validate_download_url("https://example.com/video"), "https://example.com/video")
        self.assertEqual(validate_download_url("http://example.com/file.mp4"), "http://example.com/file.mp4")
        for url in ("file:///etc/passwd", "ftp://example.com/a", "javascript:alert(1)", "/tmp/video.mp4"):
            with self.assertRaises(ValueError):
                validate_download_url(url)

    def test_download_log_redacts_credentials_query_values_and_fragments(self):
        url = "https://user:password@example.com/private/video.mp4?token=secret&signature=private#fragment"
        redacted = redact_url_for_log(url)
        self.assertEqual(redacted, "https://example.com/private/video.mp4?REDACTED")
        for secret in ("user", "password", "secret", "signature", "fragment"):
            self.assertNotIn(secret, redacted)

    def test_download_filename_cannot_escape_media_directory(self):
        self.assertEqual(safe_download_filename("wildlife clip.mp4"), "wildlife clip.mp4")
        for name in ("../secret.mp4", "..\\secret.mp4", "/tmp/file.mp4", "..", ""):
            with self.assertRaises(ValueError):
                safe_download_filename(name)

    def test_workspace_target_must_be_a_real_direct_child(self):
        with tempfile.TemporaryDirectory() as root:
            with patch("os.getcwd", return_value=root):
                old = os.getcwd()
                os.chdir(root)
                try:
                    base = Path("workspaces")
                    base.mkdir()
                    (base / "valid").mkdir()
                    self.assertEqual(safe_workspace_dir("valid"), (base / "valid").resolve())
                    outside = Path("outside")
                    outside.mkdir()
                    (base / "escape").symlink_to(outside, target_is_directory=True)
                    with self.assertRaises(ValueError):
                        safe_workspace_dir("escape")
                    with self.assertRaises(ValueError):
                        safe_workspace_dir("../outside")
                finally:
                    os.chdir(old)


if __name__ == "__main__":
    unittest.main()
