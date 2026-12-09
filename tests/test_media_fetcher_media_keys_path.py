import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from engine import media_fetcher


class StockMediaKeyPathTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.content_root = self.home / "ContentStudio"
        self.canonical = self.content_root / ".cache" / "media_keys.json"
        self.legacy = self.home / ".cache" / "media_keys.json"

    def _write_keys(self, path, pexels="pexels-test", pixabay="pixabay-test"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"pexelsKey": pexels, "pixabayKey": pixabay}),
            encoding="utf-8",
        )

    def test_explicit_bridge_path_is_used_and_wins_over_legacy_file(self):
        self._write_keys(self.canonical, "bridge-pexels", "bridge-pixabay")
        self._write_keys(self.legacy, "legacy-pexels", "legacy-pixabay")
        with patch.dict(os.environ, {
            "HOME": str(self.home),
            "CONTENTSTUDIO_ROOT": str(self.content_root),
            "CONTENTSTUDIO_MEDIA_KEYS_FILE": str(self.canonical),
        }, clear=False):
            self.assertEqual(
                media_fetcher._stock_media_keys_path(),
                self.canonical,
            )
            self.assertEqual(
                media_fetcher._load_stock_keys(),
                ("bridge-pexels", "bridge-pixabay"),
            )

    def test_contentstudio_canonical_file_is_preferred_without_explicit_path(self):
        self._write_keys(self.canonical, "canonical-pexels", "canonical-pixabay")
        self._write_keys(self.legacy, "legacy-pexels", "legacy-pixabay")
        with patch.dict(os.environ, {
            "HOME": str(self.home),
            "CONTENTSTUDIO_ROOT": str(self.content_root),
        }, clear=False):
            os.environ.pop("CONTENTSTUDIO_MEDIA_KEYS_FILE", None)
            self.assertEqual(
                media_fetcher._load_stock_keys(),
                ("canonical-pexels", "canonical-pixabay"),
            )

    def test_legacy_user_key_file_remains_a_fallback(self):
        self._write_keys(self.legacy, "legacy-pexels", "legacy-pixabay")
        with patch.dict(os.environ, {
            "HOME": str(self.home),
            "CONTENTSTUDIO_ROOT": str(self.content_root),
        }, clear=False):
            os.environ.pop("CONTENTSTUDIO_MEDIA_KEYS_FILE", None)
            self.assertEqual(
                media_fetcher._stock_media_keys_path(),
                self.legacy,
            )
            self.assertEqual(
                media_fetcher._load_stock_keys(),
                ("legacy-pexels", "legacy-pixabay"),
            )

    def test_explicit_missing_canonical_file_falls_back_to_legacy_key_file(self):
        self._write_keys(self.legacy, "legacy-after-upgrade", "legacy-pixabay")
        with patch.dict(os.environ, {
            "HOME": str(self.home),
            "CONTENTSTUDIO_ROOT": str(self.content_root),
            "CONTENTSTUDIO_MEDIA_KEYS_FILE": str(self.canonical),
        }, clear=False):
            self.assertEqual(
                media_fetcher._stock_media_keys_path(),
                self.legacy,
            )
            self.assertEqual(
                media_fetcher._load_stock_keys(),
                ("legacy-after-upgrade", "legacy-pixabay"),
            )

    def test_missing_malformed_and_non_object_key_files_fail_closed(self):
        with patch.dict(os.environ, {
            "HOME": str(self.home),
            "CONTENTSTUDIO_MEDIA_KEYS_FILE": str(self.canonical),
        }, clear=False):
            self.assertEqual(media_fetcher._load_stock_keys(), (None, None))
            self.canonical.parent.mkdir(parents=True, exist_ok=True)
            self.canonical.write_text("{broken", encoding="utf-8")
            self.assertEqual(media_fetcher._load_stock_keys(), (None, None))
            self.canonical.write_text('["not", "an", "object"]', encoding="utf-8")
            self.assertEqual(media_fetcher._load_stock_keys(), (None, None))

    def test_cli_and_in_process_search_use_the_same_stock_key_loader(self):
        expected = [{"id": "photo-1", "provider": "pexels", "type": "photo"}]
        with patch.object(media_fetcher, "_load_stock_keys", return_value=("cli-pexels", None)) as loader:
            with patch.object(media_fetcher, "_search_pexels", return_value=expected) as search:
                output = io.StringIO()
                with redirect_stdout(output):
                    media_fetcher.search([
                        "--query", "cinematic forest",
                        "--source", "pexels",
                        "--type", "photo",
                    ])
                self.assertEqual(json.loads(output.getvalue()), expected)
                loader.assert_called_once()
                search.assert_called_once_with("cinematic forest", 8, "cli-pexels")


if __name__ == "__main__":
    unittest.main()
