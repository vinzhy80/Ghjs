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

    def test_physical_acceptance_requires_live_zero_cost_provider_before_device_run(self):
        workflow = Path(".github/workflows/android-device-acceptance.yml").read_text(
            encoding="utf-8"
        )
        verification = workflow.index("scripts/verify_openrouter_free_live.py")
        device_run = workflow.index("gcloud firebase test android run")
        self.assertLess(verification, device_run)
        self.assertIn("OPENROUTER_API_KEY", workflow)
        self.assertIn("OPENROUTER_FREE_MODEL", workflow)
        self.assertIn("--environment-variables", workflow)
        self.assertIn("EXPECTED_TERMUX_ARCH=aarch64", workflow)
        self.assertIn("artifacts/openrouter-free-live.json", workflow)


if __name__ == "__main__":
    unittest.main()
