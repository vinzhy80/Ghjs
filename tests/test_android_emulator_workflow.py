import unittest
from pathlib import Path


class AndroidEmulatorWorkflowTests(unittest.TestCase):
    def test_cloud_emulator_lane_runs_without_firebase_or_local_terminal(self):
        workflow = Path(".github/workflows/android-emulator-acceptance.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("pull_request:", workflow)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("reactivecircus/android-emulator-runner@v2", workflow)
        self.assertIn("api-level: 35", workflow)
        self.assertIn("arch: x86_64", workflow)
        self.assertIn("bash android/scripts/download-bootstrap.sh x86_64", workflow)
        self.assertIn(":app:connectedDebugAndroidTest", workflow)
        self.assertIn("working-directory: ./android", workflow)
        self.assertIn('ROOT_DIR="$PWD/.."', workflow)
        self.assertIn('ARTIFACT_DIR="$ROOT_DIR/artifacts"', workflow)
        self.assertIn('set -eu', workflow)
        self.assertNotIn("pipefail", workflow)
        self.assertIn('"$ARTIFACT_DIR/android-emulator-logcat.txt"', workflow)
        self.assertGreaterEqual(workflow.count("./gradlew --no-daemon"), 3)
        self.assertNotIn("./android/gradlew", workflow)
        self.assertNotIn("firebase test android run", workflow.lower())
        self.assertIn("Enable KVM or allow Android Emulator TCG fallback", workflow)
        self.assertIn("ANDROID_I_WANT_MY_TCG=yes", workflow)
        self.assertIn("emulator-boot-timeout: 1200", workflow)
        media_test = Path(
            "android/app/src/androidTest/java/com/contentstudio/app/runtime/MediaAcquisitionAcceptanceTest.kt"
        ).read_text(encoding="utf-8")
        self.assertIn("engine/media_fetcher.py update-ytdlp", media_test)
        self.assertIn("engine/media_fetcher.py search", media_test)
        self.assertIn("engine/media_fetcher.py download", media_test)
        self.assertIn("engine/assets/stock_worker.py", media_test)
        self.assertIn("StudioRepository.refreshGallery()", media_test)

    def test_real_provider_test_is_opt_in_and_uses_verified_free_model(self):
        workflow = Path(".github/workflows/android-emulator-acceptance.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("include_live_provider", workflow)
        self.assertIn("scripts/verify_openrouter_free_live.py", workflow)
        self.assertIn("OpenRouterFreeChatUiAcceptanceTest", workflow)
        self.assertIn("android.testInstrumentationRunnerArguments.notClass", workflow)
        self.assertIn("OPENROUTER_FREE_MODEL", workflow)
        self.assertIn("artifacts/openrouter-free-live.json", workflow)

    def test_emulator_abi_is_opt_in_and_shipped_default_remains_arm64(self):
        gradle = Path("android/app/build.gradle.kts").read_text(encoding="utf-8")
        self.assertIn('providers.gradleProperty("contentStudioEnableX86_64EmulatorAbi")', gradle)
        self.assertIn('listOf("arm64-v8a", "x86_64")', gradle)
        self.assertIn('listOf("arm64-v8a")', gradle)

        workflow = Path(".github/workflows/android-emulator-acceptance.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("-PcontentStudioEnableX86_64EmulatorAbi=true", workflow)

    def test_runtime_acceptance_checks_requested_bootstrap_architecture(self):
        device_test = Path(
            "android/app/src/androidTest/java/com/contentstudio/app/runtime/DeviceAcceptanceTest.kt"
        ).read_text(encoding="utf-8")
        self.assertIn('getString("EXPECTED_TERMUX_ARCH")', device_test)
        self.assertIn('"aarch64" -> "arm64-v8a"', device_test)
        self.assertIn('"x86_64" -> "x86_64"', device_test)
        self.assertIn('runtimeEvidence.contains("uname=$requestedTermuxArch")', device_test)


if __name__ == "__main__":
    unittest.main()
