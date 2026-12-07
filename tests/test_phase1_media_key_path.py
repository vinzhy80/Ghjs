import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import media_fetcher


class MediaKeyPathContractTests(unittest.TestCase):
    def test_python_reads_keys_from_bridge_shared_private_path(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {"HOME": home}):
            cache = Path(home) / "ContentStudio" / ".cache"
            cache.mkdir(parents=True)
            (cache / "media_keys.json").write_text(
                json.dumps({"pexelsKey": "pexels-test", "pixabayKey": "pixabay-test"}),
                encoding="utf-8",
            )
            self.assertEqual(media_fetcher._load_stock_keys(), ("pexels-test", "pixabay-test"))
            self.assertEqual(media_fetcher._ensure_cache_bin(), cache / "bin")


if __name__ == "__main__":
    unittest.main()
