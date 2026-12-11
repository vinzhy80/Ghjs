import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.assets import stock_worker


class StockWorkerDownloadSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dest = Path(self.temp.name) / "asset.mp4"
        self.dest.write_bytes(b"last-good-asset")

    def test_download_uses_shared_curl_transport(self):
        payload = b"x" * 4096

        def fake_download(_url, target, **_kwargs):
            Path(target).write_bytes(payload)
            return len(payload)

        with patch("engine.media_fetcher._download_file", side_effect=fake_download) as download:
            stock_worker._download("https://cdn.example.org/asset.mp4", str(self.dest))
        download.assert_called_once()
        self.assertEqual(download.call_args.args[0], "https://cdn.example.org/asset.mp4")
        self.assertEqual(self.dest.read_bytes(), payload)

    def test_private_target_failure_preserves_previous_asset(self):
        with patch("engine.media_fetcher._download_file", side_effect=ValueError("URL menuju alamat IP non-publik")):
            with self.assertRaises(ValueError):
                stock_worker._download("http://127.0.0.1/private.mp4", str(self.dest))
        self.assertEqual(self.dest.read_bytes(), b"last-good-asset")

    def test_oversize_failure_preserves_previous_asset(self):
        with patch("engine.media_fetcher._download_file", side_effect=RuntimeError("Unduhan HTTP melampaui batas ukuran")) as download:
            with self.assertRaisesRegex(RuntimeError, "melampaui batas"):
                stock_worker._download("https://cdn.example.org/asset.mp4", str(self.dest), max_bytes=4096)
        self.assertEqual(download.call_args.kwargs["max_bytes"], 4096)
        self.assertEqual(download.call_args.kwargs["min_bytes"], 1024)
        self.assertEqual(self.dest.read_bytes(), b"last-good-asset")

    def test_too_short_download_is_rejected_before_publication(self):
        with patch("engine.media_fetcher._download_file", side_effect=RuntimeError("Ukuran unduhan terlalu kecil")) as download:
            with self.assertRaisesRegex(RuntimeError, "terlalu kecil"):
                stock_worker._download("https://cdn.example.org/asset.mp4", str(self.dest))
        self.assertEqual(download.call_args.kwargs["min_bytes"], 1024)
        self.assertEqual(self.dest.read_bytes(), b"last-good-asset")


if __name__ == "__main__":
    unittest.main()
