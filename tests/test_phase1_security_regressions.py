import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import media_fetcher
from engine import provider_config as pc


class PhaseOneSecurityRegressionTests(unittest.TestCase):
    def test_media_output_filename_rejects_paths_and_templates(self):
        for value in ("../outside.mp4", "/tmp/out.mp4", r"..\\outside.mp4", "%(title)s.%(ext)s", "bad\x00name.mp4"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    media_fetcher._validate_output_filename(value)

    def test_media_output_filename_accepts_plain_filename(self):
        self.assertEqual(
            media_fetcher._validate_output_filename("wildlife clip.mp4"),
            "wildlife clip.mp4",
        )

    def test_workspace_resolution_rejects_symlink_escape(self):
        with tempfile.TemporaryDirectory() as temp:
            old_cwd = os.getcwd()
            try:
                os.chdir(temp)
                Path("workspaces").mkdir()
                outside = Path("outside")
                outside.mkdir()
                (Path("workspaces") / "escape").symlink_to(outside.resolve(), target_is_directory=True)
                with self.assertRaises(ValueError):
                    media_fetcher._resolve_workspace_dir("escape")
            finally:
                os.chdir(old_cwd)

    def test_provider_config_save_is_private_and_round_trips(self):
        with tempfile.TemporaryDirectory() as temp:
            config_path = Path(temp) / "config" / "providers.json"
            with patch.object(pc, "get_root_dir", return_value=temp):
                self.assertTrue(pc.save_config({"active_provider": "auto", "keys": {"gemini": "secret-test-key"}}))
                self.assertEqual(pc.load_config()["keys"]["gemini"], "secret-test-key")
                if os.name == "posix":
                    self.assertEqual(config_path.stat().st_mode & 0o777, 0o600)

    def test_provider_config_corruption_is_preserved_before_defaults(self):
        with tempfile.TemporaryDirectory() as temp:
            config_path = Path(temp) / "config" / "providers.json"
            config_path.parent.mkdir()
            config_path.write_text("{broken", encoding="utf-8")
            with patch.object(pc, "get_root_dir", return_value=temp):
                with self.assertRaisesRegex(RuntimeError, "Konfigurasi provider rusak"):
                    pc.load_config()
            backups = list(config_path.parent.glob("providers.json.corrupt.*"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_text(encoding="utf-8"), "{broken")
            self.assertFalse(config_path.exists())

    def test_provider_config_rejects_symlinked_config_directory(self):
        with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryDirectory() as outside:
            (Path(temp) / "config").symlink_to(outside, target_is_directory=True)
            with patch.object(pc, "get_root_dir", return_value=temp):
                self.assertFalse(pc.save_config(pc.default_config()))
            self.assertEqual(list(Path(outside).iterdir()), [])

    def test_apply_settings_does_not_report_success_when_save_fails(self):
        with patch.object(pc, "load_config", return_value=pc._merge_defaults({})), patch.object(
            pc, "save_config", return_value=False
        ):
            with self.assertRaisesRegex(RuntimeError, "gagal disimpan"):
                pc.apply_settings({"active_provider": "auto"})


if __name__ == "__main__":
    unittest.main()
