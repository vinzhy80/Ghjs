import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from engine import fetch


class DownloadMediaTests(unittest.TestCase):
    def test_private_and_local_urls_are_rejected(self):
        for url in (
            "http://127.0.0.1/private",
            "http://10.0.0.8:8080/video.mp4",
            "http://localhost/media.mp4",
            "http://[::1]/private",
        ):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    fetch._validate_public_http_url(url)

    def test_public_hostname_is_accepted_only_when_dns_is_public(self):
        import socket
        public_info = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))
        with patch("engine.fetch.socket.getaddrinfo", return_value=[public_info]):
            parsed = fetch._validate_public_http_url("https://example.com/media.mp4")
        self.assertEqual(parsed.hostname, "example.com")

    def test_redirect_domains_are_matched_by_hostname_not_query_text(self):
        import socket
        public_info = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))
        url = "https://example.com/video.mp4?ref=fb.watch"
        with (
            patch("engine.fetch.socket.getaddrinfo", return_value=[public_info]),
            patch("engine.fetch.urllib.request.build_opener") as build_opener,
        ):
            self.assertEqual(fetch.resolve_url(url), url)
        build_opener.assert_not_called()

    def test_redirect_handler_rejects_private_redirect_targets(self):
        from urllib.request import Request
        handler = fetch._PublicRedirectHandler()
        request = Request("https://bit.ly/short")
        with self.assertRaisesRegex(ValueError, "non-publik"):
            handler.redirect_request(
                request, None, 302, "Found", {}, "http://127.0.0.1/internal"
            )

    def test_web_article_rejects_private_network_urls(self):
        result = fetch.fetch_web_article("http://127.0.0.1:8080/private")
        self.assertEqual(result["status"], "error")
        self.assertIn("non-publik", result["error"].lower())

    def test_web_article_uses_validated_fetch_path(self):
        class FakeResponse:
            headers = {"content-type": "text/html"}

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, limit=-1):
                return b"<html><title>Example</title><body>Public article text</body></html>"

            def geturl(self):
                return "https://example.com/article"

        with (
            patch.object(fetch, "_safe_urlopen", return_value=FakeResponse()) as safe_open,
            patch.object(fetch.urllib.request, "urlopen", side_effect=AssertionError("unsafe direct fetch")),
            patch.object(fetch.socket, "getaddrinfo", return_value=[
                (fetch.socket.AF_INET, fetch.socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))
            ]),
        ):
            result = fetch.fetch_web_article("https://example.com/article")

        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["title"], "Example")
        safe_open.assert_called_once()

    def test_cli_fallback_initializes_ffmpeg_and_returns_only_new_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            old_file = out_dir / "older.mp4"
            old_file.write_bytes(b"old media")

            def fake_run(command, **kwargs):
                output_pattern = command[command.index("-o") + 1]
                output_path = output_pattern.replace("%(ext)s", "mp4").replace("%(title)s", "new")
                Path(output_path).write_bytes(b"new media")
                return SimpleNamespace(returncode=0, stdout="", stderr="")

            with (
                patch.object(fetch, "HAS_YT_DLP", False),
                patch.object(fetch, "resolve_path", side_effect=lambda value: value),
                patch.object(fetch, "resolve_url", side_effect=lambda value, **kwargs: value),
                patch.object(fetch, "check_storage", return_value=True),
                patch.object(fetch, "get_ffmpeg_bin", return_value="/runtime/bin/ffmpeg"),
                patch.object(fetch.subprocess, "run", side_effect=fake_run) as run,
            ):
                result = fetch.download_media(
                    "https://www.youtube.com/watch?v=example",
                    str(out_dir),
                    name_prefix="fresh_clip",
                )

            result_path = Path(result["file_path"])
            self.assertEqual(result["status"], "ok")
            self.assertTrue(result_path.is_file())
            self.assertEqual(result_path.read_bytes(), b"new media")
            self.assertNotEqual(result_path, old_file)
            self.assertTrue(old_file.is_file())
            command = run.call_args.args[0]
            self.assertIn("--socket-timeout", command)
            self.assertIn("--max-filesize", command)
            self.assertIn("--no-playlist", command)
            self.assertIn("/runtime/bin/ffmpeg", command)

    def test_cli_fallback_reports_missing_binary_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch.object(fetch, "HAS_YT_DLP", False),
                patch.object(fetch, "resolve_path", side_effect=lambda value: value),
                patch.object(fetch, "resolve_url", side_effect=lambda value, **kwargs: value),
                patch.object(fetch, "check_storage", return_value=True),
                patch.object(fetch, "get_ffmpeg_bin", return_value="/runtime/bin/ffmpeg"),
                patch.object(fetch.subprocess, "run", side_effect=FileNotFoundError("yt-dlp")),
            ):
                with self.assertRaisesRegex(RuntimeError, "Binary yt-dlp tidak dapat dijalankan"):
                    fetch.download_media(
                        "https://www.youtube.com/watch?v=example",
                        tmp,
                        name_prefix="missing",
                    )

    def test_cli_success_without_a_new_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch.object(fetch, "HAS_YT_DLP", False),
                patch.object(fetch, "resolve_path", side_effect=lambda value: value),
                patch.object(fetch, "resolve_url", side_effect=lambda value, **kwargs: value),
                patch.object(fetch, "check_storage", return_value=True),
                patch.object(fetch, "get_ffmpeg_bin", return_value="/runtime/bin/ffmpeg"),
                patch.object(
                    fetch.subprocess,
                    "run",
                    return_value=SimpleNamespace(returncode=0, stdout="", stderr=""),
                ),
            ):
                with self.assertRaisesRegex(FileNotFoundError, "tidak menghasilkan file baru"):
                    fetch.download_media(
                        "https://www.youtube.com/watch?v=example",
                        tmp,
                        name_prefix="empty",
                    )


if __name__ == "__main__":
    unittest.main()
