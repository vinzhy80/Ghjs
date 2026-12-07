import unittest
from pathlib import Path


class PhaseOneAndroidPathAndBootstrapTests(unittest.TestCase):
    def test_bootstrap_extraction_has_canonical_bounds_and_expansion_limits(self):
        source = Path(
            "android/app/src/main/java/com/contentstudio/app/runtime/BootstrapInstaller.kt"
        ).read_text(encoding="utf-8")
        self.assertIn("MAX_ARCHIVE_ENTRIES", source)
        self.assertIn("MAX_ENTRY_BYTES", source)
        self.assertIn("MAX_TOTAL_EXPANDED_BYTES", source)
        self.assertIn("File(stagingCanonical, name).canonicalFile", source)
        self.assertIn("isWithin(stagingCanonical, targetFile)", source)
        self.assertIn("throw RuntimeException(\"Gagal membuat symlink bootstrap wajib", source)

    def test_bootstrap_keeps_apt_https_and_does_not_allow_insecure_repositories(self):
        source = Path(
            "android/app/src/main/java/com/contentstudio/app/runtime/BootstrapInstaller.kt"
        ).read_text(encoding="utf-8")
        self.assertNotIn("AllowInsecureRepositories", source)
        self.assertNotIn('.replace("https://", "http://")', source)

    def test_android_workspace_path_check_uses_canonical_segment_boundary(self):
        source = Path(
            "android/app/src/main/java/com/contentstudio/app/runtime/LinuxRuntimeManager.kt"
        ).read_text(encoding="utf-8")
        self.assertIn("candidatePath.startsWith(rootPath + File.separator)", source)
        self.assertNotIn("targetFile.path.startsWith(wsDir.path)", source)

    def test_runtime_media_binary_lookup_has_no_legacy_package_paths(self):
        sources = [
            Path("engine/runtime.py").read_text(encoding="utf-8"),
            Path("engine/media_fetcher.py").read_text(encoding="utf-8"),
            Path("android/app/src/main/assets/studio-bridge.js").read_text(encoding="utf-8"),
            Path("android/app/src/main/java/com/contentstudio/app/runtime/LinuxRuntimeManager.kt").read_text(encoding="utf-8"),
        ]
        for source in sources:
            self.assertNotIn("/com.agy/", source)


if __name__ == "__main__":
    unittest.main()
