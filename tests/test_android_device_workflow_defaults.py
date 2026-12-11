import shutil
import subprocess
import unittest
from pathlib import Path


class AndroidDeviceWorkflowDefaultsTests(unittest.TestCase):
    def test_push_triggered_firebase_run_keeps_a_non_empty_device_target(self):
        workflow = Path(".github/workflows/android-device-acceptance.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("DEVICE_MODEL: ${{ inputs.device_model || 'akita' }}", workflow)
        self.assertIn("OS_VERSION: ${{ inputs.os_version || '35' }}", workflow)
        self.assertIn('test -n "$DEVICE_MODEL" && test -n "$OS_VERSION"', workflow)

    def test_openrouter_rate_limit_does_not_block_arm64_runtime_or_media_suite(self):
        workflow = Path(".github/workflows/android-device-acceptance.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("non-blocking for physical runtime", workflow)
        self.assertIn('echo "available=false" >> "$GITHUB_OUTPUT"', workflow)
        self.assertIn('PROVIDER_STATUS="RATE_LIMITED"', workflow)
        self.assertIn('LIVE_PROVIDER_AVAILABLE: ${{ steps.live-provider.outputs.available || \'false\' }}', workflow)
        self.assertIn('if [ "$LIVE_PROVIDER_AVAILABLE" = "true" ]; then', workflow)
        self.assertIn("EXPECTED_TERMUX_ARCH=aarch64", workflow)
        self.assertIn("artifacts/openrouter-free-live.json", workflow)
        self.assertNotIn('test -n "$OPENROUTER_API_KEY" || {', workflow)

    def test_firebase_results_archive_uses_a_github_safe_path(self):
        workflow = Path(".github/workflows/android-device-acceptance.yml").read_text(
            encoding="utf-8"
        )
        archive_command = "tar -czf artifacts/firebase-test-lab-results.tar.gz"
        self.assertIn(archive_command, workflow)
        self.assertIn("results_archive_exit=%s", workflow)
        self.assertIn("artifacts/firebase-results-archive.log", workflow)
        self.assertIn("artifacts/firebase-test-lab-results.tar.gz", workflow)
        self.assertNotIn("artifacts/firebase-test-lab-results/**", workflow)
        self.assertLess(
            workflow.index(archive_command),
            workflow.index('if [ "$TEST_LAB_EXIT" -ne 0 ]; then'),
        )

    def test_live_provider_instrumentation_skips_when_credentials_are_not_verified(self):
        source = Path(
            "android/app/src/androidTest/java/com/contentstudio/app/runtime/"
            "OpenRouterFreeChatUiAcceptanceTest.kt"
        ).read_text(encoding="utf-8")
        self.assertIn("assumeTrue(", source)
        self.assertIn('model.endsWith(":free")', source)

    def test_local_physical_runner_is_a_real_arm64_device_lane(self):
        script = Path("android/scripts/run-physical-device-acceptance.sh")
        source = script.read_text(encoding="utf-8")
        self.assertIn('"$ADB_BIN" devices', source)
        self.assertIn('ro.product.cpu.abilist', source)
        self.assertIn('ro.kernel.qemu', source)
        self.assertIn('arm64-v8a', source)
        self.assertIn('EXPECTED_TERMUX_ARCH=aarch64', source)
        self.assertIn(':app:connectedDebugAndroidTest', source)
        self.assertNotIn('assembleRelease', source)
        self.assertNotIn('bundleRelease', source)
        if shutil.which("bash"):
            result = subprocess.run(
                ["bash", "-n", str(script)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_firebase_runner_keeps_physical_suite_without_openrouter_key(self):
        script = Path("android/scripts/run-physical-device-acceptance.sh")
        self.assertTrue(script.is_file(), "No-cost USB physical-device fallback is missing")
        workflow = Path(".github/workflows/android-device-acceptance.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("gcloud firebase test android run", workflow)
        self.assertIn("LIVE_PROVIDER_AVAILABLE", workflow)

    def test_firebase_raw_results_are_archived_even_when_instrumentation_fails(self):
        workflow = Path(".github/workflows/android-device-acceptance.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("TEST_LAB_EXIT=${PIPESTATUS[0]}", workflow)
        self.assertIn("gcloud storage cp --recursive", workflow)
        self.assertIn("mkdir -p artifacts/firebase-test-lab-results", workflow)
        self.assertLess(
            workflow.index("mkdir -p artifacts/firebase-test-lab-results"),
            workflow.index("gcloud storage cp --recursive"),
        )
        self.assertIn("artifacts/firebase-test-lab-results/", workflow)
        self.assertIn("firebase-results-summary.txt", workflow)
        self.assertIn('exit "$TEST_LAB_EXIT"', workflow)
        self.assertIn('exit "$RESULTS_COPY_EXIT"', workflow)


if __name__ == "__main__":
    unittest.main()
