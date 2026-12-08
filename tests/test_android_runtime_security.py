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

    def test_bridge_health_requires_explicit_success_status(self):
        repository = Path(
            "android/app/src/main/java/com/contentstudio/app/runtime/StudioRepository.kt"
        ).read_text(encoding="utf-8")
        self.assertIn('val bridgeReady = health?.optString("status") == "ok"', repository)
        self.assertIn("serverRunning = running && bridgeReady", repository)
        self.assertNotIn(
            'bridgeReady = health?.optString("status") == "ok" || health != null',
            repository,
        )

    def test_failed_provider_selection_does_not_update_chat_or_model_state(self):
        repository = Path(
            "android/app/src/main/java/com/contentstudio/app/runtime/StudioRepository.kt"
        ).read_text(encoding="utf-8")
        start = repository.index("suspend fun setActiveModel")
        end = repository.index("/** Tes koneksi nyata provider API", start)
        method = repository[start:end]
        self.assertIn("if (res.isOk) {", method)
        self.assertLess(
            method.index("if (res.isOk) {"),
            method.index("ChatController.setHubSelection"),
        )
        self.assertIn(
            'val ok = test.isOk && test.body.optBoolean("ok", false)',
            repository,
        )


if __name__ == "__main__":
    unittest.main()
