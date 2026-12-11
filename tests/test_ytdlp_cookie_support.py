import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import media_fetcher


COOKIE_TEXT = """# Netscape HTTP Cookie File
.youtube.com\tTRUE\t/\tTRUE\t1893456000\tLOGIN_INFO\tdummy-login-cookie
#HttpOnly_.youtube.com\tTRUE\t/\tTRUE\t1893456000\tSAPISID\tdummy-http-only-cookie
.google.com\tTRUE\t/\tTRUE\t1893456000\tSID\tdummy-google-cookie
"""


class YtDlpCookieSupportTests(unittest.TestCase):
    def test_valid_netscape_file_must_include_youtube_cookie(self):
        self.assertEqual(media_fetcher._validate_ytdlp_cookie_file_text(COOKIE_TEXT), 3)

    def test_cookie_validation_does_not_echo_values_in_errors(self):
        with self.assertRaises(RuntimeError) as error:
            media_fetcher._validate_ytdlp_cookie_file_text(
                "# Netscape HTTP Cookie File\n.youtube.com\tINVALID\t/\tTRUE\t1\tsecret-name\tsecret-value\n"
            )
        self.assertNotIn("secret-value", str(error.exception))

    def test_google_only_cookie_file_is_rejected(self):
        content = (
            "# Netscape HTTP Cookie File\n"
            ".google.com\tTRUE\t/\tTRUE\t1893456000\tSID\tdummy\n"
        )
        with self.assertRaisesRegex(RuntimeError, "domain YouTube"):
            media_fetcher._validate_ytdlp_cookie_file_text(content)

    def test_malformed_netscape_record_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Baris cookies"):
            media_fetcher._validate_ytdlp_cookie_file_text(
                "# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t1\tSID\n"
            )

    def test_missing_cookie_file_keeps_anonymous_mode(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"HOME": temp}):
            self.assertEqual(media_fetcher._ytdlp_cookie_args(), [])


    def test_search_does_not_start_the_updater_inside_the_search_process(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(media_fetcher, "_ensure_cache_bin", return_value=Path(temp)), \
                 patch.object(media_fetcher, "update_ytdlp") as updater:
                with self.assertRaisesRegex(RuntimeError, "melalui Bridge"):
                    media_fetcher._search_ytdlp("Sintel", 1)
                updater.assert_not_called()

    def test_download_requires_bridge_verified_binary_instead_of_nested_update(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(media_fetcher, "_ensure_cache_bin", return_value=Path(temp)), \
                 patch.object(media_fetcher, "update_ytdlp") as updater:
                with self.assertRaisesRegex(RuntimeError, "melalui Bridge"):
                    media_fetcher.download(["--url", "https://93.184.216.34/video.mp4"])
                updater.assert_not_called()

    def test_valid_private_cookie_file_is_passed_as_a_path_only(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"HOME": temp}):
            cookie_file = Path(temp) / ".config" / "contentstudio" / "yt-dlp-cookies.txt"
            cookie_file.parent.mkdir(parents=True)
            cookie_file.write_text(COOKIE_TEXT, encoding="utf-8")
            cookie_file.chmod(0o600)
            self.assertEqual(media_fetcher._ytdlp_cookie_args(), ["--cookies", str(cookie_file)])

    def test_cookie_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"HOME": temp}):
            cookie_dir = Path(temp) / ".config" / "contentstudio"
            cookie_dir.mkdir(parents=True)
            outside = Path(temp) / "outside-cookies.txt"
            outside.write_text(COOKIE_TEXT, encoding="utf-8")
            outside.chmod(0o600)
            (cookie_dir / "yt-dlp-cookies.txt").symlink_to(outside)
            with self.assertRaisesRegex(RuntimeError, "reguler privat"):
                media_fetcher._ytdlp_cookie_args()

    def test_group_or_world_readable_cookie_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"HOME": temp}):
            cookie_file = Path(temp) / ".config" / "contentstudio" / "yt-dlp-cookies.txt"
            cookie_file.parent.mkdir(parents=True)
            cookie_file.write_text(COOKIE_TEXT, encoding="utf-8")
            cookie_file.chmod(0o644)
            with self.assertRaisesRegex(RuntimeError, "privat"):
                media_fetcher._ytdlp_cookie_args()


if __name__ == "__main__":
    unittest.main()
