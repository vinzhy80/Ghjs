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

    def test_corrupt_provider_config_is_preserved_and_never_silently_reset(self):
        with tempfile.TemporaryDirectory() as root:
            with patch.object(pc, "get_root_dir", return_value=root):
                config_dir = os.path.join(root, "config")
                os.makedirs(config_dir)
                config_path = os.path.join(config_dir, "providers.json")
                corrupt = "{ broken provider secrets"
                with open(config_path, "w", encoding="utf-8") as stream:
                    stream.write(corrupt)

                with self.assertRaisesRegex(RuntimeError, "rusak dan tidak akan direset otomatis"):
                    pc.load_config()
                self.assertFalse(pc.save_config(pc.default_config()))
                with open(config_path, "r", encoding="utf-8") as stream:
                    self.assertEqual(stream.read(), corrupt)

    def test_non_object_provider_config_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as root:
            with patch.object(pc, "get_root_dir", return_value=root):
                config_dir = os.path.join(root, "config")
                os.makedirs(config_dir)
                config_path = os.path.join(config_dir, "providers.json")
                with open(config_path, "w", encoding="utf-8") as stream:
                    stream.write("[]")
                with self.assertRaisesRegex(RuntimeError, "bukan objek JSON"):
                    pc.load_config()
                self.assertFalse(pc.save_config(pc.default_config()))
                with open(config_path, "r", encoding="utf-8") as stream:
                    self.assertEqual(stream.read(), "[]")

    def test_provider_secret_write_does_not_follow_stale_temp_symlink(self):
        with tempfile.TemporaryDirectory() as root:
            with patch.object(pc, "get_root_dir", return_value=root):
                config_dir = os.path.join(root, "config")
                os.makedirs(config_dir)
                config_path = os.path.join(config_dir, "providers.json")
                target = os.path.join(root, "outside.txt")
                with open(target, "w", encoding="utf-8") as stream:
                    stream.write("must remain unchanged")
                os.symlink(target, config_path + ".tmp")

                cfg = pc.default_config()
                cfg["keys"]["gemini"] = "test-secret"
                self.assertTrue(pc.save_config(cfg))
                with open(target, "r", encoding="utf-8") as stream:
                    self.assertEqual(stream.read(), "must remain unchanged")
                self.assertTrue(os.path.islink(config_path + ".tmp"))
                self.assertEqual(os.stat(config_path).st_mode & 0o777, 0o600)

    def test_apply_settings_does_not_report_success_when_save_fails(self):
        with patch.object(pc, "save_config", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "Gagal menyimpan konfigurasi provider"):
                pc.apply_settings({"active_provider": "auto"})


if __name__ == "__main__":
    unittest.main()
