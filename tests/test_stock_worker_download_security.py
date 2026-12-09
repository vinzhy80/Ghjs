import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.assets import stock_worker


class FakeResponse:
    def __init__(self, data: bytes, headers=None):
        self.data = data
        self.offset = 0
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        if size is None or size < 0:
            size = len(self.data) - self.offset
        chunk = self.data[self.offset:self.offset + size]
        self.offset += len(chunk)
        return chunk


class StockWorkerDownloadSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dest = Path(self.temp.name) / "asset.mp4"
        self.dest.write_bytes(b"last-good-asset")

    def test_download_uses_pinned_public_transport_and_publishes_atomically(self):
        data = b"x" * 4096
        response = FakeResponse(data, {"Content-Length": str(len(data))})
        with patch("engine.fetch._safe_urlopen", return_value=response) as safe_open:
            stock_worker._download("https://cdn.example.org/asset.mp4", str(self.dest))
        request = safe_open.call_args.args[0]
        self.assertEqual(request.full_url, "https://cdn.example.org/asset.mp4")
        self.assertEqual(self.dest.read_bytes(), data)
        self.assertEqual(list(Path(self.temp.name).glob(".stock-download-*.part")), [])

    def test_download_rejects_private_targets_without_overwriting_existing_asset(self):
        with self.assertRaises(ValueError):
            stock_worker._download("http://127.0.0.1/private.mp4", str(self.dest))
        self.assertEqual(self.dest.read_bytes(), b"last-good-asset")

    def test_download_rejects_declared_size_above_limit(self):
        response = FakeResponse(b"x" * 1024, {"Content-Length": "4097"})
        with patch("engine.fetch._safe_urlopen", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "melampaui batas"):
                stock_worker._download("https://cdn.example.org/asset.mp4", str(self.dest), max_bytes=4096)
        self.assertEqual(self.dest.read_bytes(), b"last-good-asset")
        self.assertEqual(list(Path(self.temp.name).glob(".stock-download-*.part")), [])

    def test_download_enforces_streamed_size_even_without_content_length(self):
        response = FakeResponse(b"x" * 4097)
        with patch("engine.fetch._safe_urlopen", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "melampaui batas"):
                stock_worker._download("https://cdn.example.org/asset.mp4", str(self.dest), max_bytes=4096)
        self.assertEqual(self.dest.read_bytes(), b"last-good-asset")
        self.assertEqual(list(Path(self.temp.name).glob(".stock-download-*.part")), [])

    def test_short_download_is_rejected_and_previous_asset_is_preserved(self):
        response = FakeResponse(b"too short")
        with patch("engine.fetch._safe_urlopen", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "terlalu kecil"):
                stock_worker._download("https://cdn.example.org/asset.mp4", str(self.dest))
        self.assertEqual(self.dest.read_bytes(), b"last-good-asset")


if __name__ == "__main__":
    unittest.main()
