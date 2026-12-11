import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from engine import media_fetcher


class FakeProxy:
    proxy_url = "http://127.0.0.1:48123"
    def __enter__(self): return self
    def __exit__(self, *_args): return False


class MediaFetcherCurlTransportTests(unittest.TestCase):
    def test_api_request_uses_proxy_and_never_follows_auth_redirect(self):
        captured = {}

        def fake_run(args, **kwargs):
            captured["args"], captured["kwargs"] = args, kwargs
            return subprocess.CompletedProcess(args, 0, stdout=b'{"ok":true}', stderr=b"")

        with patch("engine.public_network.resolve_public_http_target", return_value=(urlsplit("https://api.example.com/data"), "93.184.216.34")) as resolve, \
             patch.object(media_fetcher.shutil, "which", return_value="/usr/bin/curl"), \
             patch.object(media_fetcher, "PublicEgressProxy", return_value=FakeProxy()), \
             patch.object(media_fetcher.subprocess, "run", side_effect=fake_run):
            body = media_fetcher._curl_request("https://api.example.com/data", headers={"Authorization":"test-key"}, max_bytes=1024)

        self.assertEqual(body, b'{"ok":true}')
        resolve.assert_called_once()
        self.assertIn("--proxy", captured["args"])
        self.assertIn("--noproxy", captured["args"])
        self.assertNotIn("--location", captured["args"])
        self.assertIn("Authorization: test-key", captured["args"])
        self.assertEqual(captured["kwargs"]["env"]["NO_PROXY"], "")

    def test_download_follows_http_s_only_redirects_and_atomically_publishes(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "yt-dlp"
            target.write_bytes(b"old")
            captured = {}

            def fake_run(args, **kwargs):
                captured["args"] = args
                Path(args[args.index("--output") + 1]).write_bytes(b"validated-new")
                return subprocess.CompletedProcess(args, 0, stdout=b"", stderr=b"")

            with patch("engine.public_network.resolve_public_http_target", return_value=(urlsplit("https://github.com/yt-dlp/yt-dlp/releases/download/v/yt-dlp"), "140.82.112.4")), \
                 patch.object(media_fetcher.shutil, "which", return_value="/usr/bin/curl"), \
                 patch.object(media_fetcher, "PublicEgressProxy", return_value=FakeProxy()), \
                 patch.object(media_fetcher.subprocess, "run", side_effect=fake_run):
                size = media_fetcher._curl_download("https://github.com/yt-dlp/yt-dlp/releases/download/v/yt-dlp", target, max_bytes=1024)

            self.assertEqual(size, len(b"validated-new"))
            self.assertEqual(target.read_bytes(), b"validated-new")
            self.assertIn("--location", captured["args"])
            self.assertIn("--proto-redir", captured["args"])
            self.assertFalse(list(Path(tmp).glob(".yt-dlp.curl-*.part")))

    def test_failed_download_cleans_temp_and_preserves_previous_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "media.mp4"
            target.write_bytes(b"previous")

            def failed(args, **_kwargs):
                Path(args[args.index("--output") + 1]).write_bytes(b"partial")
                return subprocess.CompletedProcess(args, 22, stdout=b"", stderr=b"HTTP error")

            with patch("engine.public_network.resolve_public_http_target", return_value=(urlsplit("https://cdn.example.org/media.mp4"), "93.184.216.34")), \
                 patch.object(media_fetcher.shutil, "which", return_value="/usr/bin/curl"), \
                 patch.object(media_fetcher, "PublicEgressProxy", return_value=FakeProxy()), \
                 patch.object(media_fetcher.subprocess, "run", side_effect=failed):
                with self.assertRaisesRegex(RuntimeError, "curl exit 22"):
                    media_fetcher._curl_download("https://cdn.example.org/media.mp4", target, max_bytes=4096)

            self.assertEqual(target.read_bytes(), b"previous")
            self.assertFalse(list(Path(tmp).glob(".media.mp4.curl-*.part")))

    def test_minimum_size_is_checked_before_atomic_replace(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "asset.bin"
            target.write_bytes(b"previous")

            def fake_run(args, **_kwargs):
                Path(args[args.index("--output") + 1]).write_bytes(b"short")
                return subprocess.CompletedProcess(args, 0, stdout=b"", stderr=b"")

            with patch("engine.public_network.resolve_public_http_target", return_value=(urlsplit("https://cdn.example.org/file"), "93.184.216.34")), \
                 patch.object(media_fetcher.shutil, "which", return_value="/usr/bin/curl"), \
                 patch.object(media_fetcher, "PublicEgressProxy", return_value=FakeProxy()), \
                 patch.object(media_fetcher.subprocess, "run", side_effect=fake_run):
                with self.assertRaisesRegex(RuntimeError, "terlalu kecil"):
                    media_fetcher._curl_download("https://cdn.example.org/file", target, max_bytes=4096, min_bytes=1024)

            self.assertEqual(target.read_bytes(), b"previous")
            self.assertFalse(list(Path(tmp).glob(".asset.bin.curl-*.part")))

    def test_download_file_forwards_minimum_size_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "asset.mp4"
            with patch.object(media_fetcher, "_curl_download", return_value=1024) as download:
                media_fetcher._download_file(
                    "https://cdn.example.org/asset.mp4",
                    target,
                    timeout=45,
                    max_bytes=4096,
                    min_bytes=1024,
                )

            self.assertEqual(download.call_args.args[0], "https://cdn.example.org/asset.mp4")
            self.assertEqual(download.call_args.args[1], target)
            self.assertEqual(download.call_args.kwargs["timeout"], 45)
            self.assertEqual(download.call_args.kwargs["max_bytes"], 4096)
            self.assertEqual(download.call_args.kwargs["min_bytes"], 1024)

    def test_private_ip_rejected_before_curl_runs(self):
        with patch("engine.public_network.resolve_public_http_target", side_effect=ValueError("URL non-publik")), \
             patch.object(media_fetcher.shutil, "which") as which, \
             patch.object(media_fetcher.subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "non-publik"):
                media_fetcher._curl_request("http://127.0.0.1/admin")
        which.assert_not_called()
        run.assert_not_called()

    def test_release_metadata_redirect_parses_effective_https_url(self):
        response_body = b"official checksum metadata"
        effective_url = (
            "https://release-assets.githubusercontent.com/"
            "github-production-release-asset/checksums"
        )
        captured = {}

        def fake_run(args, **kwargs):
            captured["args"] = list(args)
            captured["kwargs"] = kwargs
            return subprocess.CompletedProcess(
                args,
                0,
                stdout=(
                    response_body
                    + b"\\n__CONTENTSTUDIO_EFFECTIVE_URL__"
                    + effective_url.encode("ascii")
                ),
                stderr=b"",
            )

        with patch(
            "engine.public_network.resolve_public_http_target",
            return_value=(urlsplit("https://github.com/yt-dlp/yt-dlp/releases/latest"), "140.82.112.4"),
        ) as resolve, patch.object(
            media_fetcher.shutil, "which", return_value="/usr/bin/curl"
        ), patch.object(
            media_fetcher, "PublicEgressProxy", return_value=FakeProxy()
        ), patch.object(
            media_fetcher.subprocess, "run", side_effect=fake_run
        ):
            body, final_url = media_fetcher._curl_request_follow_https_redirects(
                "https://github.com/yt-dlp/yt-dlp/releases/latest",
                allowed_final_hosts=("github.com", "release-assets.githubusercontent.com"),
            )

        self.assertEqual(body, response_body)
        self.assertEqual(final_url, effective_url)
        resolve.assert_called_once()
        args = captured["args"]
        self.assertEqual(args[args.index("--proto-redir") + 1], "=https")
        self.assertEqual(
            args[args.index("--write-out") + 1],
            r"\\n__CONTENTSTUDIO_EFFECTIVE_URL__%{url_effective}",
        )
        self.assertEqual(captured["kwargs"]["env"]["NO_PROXY"], "")

    def test_release_metadata_redirect_rejects_unapproved_final_host(self):
        output = (
            b"checksum"
            + b"\\n__CONTENTSTUDIO_EFFECTIVE_URL__"
            + b"https://evil.example/checksums"
        )
        with patch(
            "engine.public_network.resolve_public_http_target",
            return_value=(urlsplit("https://github.com/yt-dlp/yt-dlp/releases/latest"), "140.82.112.4"),
        ), patch.object(
            media_fetcher.shutil, "which", return_value="/usr/bin/curl"
        ), patch.object(
            media_fetcher, "PublicEgressProxy", return_value=FakeProxy()
        ), patch.object(
            media_fetcher.subprocess,
            "run",
            return_value=subprocess.CompletedProcess([], 0, stdout=output, stderr=b""),
        ):
            with self.assertRaisesRegex(RuntimeError, "host HTTPS resmi"):
                media_fetcher._curl_request_follow_https_redirects(
                    "https://github.com/yt-dlp/yt-dlp/releases/latest"
                )

    def test_missing_curl_reports_clear_error(self):
        with patch("engine.public_network.resolve_public_http_target", return_value=(urlsplit("https://example.com"), "93.184.216.34")), \
             patch.object(media_fetcher.shutil, "which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "curl tidak tersedia"):
                media_fetcher._curl_request("https://example.com")


if __name__ == "__main__":
    unittest.main()
