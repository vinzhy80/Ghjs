import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


ANDROID_NS = "{http://schemas.android.com/apk/res/android}"


class PhaseOneNetworkSecurityTests(unittest.TestCase):
    def test_external_cleartext_is_disabled_and_bridge_is_explicitly_scoped(self):
        manifest = ET.parse("android/app/src/main/AndroidManifest.xml").getroot()
        application = manifest.find("application")
        self.assertIsNotNone(application)
        self.assertEqual(application.get(ANDROID_NS + "usesCleartextTraffic"), "false")
        self.assertEqual(
            application.get(ANDROID_NS + "networkSecurityConfig"),
            "@xml/network_security_config",
        )

        config = ET.parse("android/app/src/main/res/xml/network_security_config.xml").getroot()
        base = config.find("base-config")
        self.assertIsNotNone(base)
        self.assertEqual(base.get("cleartextTrafficPermitted"), "false")
        domains = config.findall(".//domain")
        self.assertEqual([node.text for node in domains], ["127.0.0.1"])


if __name__ == "__main__":
    unittest.main()
