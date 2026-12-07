import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import media_fetcher


class YtDlpUpdateIntegrityTests(unittest.TestCase):
    def test_verified_update_replaces_old_binary_only_after_version_probe(self):
        payload = b"verified-yt-dlp-payload"
        digest = hashlib.sha256(payload).hexdigest()
        manifest = f"{digest}  yt-dlp\n".encode("utf-8")
        with tempfile.TemporaryDirectory() as temp:
            cache = Path(temp)
            target = cache / "yt-dlp"
            target.write_bytes(b"old-working-binary")
            with patch.object(media_fetcher, "_ensure_cache_bin", return_value=cache), patch.object(
                media_fetcher, "_read_url_limited", side_effect=[manifest, payload]
            ), patch.object(
                media_fetcher.subprocess, "run",
                return_value=subprocess.CompletedProcess(args=[], returncode=0, stdout="2026.12.07\n", stderr=""),
            ):
                media_fetcher.update_ytdlp()
            self.assertEqual(target.read_bytes(), payload)
            self.assertTrue(target.stat().st_mode & 0o111)
            self.assertFalse(list(cache.glob(".yt-dlp-*.part")))

    def test_checksum_mismatch_preserves_existing_binary(self):
        payload = b"unverified-payload"
        manifest = (("0" * 64) + "  yt-dlp\n").encode("utf-8")
        with tempfile.TemporaryDirectory() as temp:
            cache = Path(temp)
            target = cache / "yt-dlp"
            target.write_bytes(b"old-working-binary")
            with patch.object(media_fetcher, "_ensure_cache_bin", return_value=cache), patch.object(
                media_fetcher, "_read_url_limited", side_effect=[manifest, payload]
            ):
                with self.assertRaisesRegex(RuntimeError, "Checksum"):
                    media_fetcher.update_ytdlp()
            self.assertEqual(target.read_bytes(), b"old-working-binary")
            self.assertFalse(list(cache.glob(".yt-dlp-*.part")))

    def test_download_failure_preserves_existing_binary(self):
        manifest = (("a" * 64) + "  yt-dlp\n").encode("utf-8")
        with tempfile.TemporaryDirectory() as temp:
            cache = Path(temp)
            target = cache / "yt-dlp"
            target.write_bytes(b"old-working-binary")
            with patch.object(media_fetcher, "_ensure_cache_bin", return_value=cache), patch.object(
                media_fetcher, "_read_url_limited", side_effect=[manifest, OSError("network unavailable")]
            ):
                with self.assertRaisesRegex(OSError, "network unavailable"):
                    media_fetcher.update_ytdlp()
            self.assertEqual(target.read_bytes(), b"old-working-binary")
            self.assertFalse(list(cache.glob(".yt-dlp-*.part")))


if __name__ == "__main__":
    unittest.main()
