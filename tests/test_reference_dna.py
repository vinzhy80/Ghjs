import unittest

from engine.reference_dna import (
    default_dna,
    normalize_aspect_ratio,
    resolution_for,
    resolution_matches_aspect,
    scene_contract,
    validate_dna,
)


class ReferenceDnaTests(unittest.TestCase):
    def test_all_supported_aspects_have_matching_full_hd_dimensions(self):
        expected = {
            "16:9": "1920x1080",
            "9:16": "1080x1920",
            "1:1": "1080x1080",
            "4:5": "1080x1350",
        }
        for aspect, resolution in expected.items():
            with self.subTest(aspect=aspect):
                self.assertEqual(resolution_for(aspect, "1080p"), resolution)
                self.assertTrue(resolution_matches_aspect(resolution, aspect))

    def test_aspect_aliases_normalize_without_forcing_portrait(self):
        cases = {
            "landscape": "16:9",
            "portrait": "9:16",
            "square": "1:1",
            "4/5": "4:5",
            "9x16": "9:16",
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(normalize_aspect_ratio(value), expected)

    def test_invalid_aspect_uses_explicit_fallback(self):
        self.assertEqual(normalize_aspect_ratio("not-a-ratio", "1:1"), "1:1")
        self.assertEqual(normalize_aspect_ratio("not-a-ratio", "invalid"), "16:9")

    def test_default_dna_uses_requested_aspect_and_resolution(self):
        for aspect in ("16:9", "9:16", "1:1", "4:5"):
            with self.subTest(aspect=aspect):
                dna = default_dna(aspect, "short")
                self.assertEqual(dna["aspect_ratio"], aspect)
                self.assertEqual(dna["resolution"], resolution_for(aspect, "1080p"))

    def test_mismatched_resolution_is_replaced_for_target_aspect(self):
        dna, warnings = validate_dna({
            "aspect_ratio": "16:9",
            "resolution": "1080x1920",
        })
        self.assertEqual(dna["aspect_ratio"], "16:9")
        self.assertEqual(dna["resolution"], "1920x1080")
        self.assertTrue(any("tidak sesuai rasio" in warning for warning in warnings))

    def test_valid_custom_resolution_is_preserved(self):
        dna, warnings = validate_dna({
            "aspect_ratio": "16:9",
            "resolution": "2560x1440",
        })
        self.assertEqual(dna["resolution"], "2560x1440")
        self.assertFalse(any("tidak sesuai rasio" in warning for warning in warnings))

    def test_default_asset_priority_prefers_free_stock_before_generation(self):
        dna = default_dna("9:16", "short")
        self.assertEqual(dna["sources_priority"][:2], ["stock", "generate"])

    def test_scene_contract_preserves_explicit_style_and_source_metadata(self):
        dna = default_dna("16:9", "short")
        dna["visual_style_anchor"] = "natural documentary lighting"
        scene = scene_contract({
            "title": "Scene 1",
            "source_type": "stock",
            "visual_goal": "Aerial view of a coastal forest",
            "keywords": ["coastal", "forest"],
            "seed": 12345,
        }, dna)
        self.assertEqual(scene["source_type"], "stock")
        self.assertEqual(scene["visual_goal"], "Aerial view of a coastal forest")
        self.assertEqual(scene["keywords"], ["coastal", "forest"])
        self.assertEqual(scene["style_anchor"], "natural documentary lighting")

    def test_scene_contract_uses_dna_defaults(self):
        dna = default_dna("4:5", "long")
        scene = scene_contract({"title": "Scene 1", "keywords": "forest, wildlife"}, dna)
        self.assertEqual(scene["duration"], 8.0)
        self.assertEqual(scene["keywords"], ["forest", "wildlife"])
        self.assertEqual(scene["style_anchor"], "")


if __name__ == "__main__":
    unittest.main()
