import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import media_fetcher


class YtDlpAtomicUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.cache_bin = Path(self.temp.name)
        self.binary = self.cache_bin / "yt-dlp"

    def _release(self, payload):
        return (
            "https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.08/yt-dlp",
            hashlib.sha256(payload).hexdigest(),
            len(payload),
        )

    def _valid_script(self):
        return (
            "#!/usr/bin/env python3\n"
            + "#" + ("validated-artifact-padding-" * 5000) + "\n"
            + "print('2026.12.08')\n"
        ).encode("utf-8")

    def test_validated_candidate_replaces_old_binary_atomically(self):
        self.binary.write_text("old-known-good", encoding="utf-8")

        def fake_download(_url, destination, **_kwargs):
            destination.write_bytes(self._valid_script())

        with (
            patch.object(media_fetcher, "_ensure_cache_bin", return_value=self.cache_bin),
            patch.object(media_fetcher, "_get_ytdlp_release_asset", return_value=self._release(self._valid_script())),
            patch.object(media_fetcher, "_download_file", side_effect=fake_download),
            patch.object(media_fetcher.shutil, "which", return_value="/usr/bin/ffmpeg"),
        ):
            media_fetcher.update_ytdlp()

        self.assertTrue(self.binary.exists())
        self.assertTrue(self.binary.stat().st_mode & 0o111)
        self.assertIn(b"2026.12.08", self.binary.read_bytes())
        self.assertFalse(any(path.name.startswith(".yt-dlp-") for path in self.cache_bin.iterdir()))

    def test_invalid_download_does_not_remove_or_replace_previous_binary(self):
        self.binary.write_text("old-known-good", encoding="utf-8")

        invalid_payload = ("<html>" + ("temporary upstream error " * 6000) + "</html>").encode("utf-8")

        def fake_download(_url, destination, **_kwargs):
            destination.write_bytes(invalid_payload)

        with (
            patch.object(media_fetcher, "_ensure_cache_bin", return_value=self.cache_bin),
            patch.object(media_fetcher, "_get_ytdlp_release_asset", return_value=self._release(invalid_payload)),
            patch.object(media_fetcher, "_download_file", side_effect=fake_download),
            patch.object(media_fetcher.shutil, "which", return_value="/usr/bin/ffmpeg"),
        ):
            with self.assertRaisesRegex(RuntimeError, "not a Python executable"):
                media_fetcher.update_ytdlp()

        self.assertEqual(self.binary.read_text(encoding="utf-8"), "old-known-good")
        self.assertFalse(any(path.name.startswith(".yt-dlp-") for path in self.cache_bin.iterdir()))


    def test_checksum_mismatch_preserves_previous_binary(self):
        self.binary.write_text("old-known-good", encoding="utf-8")
        payload = self._valid_script()

        def fake_download(_url, destination, **_kwargs):
            destination.write_bytes(payload)

        release = (
            "https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.08/yt-dlp",
            "0" * 64,
            len(payload),
        )
        with (
            patch.object(media_fetcher, "_ensure_cache_bin", return_value=self.cache_bin),
            patch.object(media_fetcher, "_get_ytdlp_release_asset", return_value=release),
            patch.object(media_fetcher, "_download_file", side_effect=fake_download),
            patch.object(media_fetcher.shutil, "which", return_value="/usr/bin/ffmpeg"),
        ):
            with self.assertRaisesRegex(RuntimeError, "SHA-256 checksum"):
                media_fetcher.update_ytdlp()

        self.assertEqual(self.binary.read_text(encoding="utf-8"), "old-known-good")
        self.assertFalse(any(path.name.startswith(".yt-dlp-") for path in self.cache_bin.iterdir()))


    def test_release_asset_metadata_requires_official_url_digest_and_size(self):
        digest = "a" * 64
        payload = {
            "assets": [{
                "name": "yt-dlp",
                "browser_download_url": "https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.06/yt-dlp",
                "digest": "sha256:" + digest,
                "size": 3000000,
            }]
        }

        captured = {}

        def fake_request(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            return json.dumps(payload).encode("utf-8")

        with patch.object(media_fetcher, "_curl_request", side_effect=fake_request) as curl_request:
            url, actual_digest, size = media_fetcher._get_ytdlp_release_asset()
            curl_request.assert_called_once()
        self.assertTrue(url.startswith("https://github.com/yt-dlp/yt-dlp/releases/download/"))
        self.assertEqual(actual_digest, digest)
        self.assertEqual(size, 3000000)
        self.assertEqual(captured["timeout"], 20)
        self.assertEqual(captured["headers"]["Accept"], "application/vnd.github+json")

        payload["assets"][0]["digest"] = ""
        with patch.object(media_fetcher, "_curl_request", return_value=json.dumps(payload).encode("utf-8")):
            with self.assertRaisesRegex(RuntimeError, "SHA-256 digest"):
                media_fetcher._get_ytdlp_release_asset()

    def test_api_rate_limit_falls_back_to_official_latest_page_and_checksum_asset(self):
        digest = "a" * 64
        latest_url = "https://github.com/yt-dlp/yt-dlp/releases/latest"
        checksums_url = (
            "https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.06/SHA2-256SUMS"
        )
        captured = []

        def fallback_request(url, **kwargs):
            captured.append((url, kwargs))
            if url == latest_url:
                return b"official release page", (
                    "https://github.com/yt-dlp/yt-dlp/releases/tag/2026.12.06"
                )
            if url == checksums_url:
                return (
                    f"{digest}  yt-dlp\\n{('b' * 64)}  yt-dlp.exe\\n".encode(),
                    "https://release-assets.githubusercontent.com/signed",
                )
            raise AssertionError(f"Unexpected URL: {url}")

        with patch.object(
            media_fetcher, "_curl_request",
            side_effect=RuntimeError("HTTP request gagal (curl exit 22): HTTP error 403"),
        ), patch.object(
            media_fetcher, "_curl_request_follow_https_redirects",
            side_effect=fallback_request,
        ):
            url, actual_digest, size = media_fetcher._get_ytdlp_release_asset()

        self.assertEqual(
            url,
            "https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.06/yt-dlp",
        )
        self.assertEqual(actual_digest, digest)
        self.assertIsNone(size)
        self.assertEqual([item[0] for item in captured], [latest_url, checksums_url])
        self.assertEqual(captured[0][1]["allowed_final_hosts"], ("github.com",))
        self.assertEqual(
            captured[1][1]["allowed_final_hosts"],
            ("github.com", "release-assets.githubusercontent.com"),
        )

    def test_api_non_rate_limit_failure_does_not_use_release_page_fallback(self):
        with patch.object(
            media_fetcher, "_curl_request",
            side_effect=RuntimeError("HTTP request gagal (curl exit 22): HTTP error 404"),
        ), patch.object(media_fetcher, "_curl_request_follow_https_redirects") as fallback:
            with self.assertRaisesRegex(RuntimeError, "404"):
                media_fetcher._get_ytdlp_release_asset()
        fallback.assert_not_called()

    def test_release_page_rejects_noncanonical_or_invalid_tag_url(self):
        for url in (
            "http://github.com/yt-dlp/yt-dlp/releases/tag/2026.12.06",
            "https://evil.example/yt-dlp/yt-dlp/releases/tag/2026.12.06",
            "https://github.com/yt-dlp/yt-dlp/releases/tag/latest",
            "https://github.com/yt-dlp/yt-dlp/releases/tag/2026.12.06?next=evil",
        ):
            with self.subTest(url=url):
                with self.assertRaises(RuntimeError):
                    media_fetcher._ytdlp_version_from_latest_release_page(url)

    def test_api_rate_limit_fallback_rejects_missing_yt_dlp_checksum(self):
        with patch.object(
            media_fetcher, "_curl_request",
            side_effect=RuntimeError("HTTP request failed: 403"),
        ), patch.object(
            media_fetcher, "_curl_request_follow_https_redirects",
            side_effect=[
                (
                    b"page",
                    "https://github.com/yt-dlp/yt-dlp/releases/tag/2026.12.06",
                ),
                (
                    b"\\n".join([
                        b"b" * 64 + b"  yt-dlp.exe",
                        b"c" * 64 + b"  yt-dlp.tar.gz",
                    ]),
                    "https://release-assets.githubusercontent.com/signed",
                ),
            ],
        ):
            with self.assertRaisesRegex(RuntimeError, "does not contain the yt-dlp asset digest"):
                media_fetcher._get_ytdlp_release_asset()

    def test_update_uses_bounded_size_when_api_fallback_has_no_asset_size(self):
        payload = self._valid_script()
        digest = hashlib.sha256(payload).hexdigest()
        captured = {}

        def fake_download(_url, destination, **kwargs):
            captured.update(kwargs)
            destination.write_bytes(payload)

        def sha256_only(args, **_kwargs):
            self.assertEqual(args[0], "sha256sum")
            return __import__("subprocess").CompletedProcess(
                args, 0, stdout=f"{digest} {args[1]}\\n", stderr=""
            )

        with (
            patch.object(media_fetcher, "_ensure_cache_bin", return_value=self.cache_bin),
            patch.object(
                media_fetcher, "_get_ytdlp_release_asset",
                return_value=(
                    "https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.06/yt-dlp",
                    digest,
                    None,
                ),
            ),
            patch.object(media_fetcher, "_download_file", side_effect=fake_download),
            patch.object(media_fetcher.shutil, "which", return_value="/usr/bin/ffmpeg"),
            patch.object(media_fetcher.subprocess, "run", side_effect=sha256_only),
        ):
            media_fetcher.update_ytdlp()

        self.assertEqual(captured["max_bytes"], 32 * 1024 * 1024)
        self.assertTrue(self.binary.is_file())
        self.assertEqual(self.binary.read_bytes(), payload)

    def test_invalid_release_version_is_rejected_before_download(self):
        previous = b"old-known-good"
        self.binary.write_bytes(previous)
        invalid_url = "https://github.com/yt-dlp/yt-dlp/releases/download/latest/yt-dlp"
        payload = self._valid_script()
        with (
            patch.object(media_fetcher, "_ensure_cache_bin", return_value=self.cache_bin),
            patch.object(
                media_fetcher,
                "_get_ytdlp_release_asset",
                return_value=(invalid_url, hashlib.sha256(payload).hexdigest(), len(payload)),
            ),
            patch.object(media_fetcher, "_download_file") as download,
        ):
            with self.assertRaisesRegex(RuntimeError, "release version is invalid"):
                media_fetcher.update_ytdlp()
            download.assert_not_called()
        self.assertEqual(self.binary.read_bytes(), previous)

    def test_updater_does_not_spawn_nested_ytdlp_zipapp(self):
        payload = self._valid_script()
        digest = hashlib.sha256(payload).hexdigest()

        def fake_download(_url, destination, **_kwargs):
            destination.write_bytes(payload)

        def sha256_only(args, **_kwargs):
            self.assertEqual(args[0], "sha256sum")
            return __import__("subprocess").CompletedProcess(
                args, 0, stdout=f"{digest} {args[1]}\\n", stderr=""
            )

        with (
            patch.object(media_fetcher, "_ensure_cache_bin", return_value=self.cache_bin),
            patch.object(media_fetcher, "_get_ytdlp_release_asset", return_value=self._release(payload)),
            patch.object(media_fetcher, "_download_file", side_effect=fake_download),
            patch.object(media_fetcher.shutil, "which", return_value="/usr/bin/ffmpeg"),
            patch.object(media_fetcher.subprocess, "run", side_effect=sha256_only),
        ):
            media_fetcher.update_ytdlp()

        self.assertTrue(self.binary.is_file())
        self.assertEqual(self.binary.stat().st_size, len(payload))
        self.assertTrue(self.binary.stat().st_mode & 0o111)
        self.assertFalse(any(path.name.startswith(".yt-dlp-") for path in self.cache_bin.iterdir()))


if __name__ == "__main__":
    unittest.main()
