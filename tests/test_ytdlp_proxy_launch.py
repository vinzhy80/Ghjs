import contextlib
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import media_fetcher


class FakeProxy:
    proxy_url = "http://127.0.0.1:48123"

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class YtDlpProxyLaunchTests(unittest.TestCase):
    def test_download_forces_child_and_external_downloader_through_loopback_proxy(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            binary_dir = root / "bin"
            binary_dir.mkdir()
            fake = binary_dir / "yt-dlp"
            capture = root / "captured.txt"
            args_capture = root / "captured-args.txt"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import os, pathlib, sys\n"
                "capture = pathlib.Path(os.environ['PROXY_CAPTURE_PATH'])\n"
                "capture.write_text('|'.join([os.environ.get(k, '') for k in "
                "('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','http_proxy','https_proxy','all_proxy','NO_PROXY','no_proxy')]))\n"
                "args = sys.argv[1:]\n"
                "pathlib.Path(os.environ['PROXY_ARGS_CAPTURE_PATH']).write_text('\\n'.join(args))\n"
                "url = args[args.index('--no-playlist') - 1]\n"
                "output = pathlib.Path(args[args.index('-o') + 1])\n"
                "output = pathlib.Path(str(output).replace('%(title)s','proxy-test').replace('%(ext)s','mp4'))\n"
                "output.write_bytes(b'x' * 2048)\n"
            )
            fake.chmod(0o755)
            work = root / "work"
            (work / "library" / "media").mkdir(parents=True)
            previous = os.getcwd()
            keys = ("HTTP_PROXY","HTTPS_PROXY","ALL_PROXY","http_proxy","https_proxy","all_proxy","NO_PROXY","no_proxy","PROXY_CAPTURE_PATH","PROXY_ARGS_CAPTURE_PATH")
            old_env = {key: os.environ.get(key) for key in keys}
            os.environ.update({
                "HTTP_PROXY":"http://attacker.invalid:8888",
                "HTTPS_PROXY":"http://attacker.invalid:8888",
                "ALL_PROXY":"http://attacker.invalid:8888",
                "http_proxy":"http://attacker.invalid:8888",
                "https_proxy":"http://attacker.invalid:8888",
                "all_proxy":"http://attacker.invalid:8888",
                "NO_PROXY":"*",
                "no_proxy":"*",
                "PROXY_CAPTURE_PATH":str(capture),
                "PROXY_ARGS_CAPTURE_PATH":str(args_capture),
            })
            try:
                os.chdir(work)
                with patch.object(media_fetcher, "_ensure_cache_bin", return_value=binary_dir), \
                     patch.object(media_fetcher, "_ytdlp_cookie_args", return_value=["--cookies", "/private/home/.config/contentstudio/yt-dlp-cookies.txt"]), \
                     patch.object(media_fetcher, "run_qa", return_value={"passed": True, "issues": []}), \
                     patch.object(media_fetcher, "_log_step"), \
                     open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
                    media_fetcher.download(["--url", "https://93.184.216.34/video"])
            finally:
                os.chdir(previous)
                for key, value in old_env.items():
                    if value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = value
            values = capture.read_text().split('|')
            self.assertEqual(len(values), 8)
            self.assertTrue(values[0].startswith("http://127.0.0.1:"))
            self.assertEqual(values[0], values[1])
            self.assertEqual(values[0], values[2])
            self.assertEqual(values[0], values[3])
            self.assertEqual(values[0], values[4])
            self.assertEqual(values[0], values[5])
            self.assertEqual(values[6:], ["", ""])
            args = args_capture.read_text().splitlines()
            self.assertIn("--ignore-config", args)
            self.assertEqual(args[args.index("--cookies") + 1], "/private/home/.config/contentstudio/yt-dlp-cookies.txt")
            self.assertNotIn("--extractor-args", args)
            self.assertIn("--hls-prefer-native", args)
            self.assertIn("--format", args)
            safe_format = args[args.index("--format") + 1]
            self.assertIn("https?", safe_format)
            self.assertIn("http_dash_segments", safe_format)
            self.assertIn("m3u8_native", safe_format)
            self.assertNotIn("rtmp", safe_format)
            self.assertNotIn("rtsp", safe_format)
            self.assertNotIn("ftp", safe_format)
            self.assertEqual(args[args.index("--proxy") + 1], values[0])
            self.assertEqual(args[args.index("--no-playlist") - 1], "https://93.184.216.34/video")
            self.assertEqual(len(list((work / "library" / "media").glob("download-*.mp4"))), 1)


    def test_search_forces_yt_dlp_child_through_loopback_proxy_and_ignores_user_config(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            binary_dir = root / "bin"
            binary_dir.mkdir()
            fake = binary_dir / "yt-dlp"
            capture = root / "search-proxy-env.txt"
            args_capture = root / "search-args.txt"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import json, os, pathlib, sys\n"
                "pathlib.Path(os.environ['SEARCH_PROXY_CAPTURE']).write_text('|'.join([os.environ.get(k, '') for k in "
                "('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','http_proxy','https_proxy','all_proxy','NO_PROXY','no_proxy')]))\n"
                "pathlib.Path(os.environ['SEARCH_ARGS_CAPTURE']).write_text('\\n'.join(sys.argv[1:]))\n"
                "print(json.dumps({'id':'abcdefghijk','title':'Sintel QA','thumbnail':'https://i.ytimg.com/qa.jpg','duration':12,'uploader':'QA'}))\n"
            )
            fake.chmod(0o755)
            keys = (
                "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY",
                "http_proxy", "https_proxy", "all_proxy",
                "NO_PROXY", "no_proxy",
                "SEARCH_PROXY_CAPTURE", "SEARCH_ARGS_CAPTURE",
            )
            old_env = {key: os.environ.get(key) for key in keys}
            os.environ.update({
                "HTTP_PROXY": "http://attacker.invalid:8888",
                "HTTPS_PROXY": "http://attacker.invalid:8888",
                "ALL_PROXY": "http://attacker.invalid:8888",
                "http_proxy": "http://attacker.invalid:8888",
                "https_proxy": "http://attacker.invalid:8888",
                "all_proxy": "http://attacker.invalid:8888",
                "NO_PROXY": "*",
                "no_proxy": "*",
                "SEARCH_PROXY_CAPTURE": str(capture),
                "SEARCH_ARGS_CAPTURE": str(args_capture),
            })
            try:
                with patch.object(media_fetcher, "_ensure_cache_bin", return_value=binary_dir), \
                     patch.object(media_fetcher, "_ytdlp_cookie_args", return_value=[]), \
                     patch.object(media_fetcher, "_log_step"):
                    results = media_fetcher._search_ytdlp("Sintel QA", 1)
            finally:
                for key, value in old_env.items():
                    if value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = value

            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["provider"], "yt-dlp")
            self.assertEqual(results[0]["downloadUrl"], "https://www.youtube.com/watch?v=abcdefghijk")
            values = capture.read_text().split("|")
            self.assertEqual(len(values), 8)
            self.assertTrue(values[0].startswith("http://127.0.0.1:"))
            self.assertEqual(values[:6], [values[0]] * 6)
            self.assertEqual(values[6:], ["", ""])
            args = args_capture.read_text().splitlines()
            self.assertIn("--ignore-config", args)
            self.assertNotIn("--extractor-args", args)
            self.assertNotIn("--cookies", args)
            self.assertIn("--proxy", args)
            self.assertEqual(args[args.index("--proxy") + 1], values[0])
            self.assertIn("--socket-timeout", args)
            self.assertIn("--extractor-retries", args)
            self.assertIn("ytsearch1:Sintel QA", args)



    def test_search_retries_mweb_after_default_client_bot_challenge(self):
        with tempfile.TemporaryDirectory() as temp:
            binary_dir = Path(temp) / "bin"
            binary_dir.mkdir()
            fake = binary_dir / "yt-dlp"
            fake.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            fake.chmod(0o755)

            calls = []
            payload = {
                "id": "abcdefghijk",
                "title": "Sintel QA",
                "thumbnail": "https://i.ytimg.com/qa.jpg",
                "duration": 12,
                "uploader": "QA",
            }

            def fake_run(args, **kwargs):
                calls.append((list(args), dict(kwargs)))
                if len(calls) == 1:
                    return subprocess.CompletedProcess(
                        args,
                        1,
                        stdout="",
                        stderr="ERROR: [youtube] Sign in to confirm you're not a bot",
                    )
                return subprocess.CompletedProcess(
                    args,
                    0,
                    stdout=json.dumps(payload) + "\n",
                    stderr="",
                )

            with patch.object(media_fetcher, "_ensure_cache_bin", return_value=binary_dir), \
                 patch.object(media_fetcher, "_ytdlp_cookie_args", return_value=[]), \
                 patch.object(media_fetcher, "PublicEgressProxy", return_value=FakeProxy()), \
                 patch.object(media_fetcher, "subprocess") as subprocess_mock, \
                 patch.object(media_fetcher, "_log_step"):
                subprocess_mock.run.side_effect = fake_run
                results = media_fetcher._search_ytdlp("Sintel QA", 1)

            self.assertEqual([row["id"] for row in results], ["abcdefghijk"])
            self.assertEqual(len(calls), 2)
            first_args, first_kwargs = calls[0]
            second_args, second_kwargs = calls[1]
            self.assertNotIn("--extractor-args", first_args)
            self.assertEqual(
                second_args[second_args.index("--extractor-args") + 1],
                "youtube:player_client=mweb",
            )
            self.assertTrue(first_args[first_args.index("--proxy") + 1].startswith("http://127.0.0.1:"))
            self.assertEqual(first_kwargs["env"]["NO_PROXY"], "")
            self.assertEqual(second_kwargs["env"]["NO_PROXY"], "")
            self.assertEqual(second_kwargs["env"]["HTTP_PROXY"], "http://127.0.0.1:48123")

    def test_download_retries_mweb_after_youtube_bot_challenge_and_publishes_qa_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            binary_dir = root / "bin"
            binary_dir.mkdir()
            fake = binary_dir / "yt-dlp"
            fake.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            fake.chmod(0o755)
            work = root / "work"
            (work / "library" / "media").mkdir(parents=True)

            calls = []

            def fake_run(args, **kwargs):
                calls.append((list(args), dict(kwargs)))
                if len(calls) == 1:
                    raise subprocess.CalledProcessError(
                        1,
                        args,
                        stderr="ERROR: [youtube] Sign in to confirm you're not a bot",
                    )
                output = Path(
                    args[args.index("-o") + 1]
                    .replace("%(title)s", "sintel")
                    .replace("%(ext)s", "mp4")
                )
                output.write_bytes(b"valid-media" * 500)
                return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

            previous = os.getcwd()
            try:
                os.chdir(work)
                with patch.object(media_fetcher, "_ensure_cache_bin", return_value=binary_dir), \
                     patch.object(media_fetcher, "_ytdlp_cookie_args", return_value=[]), \
                     patch.object(media_fetcher, "PublicEgressProxy", return_value=FakeProxy()), \
                     patch.object(media_fetcher.subprocess, "run", side_effect=fake_run), \
                     patch.object(media_fetcher, "run_qa", return_value={"passed": True, "issues": []}), \
                     patch.object(media_fetcher, "_log_step"), \
                     contextlib.redirect_stdout(open(os.devnull, "w")):
                    media_fetcher.download(["--url", "https://www.youtube.com/watch?v=abcdefghijk"])
            finally:
                os.chdir(previous)

            self.assertEqual(len(calls), 2)
            self.assertNotIn("--extractor-args", calls[0][0])
            self.assertEqual(
                calls[1][0][calls[1][0].index("--extractor-args") + 1],
                "youtube:player_client=mweb",
            )
            published = list((work / "library" / "media").glob("download-*.mp4"))
            self.assertEqual(len(published), 1)
            self.assertGreater(published[0].stat().st_size, 0)

    def test_non_youtube_download_does_not_try_youtube_client_fallbacks(self):
        self.assertFalse(media_fetcher._is_youtube_url("https://media.w3.org/2010/05/sintel/trailer.mp4"))
        self.assertTrue(media_fetcher._is_youtube_url("https://youtu.be/abcdefghijk"))
        self.assertTrue(media_fetcher._is_youtube_url("https://www.youtube.com/watch?v=abcdefghijk"))

    def test_ytdlp_uses_current_defaults_then_supported_public_fallbacks(self):
        self.assertEqual(
            media_fetcher._ytdlp_player_client_attempts([]),
            [
                ("default", []),
                ("mweb", ["--extractor-args", "youtube:player_client=mweb"]),
                ("ios_producer", ["--extractor-args", "youtube:player_client=ios_producer"]),
            ],
        )

    def test_ytdlp_keeps_authenticated_cookie_client_selection_under_yt_dlp_control(self):
        self.assertEqual(
            media_fetcher._ytdlp_player_client_attempts(
                ["--cookies", "/private/home/.config/contentstudio/yt-dlp-cookies.txt"]
            ),
            [("default", [])],
        )

if __name__ == "__main__":
    unittest.main()
