import json
import os
import tempfile
import unittest
from unittest.mock import patch

from engine import provider_config as pc
from engine import usage_tracker as ut


class _FakeResponse:
    status = 200

    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


class ProviderCredentialPersistenceTests(unittest.TestCase):
    def test_usage_tracker_sends_gemini_key_only_in_header(self):
        captured = []

        def fake_get(url, headers, timeout=8.0):
            captured.append((url, dict(headers)))
            return {
                "models": [{
                    "name": "models/gemini-4-carbon",
                    "displayName": "Gemini 4 Carbon",
                    "supportedGenerationMethods": ["generateContent"],
                }]
            }

        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch("engine.usage_tracker.get_ledger_path", return_value=os.path.join(tmp, "usage.json")),
                patch.dict(ut.LIVE_MODEL_ENDPOINTS, {
                    "gemini": "https://generativelanguage.googleapis.com/v1beta/models"
                }, clear=True),
                patch("engine.usage_tracker._http_get_json", side_effect=fake_get),
                patch("engine.provider_config.load_config", return_value={}),
                patch("engine.provider_config.resolve_key",
                      side_effect=lambda provider, _cfg: "secret-gemini-key" if provider == "gemini" else ""),
                patch("engine.provider_config.save_config", return_value=True),
            ):
                result = ut.refresh_live_catalog_and_limits()

        self.assertEqual(result["synced"], ["gemini"])
        self.assertEqual(len(captured), 1)
        url, headers = captured[0]
        self.assertNotIn("secret-gemini-key", url)
        self.assertNotIn("?", url)
        self.assertEqual(headers.get("x-goog-api-key"), "secret-gemini-key")

    def test_provider_catalog_http_rejects_cross_origin_redirect(self):
        import urllib.request

        class FakeOpener:
            def open(self, request, timeout=8.0):
                return _FakeResponse({"models": []})

        captured_handlers = []

        def build_opener(*handlers):
            captured_handlers.extend(handlers)
            return FakeOpener()

        with patch("urllib.request.build_opener", side_effect=build_opener):
            ut._http_get_json(
                "https://generativelanguage.googleapis.com/v1beta/models",
                {"x-goog-api-key": "secret-gemini-key"},
            )

        redirect_handler = next(
            handler for handler in captured_handlers
            if isinstance(handler, urllib.request.HTTPRedirectHandler)
        )
        request = urllib.request.Request(
            "https://generativelanguage.googleapis.com/v1beta/models",
            headers={"x-goog-api-key": "secret-gemini-key"},
        )
        with self.assertRaisesRegex(ValueError, "Cross-origin"):
            redirect_handler.redirect_request(
                request, None, 302, "Found", {},
                "https://attacker.example/collect",
            )

    def test_usage_tracker_reports_provider_config_persistence_failure(self):
        with (
            patch.dict(ut.LIVE_MODEL_ENDPOINTS, {
                "gemini": "https://generativelanguage.googleapis.com/v1beta/models"
            }, clear=True),
            patch("engine.usage_tracker.load_ledger", return_value=ut.default_ledger()),
            patch("engine.usage_tracker._http_get_json", return_value={"models": []}),
            patch("engine.usage_tracker.save_ledger") as save_ledger,
            patch("engine.provider_config.load_config", return_value={}),
            patch("engine.provider_config.resolve_key",
                  side_effect=lambda provider, _cfg: "secret-gemini-key" if provider == "gemini" else ""),
            patch("engine.provider_config.save_config", return_value=False),
        ):
            result = ut.refresh_live_catalog_and_limits()

        self.assertTrue(any(
            item["provider"] == "provider_config"
            for item in result["failed"]
        ))
        save_ledger.assert_not_called()

    def test_apply_settings_raises_when_configuration_cannot_be_persisted(self):
        with (
            patch("engine.provider_config.load_config", return_value=pc.default_config()),
            patch("engine.provider_config.save_config", return_value=False),
        ):
            with self.assertRaisesRegex(OSError, "gagal disimpan"):
                pc.apply_settings({"active_provider": "gemini"})

    def test_cli_save_settings_reads_secret_payload_from_stdin(self):
        import io
        import contextlib

        secret = "provider-secret-never-in-argv"
        payload = {
            "active_provider": "gemini",
            "api_key": secret,
            "custom": {"api_key": "custom-secret"},
        }
        captured = {}
        argv = ["save-settings", "--stdin-json"]

        def fake_apply(settings):
            captured.update(settings)
            return {"saved": True}

        stdout = io.StringIO()
        with (
            patch("engine.provider_config.apply_settings", side_effect=fake_apply),
            patch("sys.stdin", io.StringIO(json.dumps(payload))),
            contextlib.redirect_stdout(stdout),
        ):
            result = pc.cli_main(argv)

        self.assertEqual(result, 0)
        self.assertEqual(captured, payload)
        self.assertNotIn(secret, argv)
        self.assertNotIn("custom-secret", argv)
        self.assertEqual(json.loads(stdout.getvalue())["status"], "ok")

    def test_cli_test_provider_reads_api_key_from_stdin_not_argv(self):
        import io
        import contextlib

        secret = "provider-secret-never-in-argv"
        payload = {
            "api_key": secret,
            "base_url": "https://api.example.test/v1",
            "model_id": "model-x",
        }
        captured = {}
        argv = ["test-provider", "--provider", "gemini", "--stdin-json"]

        def fake_verify(provider, api_key, base_url=None, model_id=None):
            captured.update({
                "provider": provider,
                "api_key": api_key,
                "base_url": base_url,
                "model_id": model_id,
            })
            return {"ok": True, "count": 1, "models": []}

        stdout = io.StringIO()
        with (
            patch("engine.provider_config.verify_and_fetch_models", side_effect=fake_verify),
            patch("sys.stdin", io.StringIO(json.dumps(payload))),
            contextlib.redirect_stdout(stdout),
        ):
            result = pc.cli_main(argv)

        self.assertEqual(result, 0)
        self.assertEqual(captured["provider"], "gemini")
        self.assertEqual(captured["api_key"], secret)
        self.assertEqual(captured["base_url"], payload["base_url"])
        self.assertEqual(captured["model_id"], payload["model_id"])
        self.assertNotIn(secret, argv)
        self.assertEqual(json.loads(stdout.getvalue())["ok"], True)

    def test_cli_login_code_reads_oauth_code_from_stdin_not_argv(self):
        import io
        import contextlib

        secret_code = "oauth-authorization-code-secret"
        captured = {}
        argv = ["cli-login-code", "--provider", "antigravity", "--stdin-json"]

        def fake_submit(provider, code, wait_seconds=25):
            captured.update({"provider": provider, "code": code, "wait_seconds": wait_seconds})
            return {"ok": True, "state": "authenticated"}

        stdout = io.StringIO()
        with (
            patch("engine.provider_config.submit_cli_login_code", side_effect=fake_submit),
            patch("sys.stdin", io.StringIO(json.dumps({"code": secret_code}))),
            contextlib.redirect_stdout(stdout),
        ):
            result = pc.cli_main(argv)

        self.assertEqual(result, 0)
        self.assertEqual(captured["provider"], "antigravity")
        self.assertEqual(captured["code"], secret_code)
        self.assertNotIn(secret_code, argv)
        self.assertEqual(json.loads(stdout.getvalue())["ok"], True)

    def test_model_verification_is_not_reported_successful_when_key_cannot_be_saved(self):
        cfg = pc.default_config()
        payload = {
            "models": [{
                "name": "models/gemini-3.8-flash",
                "displayName": "Gemini 3.8 Flash",
                "supportedGenerationMethods": ["generateContent"],
                "inputTokenLimit": 100000,
            }]
        }
        with (
            patch("engine.provider_config.load_config", return_value=cfg),
            patch("engine.provider_config.save_config", return_value=False),
            patch("engine.provider_config.urllib.request.urlopen", return_value=_FakeResponse(payload)),
        ):
            result = pc.verify_and_fetch_models("gemini", api_key="secret-gemini-key")

        self.assertFalse(result["ok"])
        self.assertIn("gagal disimpan", result["error"].lower())


if __name__ == "__main__":
    unittest.main()
