import contextlib
import io
import unittest
from unittest.mock import patch

from engine import media_fetcher


BOT_CHALLENGE = (
    "Pencarian yt-dlp gagal: ERROR: [youtube] Sign in to confirm you're not a bot. "
    "This helps protect our community."
)


class MediaSearchFailureTests(unittest.TestCase):
    def test_in_process_video_search_surfaces_actionable_youtube_challenge(self):
        with patch.object(media_fetcher, "_load_stock_keys", return_value=(None, None)), \
             patch.object(media_fetcher, "_search_ytdlp", side_effect=RuntimeError(BOT_CHALLENGE)), \
             patch.object(media_fetcher, "_log_step"):
            with self.assertRaisesRegex(
                RuntimeError,
                r"akses anonim.*Pengaturan > Akses YouTube",
            ):
                media_fetcher.search_media("Sintel trailer", "video", 1)

    def test_actionable_youtube_message_keeps_acceptance_challenge_marker(self):
        message = media_fetcher._format_media_search_failure([
            ("ytdlp", RuntimeError(BOT_CHALLENGE)),
        ])
        self.assertIn("[youtube]", message.lower())
        self.assertIn("sign in to confirm", message.lower())
        self.assertIn("not a bot", message.lower())
        self.assertIn("cookies.txt", message.lower())

    def test_generic_provider_failure_is_not_reported_as_empty_success(self):
        with patch.object(media_fetcher, "_load_stock_keys", return_value=(None, None)), \
             patch.object(media_fetcher, "_search_ytdlp", side_effect=RuntimeError("connection reset")), \
             patch.object(media_fetcher, "_log_step"):
            with self.assertRaisesRegex(RuntimeError, "ytdlp: connection reset"):
                media_fetcher.search_media("forest footage", "video", 1, source="ytdlp")

    def test_provider_error_does_not_discard_successful_results(self):
        good_item = {"provider": "wikimedia", "title": "Forest"}
        with patch.object(media_fetcher, "_load_stock_keys", return_value=("pexels-key", None)), \
             patch.object(media_fetcher, "_search_wikimedia", return_value=[good_item]), \
             patch.object(media_fetcher, "_search_pexels", side_effect=RuntimeError("HTTP 503")), \
             patch.object(media_fetcher, "_log_step"):
            results = media_fetcher.search_media("forest", "photo", 2)
        self.assertEqual(results, [good_item])

    def test_cli_search_returns_failure_instead_of_empty_json_when_all_sources_fail(self):
        stderr = io.StringIO()
        stdout = io.StringIO()
        with patch.object(media_fetcher, "_load_stock_keys", return_value=(None, None)), \
             patch.object(media_fetcher, "_search_ytdlp", side_effect=RuntimeError(BOT_CHALLENGE)), \
             patch.object(media_fetcher, "_log_step"), \
             contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(stdout):
            with self.assertRaises(SystemExit) as raised:
                media_fetcher.search([
                    "--query", "Sintel trailer",
                    "--source", "ytdlp",
                    "--type", "video",
                    "--limit", "1",
                ])
        self.assertEqual(raised.exception.code, 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("impor ulang cookies.txt", stderr.getvalue().lower())
        self.assertIn("[youtube]", stderr.getvalue())

    def test_empty_search_without_errors_still_returns_empty_list(self):
        with patch.object(media_fetcher, "_load_stock_keys", return_value=(None, None)), \
             patch.object(media_fetcher, "_search_ytdlp", return_value=[]), \
             patch.object(media_fetcher, "_log_step"), \
             contextlib.redirect_stdout(io.StringIO()):
            media_fetcher.search([
                "--query", "No matching video",
                "--source", "ytdlp",
                "--type", "video",
                "--limit", "1",
            ])


if __name__ == "__main__":
    unittest.main()
