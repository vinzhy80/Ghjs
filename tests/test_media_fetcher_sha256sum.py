import tempfile
import unittest
from pathlib import Path

from engine.media_fetcher import _sha256_file


class MediaFetcherSha256Tests(unittest.TestCase):
    def test_sha256_file_uses_system_digest_and_returns_lowercase_hex(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "payload.bin"
            path.write_bytes(b"ContentStudio yt-dlp integrity check")
            self.assertEqual(
                _sha256_file(path),
                "b09f0d229a0123dd8b04564a1b5cb0e3a8735021199541901d88722f7b4c1da2",
            )


if __name__ == "__main__":
    unittest.main()
