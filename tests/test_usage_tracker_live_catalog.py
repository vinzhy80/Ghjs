import unittest
from unittest.mock import patch

from engine import provider_config as pc
from engine import usage_tracker as ut


class LiveCatalogEvidenceTests(unittest.TestCase):
    def test_openrouter_live_catalog_requires_zero_input_and_output_price(self):
        cfg = pc.default_config()
        ledger = ut.default_ledger()
        models = [
            {
                "id": "vendor/vision:free",
                "name": "Vision Free",
                "pricing": {"prompt": "0", "completion": "0"},
                "architecture": {"modality": "text+image->text"},
                "supported_parameters": ["tools"],
            },
            {
                "id": "vendor/text:free",
                "name": "Text Free",
                "pricing": {"prompt": "0.1", "completion": "0"},
                "architecture": {"modality": "text->text"},
                "supported_parameters": [],
            },
            {
                "id": "vendor/paid-output:free",
                "name": "Paid Output",
                "pricing": {"prompt": "0", "completion": "0.2"},
                "architecture": {"modality": "text+image->text"},
                "supported_parameters": ["tools"],
            },
            {
                "id": "vendor/paid-id",
                "name": "Paid ID",
                "pricing": {"prompt": "0", "completion": "0"},
                "architecture": {"modality": "text->text"},
                "supported_parameters": [],
            },
        ]

        def resolve_key(provider, _config):
            return "test-openrouter-key" if provider == "openrouter" else ""

        def fake_http_get_json(url, _headers):
            if url == ut.LIVE_MODEL_ENDPOINTS["openrouter"]:
                return {"data": models}
            if url.endswith("/auth/key"):
                return {"data": {}}
            raise AssertionError("Unexpected live catalog URL: " + url)

        with (
            patch("engine.provider_config.load_config", return_value=cfg),
            patch("engine.provider_config.save_config", return_value=True),
            patch("engine.provider_config.resolve_key", side_effect=resolve_key),
            patch.object(ut, "load_ledger", return_value=ledger),
            patch.object(ut, "save_ledger", return_value=True),
            patch.object(ut, "_http_get_json", side_effect=fake_http_get_json),
        ):
            result = ut.refresh_live_catalog_and_limits()

        self.assertEqual(result["models_added"]["openrouter"], 1)
        saved = cfg["dynamic_models"]["openrouter"]
        self.assertEqual([item["id"] for item in saved], ["vendor/vision:free"])
        self.assertTrue(saved[0]["capabilities"]["multimodal"])
        self.assertTrue(saved[0]["capabilities"]["tools"])
        self.assertEqual(
            saved[0]["capability_evidence"]["source"],
            "openrouter_models_api",
        )


if __name__ == "__main__":
    unittest.main()
