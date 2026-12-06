import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


ANDROID_NS = "{http://schemas.android.com/apk/res/android}"


class AndroidBackupSecurityTests(unittest.TestCase):
    def test_manifest_disables_backup_and_references_rules(self):
        manifest_path = Path("android/app/src/main/AndroidManifest.xml")
        root = ET.parse(manifest_path).getroot()
        application = root.find("application")
        self.assertIsNotNone(application)
        self.assertEqual(application.get(ANDROID_NS + "allowBackup"), "false")
        self.assertEqual(
            application.get(ANDROID_NS + "fullBackupContent"),
            "@xml/backup_rules",
        )
        self.assertEqual(
            application.get(ANDROID_NS + "dataExtractionRules"),
            "@xml/data_extraction_rules",
        )

    def test_backup_rules_exclude_private_application_data(self):
        root = ET.parse("android/app/src/main/res/xml/backup_rules.xml").getroot()
        excluded = {
            (node.get("domain"), node.get("path"))
            for node in root.findall("exclude")
        }
        self.assertIn(("root", "."), excluded)
        self.assertIn(("file", "."), excluded)
        self.assertIn(("database", "."), excluded)
        self.assertIn(("sharedpref", "."), excluded)

    def test_data_extraction_rules_exclude_cloud_and_device_transfer(self):
        root = ET.parse(
            "android/app/src/main/res/xml/data_extraction_rules.xml"
        ).getroot()
        for section_name in ("cloud-backup", "device-transfer"):
            section = root.find(section_name)
            self.assertIsNotNone(section)
            excluded = {
                (node.get("domain"), node.get("path"))
                for node in section.findall("exclude")
            }
            self.assertIn(("root", "."), excluded)
            self.assertIn(("file", "."), excluded)
            self.assertIn(("database", "."), excluded)
            self.assertIn(("sharedpref", "."), excluded)


if __name__ == "__main__":
    unittest.main()
