import os
import tempfile
import urllib.error
import unittest
from unittest.mock import patch

from engine.assets.stock_worker import _download


class FakeResponse:
    def __init__(self, body=b"x" * 2048, content_length=None):
        self.body = body
        self.offset = 0
        self.content_length = str(content_length if content_length is not None else len(body))

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return None

    def getheader(self, name, default=None):
        return self.content_length if name.lower() == "content-length" else default

    def read(self, amount=None):
        if self.offset >= len(self.body):
            return b""
        size = amount or len(self.body)
        chunk = self.body[self.offset:self.offset + size]
        self.offset += len(chunk)
        return chunk


class StockMediaDownloadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.target = os.path.join(self.temp.name, "media.mp4")

    def test_download_streams_and_atomically_writes_media(self):
        body = b"m" * 4096
        response = FakeResponse(body)
        with patch("engine.assets.stock_worker.validate_public_url") as validate, patch(
            "engine.assets.stock_worker.open_request", return_value=response
        ):
            _download("https://media.example/file.mp4", self.target)
        validate.assert_called_once_with(
            "https://media.example/file.mp4", allowed_schemes=("https",)
        )
        with open(self.target, "rb") as stream:
            self.assertEqual(stream.read(), body)
        self.assertEqual(
            [name for name in os.listdir(self.temp.name) if name.endswith(".part")],
            [],
        )

    def test_download_rejects_declared_oversized_file_and_cleans_temp(self):
        response = FakeResponse(b"small", content_length=300 * 1024 * 1024)
        with patch("engine.assets.stock_worker.validate_public_url"), patch(
            "engine.assets.stock_worker.open_request", return_value=response
        ):
            with self.assertRaises(urllib.error.URLError):
                _download("https://media.example/large.mp4", self.target)
        self.assertFalse(os.path.exists(self.target))
        self.assertEqual(os.listdir(self.temp.name), [])


if __name__ == "__main__":
    unittest.main()
