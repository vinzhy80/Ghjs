import subprocess
import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


class AndroidSslImportIsolationTests(unittest.TestCase):
    def test_media_fetcher_ytdlp_stack_does_not_import_ssl_or_engine_fetch(self):
        script = (
            "import sys; "
            "import engine.media_fetcher; "
            "from engine.egress_proxy import PublicEgressProxy; "
            "print('SSL_MODULE_LOADED=' + str('ssl' in sys.modules)); "
            "print('ENGINE_FETCH_MODULE_LOADED=' + str('engine.fetch' in sys.modules))"
        )
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(
            0,
            result.returncode,
            msg=f"Clean import failed: stdout={result.stdout}; stderr={result.stderr}",
        )
        self.assertIn("SSL_MODULE_LOADED=False", result.stdout)
        self.assertIn("ENGINE_FETCH_MODULE_LOADED=False", result.stdout)


if __name__ == "__main__":
    unittest.main()
