import contextlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import media_fetcher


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


if __name__ == "__main__":
    unittest.main()
