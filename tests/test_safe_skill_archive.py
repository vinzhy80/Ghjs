import os
import stat
import tempfile
import unittest
import zipfile

from engine.skills import _safe_extract_zip, _install_from_zip


class SafeSkillArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = self.temp.name

    def make_zip(self, entries):
        path = os.path.join(self.root, "skill.zip")
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in entries:
                archive.writestr(name, data)
        return path

    def extract(self, zip_path, **kwargs):
        target = os.path.join(self.root, "extract")
        os.makedirs(target, exist_ok=True)
        with zipfile.ZipFile(zip_path, "r") as archive:
            _safe_extract_zip(archive, target, **kwargs)
        return target

    def test_extracts_valid_nested_skill_archive(self):
        path = self.make_zip([
            ("bundle/SKILL.md", "---\nname: Test Skill\ndescription: Test\n---\n"),
            ("bundle/references/guide.md", "guide"),
        ])
        target = self.extract(path)
        self.assertTrue(os.path.isfile(os.path.join(target, "bundle", "SKILL.md")))
        with open(os.path.join(target, "bundle", "references", "guide.md"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "guide")

    def test_rejects_parent_traversal(self):
        path = self.make_zip([("../escaped.txt", "bad")])
        with self.assertRaises(ValueError):
            self.extract(path)
        self.assertFalse(os.path.exists(os.path.join(self.root, "escaped.txt")))

    def test_rejects_nested_parent_traversal(self):
        path = self.make_zip([("bundle/../../escaped.txt", "bad")])
        with self.assertRaises(ValueError):
            self.extract(path)
        self.assertFalse(os.path.exists(os.path.join(self.root, "escaped.txt")))

    def test_rejects_absolute_paths(self):
        path = self.make_zip([("/tmp/escaped.txt", "bad")])
        with self.assertRaises(ValueError):
            self.extract(path)

    def test_rejects_windows_drive_paths(self):
        path = self.make_zip([("C:/escaped.txt", "bad")])
        with self.assertRaises(ValueError):
            self.extract(path)

    def test_rejects_backslash_paths(self):
        path = self.make_zip([("..\\escaped.txt", "bad")])
        with self.assertRaises(ValueError):
            self.extract(path)

    def test_rejects_symlink_entries(self):
        path = os.path.join(self.root, "symlink.zip")
        info = zipfile.ZipInfo("bundle/link")
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(info, "../../outside.txt")
        with self.assertRaises(ValueError):
            self.extract(path)

    def test_rejects_special_file_entries(self):
        path = os.path.join(self.root, "fifo.zip")
        info = zipfile.ZipInfo("bundle/fifo")
        info.create_system = 3
        info.external_attr = (stat.S_IFIFO | 0o600) << 16
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(info, "")
        with self.assertRaises(ValueError):
            self.extract(path)

    def test_rejects_entry_count_limit(self):
        path = self.make_zip([("one.txt", "1"), ("two.txt", "2")])
        with self.assertRaises(ValueError):
            self.extract(path, max_entries=1)

    def test_rejects_uncompressed_size_limit(self):
        path = self.make_zip([("data.txt", "1234567890")])
        with self.assertRaises(ValueError):
            self.extract(path, max_uncompressed_bytes=5)

    def test_rejects_excessive_compression_ratio(self):
        path = self.make_zip([("repeat.txt", "A" * 10000)])
        with self.assertRaises(ValueError):
            self.extract(path, max_compression_ratio=2)

    def test_rejects_duplicate_entries(self):
        path = os.path.join(self.root, "duplicate.zip")
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("same.txt", "one")
            archive.writestr("same.txt", "two")
        with self.assertRaises(ValueError):
            self.extract(path)

    def test_installer_returns_error_for_malicious_archive(self):
        path = self.make_zip([("../escaped.txt", "bad")])
        target = os.path.join(self.root, "installed")
        result = _install_from_zip(path, target)
        self.assertEqual(result.get("status"), "error")
        self.assertFalse(os.path.exists(os.path.join(self.root, "escaped.txt")))

    def test_installer_installs_valid_skill(self):
        path = self.make_zip([
            ("package/SKILL.md", "---\nname: Safe Demo\ndescription: demo\n---\nSkill instructions."),
            ("package/notes.md", "hello"),
        ])
        target = os.path.join(self.root, "installed")
        result = _install_from_zip(path, target)
        self.assertEqual(result.get("status"), "ok", result)
        self.assertTrue(os.path.isfile(os.path.join(target, "safe-demo", "SKILL.md")), {"result": result, "installed": os.listdir(target) if os.path.isdir(target) else None})
        self.assertTrue(os.path.isfile(os.path.join(target, "safe-demo", "notes.md")))


if __name__ == "__main__":
    unittest.main()
