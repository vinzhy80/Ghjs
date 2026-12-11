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

    def test_invalid_release_version_is_rejected_before_download(self):
        previous = b"old-known-good"
        self.binary.write_bytes(previous)
        invalid_url = "https://github.com/yt-dlp/yt-dlp/releases/download/latest/yt-dlp"
        with (
            patch.object(media_fetcher, "_ensure_cache_bin", return_value=self.cache_bin),
            patch.object(
                media_fetcher,
                "_get_ytdlp_release_asset",
                return_value=(invalid_url, hashlib.sha256(self._valid_script()).hexdigest(), len(self._valid_script())),
            ),
            patch.object(media_fetcher, "_download_file") as download,
        ):
            with self.assertRaisesRegex(RuntimeError, "release version is invalid"):
                media_fetcher.update_ytdlp()
            download.assert_not_called()
        self.assertEqual(self.binary.read_bytes(), previous)

    def test_updater_never_spawns_the_downloaded_zipapp_from_its_parent_process(self):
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
