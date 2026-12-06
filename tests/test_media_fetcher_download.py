import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import media_fetcher as mf


class MediaDownloadIntegrationTests(unittest.TestCase):
    def _run_download(self, root, args, create_file=True):
        old_cwd = os.getcwd()
        os.chdir(root)
        try:
            cache = Path(root) / "cache"
            cache.mkdir(exist_ok=True)
            ytdlp = cache / "yt-dlp"
            ytdlp.write_text("fake", encoding="utf-8")
            def fake_run(command, **kwargs):
                if create_file:
                    output_template = Path(command[command.index("-o") + 1])
                    output = Path(str(output_template).replace("%(title)s", "wildlife").replace("%(id)s", "testid").replace("%(ext)s", "mp4"))
                    output.parent.mkdir(parents=True, exist_ok=True)
                    if not output.exists():
                        output.write_bytes(b"valid-media-placeholder")
                return None
            stdout = io.StringIO()
            with patch.object(mf, "_ensure_cache_bin", return_value=cache), \
                 patch.object(mf.subprocess, "run", side_effect=fake_run), \
                 patch.object(mf, "run_qa", return_value={"passed": True}), \
                 contextlib.redirect_stdout(stdout):
                mf.download(args)
            return json.loads(stdout.getvalue())
        finally:
            os.chdir(old_cwd)

    def test_download_reports_new_file_and_copies_to_workspace(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / "workspaces" / "demo").mkdir(parents=True)
            result = self._run_download(root, ["--url", "https://example.com/video", "--project", "demo"])
            self.assertEqual(result["status"], "ok")
            self.assertTrue(result["file"])
            self.assertTrue(result["projectFile"])
            self.assertTrue(Path(result["projectFile"]).is_file())

    def test_download_isolated_from_existing_files_and_does_not_overwrite_them(self):
        with tempfile.TemporaryDirectory() as root:
            media_dir = Path(root) / "library" / "media"
            media_dir.mkdir(parents=True)
            existing = media_dir / "wildlife_testid.mp4"
            existing.write_bytes(b"old-media")

            result = self._run_download(root, ["--url", "https://example.com/video"])

            self.assertEqual(result["status"], "ok")
            self.assertEqual(existing.read_bytes(), b"old-media")
            downloaded = Path(root) / result["file"]
            self.assertTrue(downloaded.is_file())
            self.assertNotEqual(downloaded.resolve(), existing.resolve())
            staging = Path(root) / "library" / ".downloads"
            self.assertEqual(list(staging.iterdir()), [])


    def test_failed_library_publish_cleans_job_staging_directory(self):
        with tempfile.TemporaryDirectory() as root:
            library = Path(root) / "library"
            library.mkdir()
            outside = Path(root) / "outside"
            outside.mkdir()
            (library / "video").symlink_to(outside, target_is_directory=True)

            with self.assertRaisesRegex(RuntimeError, "tidak boleh berupa symlink"):
                self._run_download(root, ["--url", "https://example.com/video"])

            staging = library / ".downloads"
            self.assertEqual(list(staging.iterdir()), [])
            self.assertEqual(list(outside.iterdir()), [])

    def test_download_rejects_unsafe_filename_before_running_ytdlp(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                self._run_download(root, ["--url", "https://example.com/video", "--filename", "../escape.mp4"])


if __name__ == "__main__":
    unittest.main()
