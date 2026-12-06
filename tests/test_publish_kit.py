import unittest

from engine.publish_kit import extract_publish_kit


class PublishKitParsingTests(unittest.TestCase):
    def test_extracts_valid_json_and_limits_fields(self):
        result = extract_publish_kit(
            '{"title":"Rusa di Hutan","description":"Observasi rusa di habitat hutan.","tags":["#rusa","#hutan"]}',
            "fallback",
        )
        self.assertEqual(result["title"], "Rusa di Hutan")
        self.assertEqual(result["tags"], "#rusa #hutan")

    def test_rejects_missing_description(self):
        with self.assertRaises(ValueError):
            extract_publish_kit('{"title":"Rusa"}', "fallback")


if __name__ == "__main__":
    unittest.main()
