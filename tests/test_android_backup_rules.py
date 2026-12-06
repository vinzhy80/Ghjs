import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


class AndroidBackupSecretExclusionTests(unittest.TestCase):
    def test_manifest_references_backup_rules(self):
        root = ET.parse("android/app/src/main/AndroidManifest.xml").getroot()
        app = root.find("application")
        ns = "{http://schemas.android.com/apk/res/android}"
        self.assertEqual(app.attrib.get(ns + "fullBackupContent"), "@xml/backup_rules")
        self.assertEqual(app.attrib.get(ns + "dataExtractionRules"), "@xml/data_extraction_rules")

    def test_provider_secret_files_are_excluded_from_both_backup_modes(self):
        files = [
            "home/ContentStudio/.env",
            "home/ContentStudio/config/providers.json",
        ]
        for xml_path in (
            "android/app/src/main/res/xml/backup_rules.xml",
            "android/app/src/main/res/xml/data_extraction_rules.xml",
        ):
            root = ET.parse(xml_path).getroot()
            excluded = {node.attrib.get("path") for node in root.iter("exclude")}
            for path in files:
                self.assertIn(path, excluded, f"{path} not excluded in {xml_path}")


if __name__ == "__main__":
    unittest.main()
