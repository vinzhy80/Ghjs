import unittest
from pathlib import Path


class AndroidRuntimeSurfaceTests(unittest.TestCase):
    def test_unused_open_proxy_is_not_shipped_or_started(self):
        proxy_asset = Path("android/app/src/main/assets/proxy.js")
        runtime = Path(
            "android/app/src/main/java/com/contentstudio/app/runtime/LinuxRuntimeManager.kt"
        ).read_text(encoding="utf-8")
        self.assertFalse(proxy_asset.exists())
        self.assertNotIn("proxyProcess", runtime)
        self.assertNotIn("PROXY_PORT", runtime)
        self.assertNotIn('copyAssetToHome(context, "proxy.js"', runtime)
        self.assertNotIn('ProcessBuilder(nodeBin, "${paths.homeDir}/proxy.js")', runtime)


if __name__ == "__main__":
    unittest.main()
