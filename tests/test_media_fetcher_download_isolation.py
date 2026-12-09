import contextlib
import io
import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from engine import media_fetcher


class MediaDownloadIsolationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.ytdlp = self.bin / "yt-dlp"
        self.ytdlp.write_text(
            "#!/usr/bin/env python3\n"
            "import pathlib, sys\n"
            "args=sys.argv[1:]\n"
            "url=args[args.index('--no-playlist')-1]\n"
            "if url.endswith('/no-file'): sys.exit(0)\n"
            "out=pathlib.Path(args[args.index('-o')+1])\n"
            "name=url.replace(':','_')\n"
            "out=pathlib.Path(str(out).replace('%(title)s',name).replace('%(ext)s','mp4'))\n"
            "out.parent.mkdir(parents=True,exist_ok=True)\n"
            "out.write_bytes(('artifact:'+url).encode())\n"
        )
        self.ytdlp.chmod(0o755)
        self.work = self.root / "work"
        self.work.mkdir()
        (self.work / "library" / "media").mkdir(parents=True)

    def test_project_copy_skips_missing_workspace_root_but_rejects_symlink_root(self):
        previous = os.getcwd()
        isolated = self.root / "isolated"
        isolated.mkdir()
        os.chdir(isolated)
        try:
            self.assertIsNone(media_fetcher._resolve_download_project_dir("not-created"))
            outside = self.root / "outside-workspaces"
            outside.mkdir()
            (isolated / "workspaces").symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "Root workspace"):
                media_fetcher._resolve_download_project_dir("project")
        finally:
            os.chdir(previous)

    def test_download_with_missing_requested_project_fails_before_yt_dlp(self):
        previous = os.getcwd()
        try:
            for name, create_root in (("missing-root", False), ("missing-project", True)):
                with self.subTest(name=name):
                    isolated = self.root / name
                    isolated.mkdir()
                    (isolated / "library" / "media").mkdir(parents=True)
                    if create_root:
                        (isolated / "workspaces").mkdir()
                    os.chdir(isolated)
                    with patch.object(
                        media_fetcher,
                        "_ensure_cache_bin",
                        side_effect=AssertionError("yt-dlp setup must not run for a missing project"),
                    ):
                        with self.assertRaisesRegex(ValueError, "Workspace project.*tidak ditemukan"):
                            media_fetcher.download([
                                "--url", "https://93.184.216.34/project-video",
                                "--project", "missing",
                            ])
                    self.assertEqual(list((isolated / "library" / "media").glob("download-*")), [])
        finally:
            os.chdir(previous)

    def test_project_removed_during_download_does_not_return_success(self):
        workspace = self.work / "workspaces" / "demo"
        workspace.mkdir(parents=True)
        previous = os.getcwd()
        os.chdir(self.work)
        output = io.StringIO()
        try:
            with patch.object(media_fetcher, "_ensure_cache_bin", return_value=self.bin), \
                 patch.object(media_fetcher, "_resolve_download_project_dir", side_effect=[workspace, None]), \
                 patch.object(media_fetcher, "run_qa", return_value={"ok": True, "passed": True, "issues": []}), \
                 patch.object(media_fetcher, "_log_step"), \
                 contextlib.redirect_stdout(output):
                with self.assertRaisesRegex(RuntimeError, "tidak tersedia lagi"):
                    media_fetcher.download([
                        "--url", "https://93.184.216.34/project-video",
                        "--project", "demo",
                    ])
        finally:
            os.chdir(previous)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(len(list((self.work / "library" / "media").glob("download-*"))), 1)

    def test_project_copy_rejects_traversal_and_symlinked_workspace_or_media_folder(self):
        previous = os.getcwd()
        os.chdir(self.work)
        try:
            for invalid_name in ("../outside", r"..\\outside", r"demo\\..\\outside"):
                with self.subTest(invalid_name=invalid_name):
                    with self.assertRaisesRegex(ValueError, "Nama project"):
                        media_fetcher._resolve_download_project_dir(invalid_name)

            outside = self.root / "outside-project"
            outside.mkdir()
            (self.work / "workspaces").mkdir()
            (self.work / "workspaces" / "linked").symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symlink"):
                media_fetcher._resolve_download_project_dir("linked")

            workspace = self.work / "workspaces" / "normal"
            workspace.mkdir()
            external_assets = self.root / "external-assets"
            external_assets.mkdir()
            (workspace / "assets").symlink_to(external_assets, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "direktori lokal"):
                media_fetcher._ensure_project_media_dir(workspace, "assets")
            self.assertEqual(list(external_assets.iterdir()), [])
        finally:
            os.chdir(previous)

    def invoke(self, url):
        with patch.object(media_fetcher, "_ensure_cache_bin", return_value=self.bin):
            media_fetcher.download(["--url", url])

    def test_success_creates_a_new_unique_artifact(self):
        old = self.work / "library" / "media" / "old.mp4"
        old.write_bytes(b"old artifact")
        with patch.object(media_fetcher.os, "chdir", wraps=os.chdir):
            previous = os.getcwd()
            os.chdir(self.work)
            try:
                with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), \
                     patch.object(media_fetcher, "run_qa", return_value={"ok": True, "passed": True, "issues": []}):
                    self.invoke("https://93.184.216.34/video-one")
            finally:
                os.chdir(previous)
        files = list((self.work / "library" / "media").glob("download-*.mp4"))
        self.assertEqual(len(files), 1)
        self.assertEqual(files[0].read_bytes(), b"artifact:https://93.184.216.34/video-one")
        self.assertEqual(old.read_bytes(), b"old artifact")

    def test_project_copy_reports_success_and_returns_the_saved_workspace_file(self):
        workspace = self.work / "workspaces" / "demo"
        workspace.mkdir(parents=True)
        previous = os.getcwd()
        os.chdir(self.work)
        output = io.StringIO()
        try:
            with patch.object(media_fetcher, "_ensure_cache_bin", return_value=self.bin), \
                 patch.object(media_fetcher, "run_qa", return_value={"ok": True, "passed": True, "issues": []}), \
                 patch.object(media_fetcher, "_log_step"), \
                 contextlib.redirect_stdout(output):
                media_fetcher.download([
                    "--url", "https://93.184.216.34/project-video",
                    "--project", "demo",
                ])
        finally:
            os.chdir(previous)

        result = json.loads(output.getvalue())
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["project"], "demo")
        self.assertTrue(result["projectFile"])
        project_file = Path(result["projectFile"])
        if not project_file.is_absolute():
            project_file = self.work / project_file
        self.assertEqual(project_file.parent, workspace / "assets")
        self.assertTrue(project_file.is_file())
        self.assertEqual(
            project_file.read_bytes(),
            b"artifact:https://93.184.216.34/project-video",
        )


    def test_zero_exit_without_new_file_does_not_select_stale_media(self):
        old = self.work / "library" / "media" / "old.mp4"
        old.write_bytes(b"old artifact")
        previous = os.getcwd()
        os.chdir(self.work)
        try:
            with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), \
                 patch.object(media_fetcher, "run_qa", return_value={"ok": True, "passed": True, "issues": []}):
                with self.assertRaisesRegex(RuntimeError, "tepat satu file media"):
                    self.invoke("https://93.184.216.34/no-file")
        finally:
            os.chdir(previous)
        self.assertEqual(old.read_bytes(), b"old artifact")
        self.assertEqual(list((self.work / "library" / "media").glob("download-*")), [])

    def test_parallel_downloads_publish_their_own_artifacts(self):
        previous = os.getcwd()
        os.chdir(self.work)
        try:
            with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), \
                 patch.object(media_fetcher, "run_qa", return_value={"ok": True, "passed": True, "issues": []}):
                with ThreadPoolExecutor(max_workers=2) as pool:
                    list(pool.map(self.invoke, ["https://93.184.216.34/parallel-a", "https://93.184.216.34/parallel-b"]))
        finally:
            os.chdir(previous)
        files = list((self.work / "library" / "media").glob("download-*.mp4"))
        self.assertEqual(len(files), 2)
        contents = {item.read_bytes() for item in files}
        self.assertEqual(contents, {b"artifact:https://93.184.216.34/parallel-a", b"artifact:https://93.184.216.34/parallel-b"})


if __name__ == "__main__":
    unittest.main()
