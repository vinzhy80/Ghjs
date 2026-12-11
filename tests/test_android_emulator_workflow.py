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
        self.assertIn("group: android-emulator-acceptance-${{ github.event.pull_request.number || github.ref }}", workflow)
        self.assertIn("cancel-in-progress: false", workflow)
        self.assertNotIn("cancel-in-progress: true", workflow)
        self.assertNotIn("group: android-emulator-acceptance-${{ github.event.pull_request.number || github.ref }}-${{ github.sha }}", workflow)
        self.assertIn("arch: x86_64", workflow)
        self.assertIn("bash android/scripts/download-bootstrap.sh x86_64", workflow)
        self.assertIn("working-directory: ./android", workflow)
        self.assertIn("script: bash scripts/run-emulator-acceptance.sh", workflow)
        self.assertEqual(workflow.count("script:"), 1)
        runner_script = Path("android/scripts/run-emulator-acceptance.sh").read_text(
            encoding="utf-8"
        )
        self.assertIn("set -Eeuo pipefail", runner_script)
        self.assertIn("adb wait-for-device", runner_script)
        self.assertIn("ro.product.cpu.abi", runner_script)
        self.assertIn("ro.build.version.sdk", runner_script)
        self.assertIn("EXPECTED_TERMUX_ARCH=x86_64", runner_script)
        self.assertIn("notClass=com.contentstudio.app.runtime.OpenRouterFreeChatUiAcceptanceTest", runner_script)
        self.assertIn(":app:connectedDebugAndroidTest", runner_script)
        self.assertIn("adb logcat -d", runner_script)
        self.assertIn("RUN_LIVE_PROVIDER", runner_script)
        self.assertNotIn("set -eu", workflow)
        self.assertGreaterEqual(runner_script.count("./gradlew --no-daemon"), 2)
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
        self.assertIn("artifacts/openrouter-free-live.json", workflow)
        runner_script = Path("android/scripts/run-emulator-acceptance.sh").read_text(
            encoding="utf-8"
        )
        self.assertIn("OpenRouterFreeChatUiAcceptanceTest", runner_script)
        self.assertIn("android.testInstrumentationRunnerArguments.notClass", runner_script)
        self.assertIn("OPENROUTER_FREE_MODEL", runner_script)
        self.assertIn("android.testInstrumentationRunnerArguments.OPENROUTER_FREE_MODEL", runner_script)
        self.assertIn(":app:connectedDebugAndroidTest", runner_script)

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
