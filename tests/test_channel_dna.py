import unittest

from engine.channel_dna import extract_channel_dna


class ChannelDnaParsingTests(unittest.TestCase):
    def test_extracts_channel_dna(self):
        result = extract_channel_dna(
            '{"style_summary":"Gaya observasional natural.","reference_notes":"Ritme lambat.","avg_scene_duration":4.0,"learned_traits":["close-up"]}',
            "Teks referensi",
        )
        self.assertEqual(result["style_summary"], "Gaya observasional natural.")
        self.assertEqual(result["avg_scene_duration"], 4.0)
        self.assertEqual(result["learned_traits"], ["close-up"])

    def test_rejects_empty_summary(self):
        with self.assertRaises(ValueError):
            extract_channel_dna('{"style_summary":""}', "reference")


if __name__ == "__main__":
    unittest.main()
