import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import provider_config as pc
from engine import usage_tracker as ut


class LiveCatalogEvidenceTests(unittest.TestCase):
    def test_corrupt_ledger_blocks_network_refresh_before_provider_requests(self):
        cfg = pc.default_config()
        with tempfile.TemporaryDirectory() as tmp:
            ledger_path = Path(tmp) / "usage.json"
            ledger_path.write_text("{broken", encoding="utf-8")
            with (
                patch("engine.usage_tracker.get_ledger_path", return_value=str(ledger_path)),
                patch("engine.provider_config.load_config", return_value=cfg),
                patch.object(ut, "_http_get_json") as network,
            ):
                with self.assertRaises(RuntimeError):
                    ut.refresh_live_catalog_and_limits()
                network.assert_not_called()

    def test_openrouter_live_catalog_requires_zero_input_and_output_price(self):
        cfg = pc.default_config()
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

        usage_recorded = False

        def fake_http_get_json(url, _headers):
            nonlocal usage_recorded
            if url == ut.LIVE_MODEL_ENDPOINTS["openrouter"]:
                # Simulate another request recording quota while the network
                # refresh is in flight. Refresh must not write a stale snapshot.
                if not usage_recorded:
                    usage_recorded = True
                    ut.record_usage("openrouter", model="vendor/vision:free", tokens=7)
                return {"data": models}
            if url.endswith("/auth/key"):
                return {
                    "data": {
                        "rate_limit": {"requests": 50},
                        "usage": 3,
                        "limit": 100,
                        "is_free_tier": True,
                    }
                }
            raise AssertionError("Unexpected live catalog URL: " + url)

        with tempfile.TemporaryDirectory() as tmp:
            ledger_path = str(Path(tmp) / "usage.json")
            with (
                patch("engine.usage_tracker.get_ledger_path", return_value=ledger_path),
                patch("engine.provider_config.load_config", return_value=cfg),
                patch("engine.provider_config.save_config", return_value=True),
                patch("engine.provider_config.resolve_key", side_effect=resolve_key),
                patch.object(ut, "_http_get_json", side_effect=fake_http_get_json),
            ):
                self.assertTrue(ut.save_ledger(ut.default_ledger()))
                result = ut.refresh_live_catalog_and_limits()
                saved_ledger = ut.load_ledger()

        self.assertEqual(result["models_added"]["openrouter"], 1)
        saved = cfg["dynamic_models"]["openrouter"]
        self.assertEqual([item["id"] for item in saved], ["vendor/vision:free"])
        self.assertTrue(saved[0]["capabilities"]["multimodal"])
        self.assertTrue(saved[0]["capabilities"]["tools"])
        self.assertEqual(saved[0]["capability_evidence"]["source"], "openrouter_models_api")

        entry = saved_ledger["providers"]["openrouter"]
        self.assertEqual(entry["requests_today"], 1)
        self.assertEqual(entry["tokens_today"], 7)
        self.assertEqual(entry["models"]["vendor/vision:free"]["requests"], 1)
        self.assertEqual(entry["live_limits"]["requests_limit"], 50)
        self.assertTrue(saved_ledger["last_sync"])


if __name__ == "__main__":
    unittest.main()
