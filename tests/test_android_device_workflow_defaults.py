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


if __name__ == "__main__":
    unittest.main()
