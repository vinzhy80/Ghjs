import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from engine import fetch


class DownloadMediaTests(unittest.TestCase):
    def test_cli_fallback_initializes_ffmpeg_and_returns_only_new_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            old_file = out_dir / "older.mp4"
            old_file.write_bytes(b"old media")

            def fake_run(command, **kwargs):
                output_pattern = command[command.index("-o") + 1]
                output_path = output_pattern.replace("%(ext)s", "mp4").replace("%(title)s", "new")
                Path(output_path).write_bytes(b"new media")
                return SimpleNamespace(returncode=0, stdout="", stderr="")

            with (
                patch.object(fetch, "HAS_YT_DLP", False),
                patch.object(fetch, "resolve_path", side_effect=lambda value: value),
                patch.object(fetch, "resolve_url", side_effect=lambda value, **kwargs: value),
                patch.object(fetch, "check_storage", return_value=True),
                patch.object(fetch, "get_ffmpeg_bin", return_value="/runtime/bin/ffmpeg"),
                patch.object(fetch.subprocess, "run", side_effect=fake_run) as run,
            ):
                result = fetch.download_media(
                    "https://www.youtube.com/watch?v=example",
                    str(out_dir),
                    name_prefix="fresh_clip",
                )

            result_path = Path(result["file_path"])
            self.assertEqual(result["status"], "ok")
            self.assertTrue(result_path.is_file())
            self.assertEqual(result_path.read_bytes(), b"new media")
            self.assertNotEqual(result_path, old_file)
            self.assertTrue(old_file.is_file())
            command = run.call_args.args[0]
            self.assertIn("--socket-timeout", command)
            self.assertIn("--max-filesize", command)
            self.assertIn("--no-playlist", command)
            self.assertIn("/runtime/bin/ffmpeg", command)

    def test_cli_fallback_reports_missing_binary_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch.object(fetch, "HAS_YT_DLP", False),
                patch.object(fetch, "resolve_path", side_effect=lambda value: value),
                patch.object(fetch, "resolve_url", side_effect=lambda value, **kwargs: value),
                patch.object(fetch, "check_storage", return_value=True),
                patch.object(fetch, "get_ffmpeg_bin", return_value="/runtime/bin/ffmpeg"),
                patch.object(fetch.subprocess, "run", side_effect=FileNotFoundError("yt-dlp")),
            ):
                with self.assertRaisesRegex(RuntimeError, "Binary yt-dlp tidak dapat dijalankan"):
                    fetch.download_media(
                        "https://www.youtube.com/watch?v=example",
                        tmp,
                        name_prefix="missing",
                    )

    def test_cli_success_without_a_new_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch.object(fetch, "HAS_YT_DLP", False),
                patch.object(fetch, "resolve_path", side_effect=lambda value: value),
                patch.object(fetch, "resolve_url", side_effect=lambda value, **kwargs: value),
                patch.object(fetch, "check_storage", return_value=True),
                patch.object(fetch, "get_ffmpeg_bin", return_value="/runtime/bin/ffmpeg"),
                patch.object(
                    fetch.subprocess,
                    "run",
                    return_value=SimpleNamespace(returncode=0, stdout="", stderr=""),
                ),
            ):
                with self.assertRaisesRegex(FileNotFoundError, "tidak menghasilkan file baru"):
                    fetch.download_media(
                        "https://www.youtube.com/watch?v=example",
                        tmp,
                        name_prefix="empty",
                    )


if __name__ == "__main__":
    unittest.main()
