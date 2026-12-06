import os
import stat
import tempfile
import unittest
from unittest.mock import patch

from engine import provider_config as pc


class ProviderSecretStorageTests(unittest.TestCase):
    def test_api_keys_are_fully_masked(self):
        self.assertEqual(pc.mask_key("AIza-example-secret-123"), "••••••••")
        self.assertEqual(pc.mask_key("short"), "••••••••")
        self.assertEqual(pc.mask_key(""), "")

    def test_provider_config_is_written_with_private_permissions(self):
        with tempfile.TemporaryDirectory() as root:
            with patch.object(pc, "get_root_dir", return_value=root):
                cfg = pc.default_config()
                cfg["keys"]["gemini"] = "secret-value-that-must-not-leak"
                self.assertTrue(pc.save_config(cfg))
                config_path = os.path.join(root, "config", "providers.json")
                mode = stat.S_IMODE(os.stat(config_path).st_mode)
                self.assertEqual(mode, 0o600)
                self.assertNotIn("secret-value-that-must-not-leak", pc.sanitized_settings(cfg)["keys_masked"]["gemini"])

    def test_apply_settings_does_not_report_success_when_save_fails(self):
        with patch.object(pc, "save_config", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "Gagal menyimpan konfigurasi provider"):
                pc.apply_settings({"active_provider": "auto"})


if __name__ == "__main__":
    unittest.main()
