"""Regression tests for free-tier-safe provider selection and fallback rules."""

import unittest
import os
import io
import json
import tempfile
import urllib.error
from types import SimpleNamespace
from datetime import datetime, timezone
from email.utils import formatdate
from unittest.mock import patch

from engine import provider_config as pc
from engine import task_router as tr
from engine import llm_hub
from engine import usage_tracker as ut
from engine import studio_cli
from engine import runtime
from engine.assets import router as asset_router
from engine import reference_dna
from engine import context_manager



class UsageTrackerAccuracyTests(unittest.TestCase):
    def test_only_integrated_providers_are_listed_and_limits_are_unknown_by_default(self):
        self.assertEqual(
            set(ut.BASELINE_LIMITS),
            {"antigravity", "gemini", "groq", "cerebras", "openrouter", "custom"},
        )
        for limits in ut.BASELINE_LIMITS.values():
            self.assertEqual(limits["requests_per_day"], 0)
            self.assertEqual(limits["requests_per_month"], 0)
            self.assertEqual(limits["tokens_per_day"], 0)

    def test_http_date_retry_after_is_stored_as_absolute_deadline(self):
        now = 1_800_000_000
        retry_date = formatdate(now + 120, usegmt=True)
        with tempfile.TemporaryDirectory() as tmp:
            ledger_path = os.path.join(tmp, "usage.json")
            with patch.object(ut, "get_ledger_path", return_value=ledger_path), patch.object(
                ut.time, "time", return_value=now
            ):
                entry = ut.update_from_headers("gemini", {"Retry-After": retry_date})
            self.assertEqual(entry["retry_after_until"], now + 120)


    def test_gemini_api_key_is_not_put_in_request_url(self):
        with patch.object(llm_hub.pc, "resolve_key", return_value="secret-test-key"), patch.object(
            llm_hub.pc, "resolve_base_url", return_value="https://generativelanguage.googleapis.com/v1beta"
        ):
            url, headers = llm_hub._endpoint("gemini", "gemini-3.8-flash", {})
        self.assertNotIn("secret-test-key", url)
        self.assertNotIn("key=", url)
        self.assertEqual(headers["x-goog-api-key"], "secret-test-key")

    def test_remote_custom_endpoints_require_https(self):
        self.assertEqual(
            pc.validate_custom_base_url("https://api.example.com/v1/"),
            "https://api.example.com/v1",
        )
        self.assertEqual(
            pc.validate_custom_base_url("http://127.0.0.1:8080/v1"),
            "http://127.0.0.1:8080/v1",
        )
        self.assertEqual(
            pc.validate_custom_base_url("http://localhost:8080/v1"),
            "http://localhost:8080/v1",
        )
        for unsafe in (
            "http://api.example.com/v1",
            "http://192.168.1.5:8080/v1",
            "https://user:password@example.com/v1",
            "https://api.example.com/v1?key=secret",
        ):
            with self.subTest(url=unsafe):
                with self.assertRaises(ValueError):
                    pc.validate_custom_base_url(unsafe)

    def test_custom_provider_requires_model_to_appear_in_models_response(self):
        config = {"custom": {"api_key": "", "base_url": "", "model_id": ""},
                  "verified_models": {}, "keys": {}}
        with patch.object(pc, "load_config", return_value=config), patch.object(
            pc, "save_config", return_value=True
        ), patch("engine.provider_config.open_request", return_value=io.BytesIO(
            b'{"data":[{"id":"different-model"}]}'
        )):
            result = pc.verify_and_fetch_models(
                "custom", base_url="https://example.invalid/v1", model_id="requested-model"
            )
        self.assertFalse(result["ok"])
        self.assertIn("tidak ditemukan", result["error"].lower())

    def test_custom_provider_rejects_missing_models_endpoint(self):
        config = {"custom": {"api_key": "", "base_url": "", "model_id": ""},
                  "verified_models": {}, "keys": {}}
        error = urllib.error.HTTPError(
            "https://example.invalid/v1/models", 404, "Not Found", {}, None
        )
        with patch.object(pc, "load_config", return_value=config), patch.object(
            pc, "save_config", return_value=True
        ), patch("engine.provider_config.open_request", side_effect=error):
            result = pc.verify_and_fetch_models(
                "custom", base_url="https://example.invalid/v1", model_id="requested-model"
            )
        self.assertFalse(result["ok"])

    def test_cli_agent_workspace_is_confined_to_project_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.join(tmp, "workspaces")
            project = os.path.join(root, "project-a")
            os.makedirs(project)
            with patch.object(runtime, "get_workspaces_dir", return_value=root):
                self.assertEqual(llm_hub._cli_workspace_dir("project-a"), project)
                for invalid in ("..", "../outside", "nested/project"):
                    with self.subTest(name=invalid):
                        with self.assertRaises(llm_hub.HubError):
                            llm_hub._cli_workspace_dir(invalid)

    def test_headless_cli_permission_denial_is_not_reported_as_success(self):
        denied = llm_hub._cli_permission_denial(
            "Tool write_file was soft-denied because approval was required."
        )
        self.assertIn("soft-denied", denied)
        self.assertEqual(llm_hub._cli_permission_denial("normal completion"), "")

    def test_cli_health_probe_does_not_disable_permission_checks(self):
        with (
            patch.object(pc, "cli_binary_path", return_value="/fake/agy"),
            patch.object(pc, "_cli_run", side_effect=[(0, "agy version"), (0, "pong")]) as run,
            patch.object(pc, "_load_cli_status_cache", return_value={}),
            patch.object(pc, "_save_cli_status_cache"),
        ):
            status = pc.cli_provider_status("antigravity", force=True)
        self.assertEqual(status["auth_status"], "connected")
        self.assertEqual(run.call_args_list[1].args[1], ["-p", "ping"])



class ProjectOperationTruthTests(unittest.TestCase):
    def _project(self, root):
        project_dir = os.path.join(root, "project-a")
        os.makedirs(project_dir)
        with open(os.path.join(project_dir, "project.json"), "w", encoding="utf-8") as f:
            f.write('{"scenes":[{"visual":null}],"audio":{}}')
        return project_dir

    def test_media_assign_uses_project_file_response_and_requires_qa(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.join(tmp, "workspaces")
            project_dir = self._project(root)
            asset_dir = os.path.join(project_dir, "assets")
            os.makedirs(asset_dir)
            asset = os.path.join(asset_dir, "clip.mp4")
            with open(asset, "wb") as f:
                f.write(b"video")
            success_payload = {
                "status": "ok",
                "projectFile": asset,
                "qa": {"passed": True, "issues": [], "width": 1920, "height": 1080},
            }
            with patch.object(runtime, "get_workspaces_dir", return_value=root), patch.object(
                studio_cli.subprocess, "run",
                return_value=SimpleNamespace(returncode=0, stdout=json.dumps(success_payload), stderr="")
            ):
                result = studio_cli.cmd_media_assign("project-a", 0, "https://example.com/clip.mp4")
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["visual"], "assets/clip.mp4")

            failed_payload = {
                "status": "error",
                "error": "Media gagal melewati QA",
                "qa": {"passed": False, "issues": ["resolusi rendah"]},
            }
            with patch.object(runtime, "get_workspaces_dir", return_value=root), patch.object(
                studio_cli.subprocess, "run",
                return_value=SimpleNamespace(returncode=0, stdout=json.dumps(failed_payload), stderr="")
            ):
                failed = studio_cli.cmd_media_assign("project-a", 0, "https://example.com/clip.mp4")
            self.assertEqual(failed["status"], "error")

    def test_render_uses_the_existing_workspace_render_route(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.join(tmp, "workspaces")
            self._project(root)
            with patch.object(runtime, "get_workspaces_dir", return_value=root), patch.object(
                studio_cli, "call_bridge", return_value={"status": "ok", "job_id": "job-123"}
            ) as bridge:
                result = studio_cli.cmd_render_start("project-a")
            self.assertEqual(result["status"], "ok")
            self.assertEqual(bridge.call_args.args[1], "/workspaces/project-a/render")

    def test_render_does_not_claim_success_when_worker_is_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.join(tmp, "workspaces")
            self._project(root)
            with patch.object(runtime, "get_workspaces_dir", return_value=root), patch.object(
                studio_cli, "call_bridge", return_value=None
            ):
                result = studio_cli.cmd_render_start("project-a")
            self.assertEqual(result["status"], "error")
            self.assertIn("tidak ada video yang dirender", result["message"].lower())

    def test_external_visual_and_bgm_are_copied_into_project_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.join(tmp, "workspaces")
            project_dir = self._project(root)
            visual_source = os.path.join(tmp, "source.png")
            bgm_source = os.path.join(tmp, "source.mp3")
            with open(visual_source, "wb") as f:
                f.write(b"image")
            with open(bgm_source, "wb") as f:
                f.write(b"audio")
            with patch.object(runtime, "get_workspaces_dir", return_value=root), patch(
                "engine.media_fetcher.run_qa",
                side_effect=[
                    {"passed": True, "width": 640, "height": 480},
                    {"passed": True, "hasAudio": True},
                ],
            ):
                visual = studio_cli.cmd_scene_set_visual("project-a", 0, visual_source)
                bgm = studio_cli.cmd_audio_set_bgm("project-a", bgm_source, 0.25)
            self.assertEqual(visual["status"], "ok")
            self.assertEqual(visual["visual"], "assets/source.png")
            self.assertTrue(os.path.isfile(os.path.join(project_dir, visual["visual"])))
            self.assertEqual(bgm["status"], "ok")
            self.assertEqual(bgm["bgm_file"], "audio/source.mp3")
            self.assertTrue(os.path.isfile(os.path.join(project_dir, bgm["bgm_file"])))

    def test_visual_and_bgm_assignment_require_real_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.join(tmp, "workspaces")
            self._project(root)
            with patch.object(runtime, "get_workspaces_dir", return_value=root):
                visual = studio_cli.cmd_scene_set_visual("project-a", 0, os.path.join(tmp, "missing.png"))
                bgm = studio_cli.cmd_audio_set_bgm("project-a", os.path.join(tmp, "missing.mp3"))
            self.assertEqual(visual["status"], "error")
            self.assertEqual(bgm["status"], "error")

    def test_nonexistent_project_status_is_not_reported_as_success(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            runtime, "get_workspaces_dir", return_value=os.path.join(tmp, "workspaces")
        ):
            with self.assertRaises(FileNotFoundError):
                studio_cli.cmd_project_status("missing-project")


class RuntimeStoragePathTests(unittest.TestCase):
    def test_output_falls_back_when_shared_storage_is_not_writable(self):
        with patch.dict(os.environ, {"CONTENTSTUDIO_OUT_DIR": ""}), patch.object(
            runtime, "get_root_dir", return_value="/app-private"
        ), patch.object(os.path, "isdir", return_value=True), patch.object(
            os, "access", return_value=False
        ):
            self.assertEqual(runtime.get_output_base_dir(), "/app-private/out")

    def test_inbox_falls_back_when_shared_storage_is_not_readable(self):
        with patch.dict(os.environ, {"CONTENTSTUDIO_INBOX_DIR": ""}), patch.object(
            runtime, "get_root_dir", return_value="/app-private"
        ), patch.object(os.path, "isdir", return_value=True), patch.object(
            os, "access", return_value=False
        ):
            self.assertEqual(runtime.get_inbox_dir(), "/app-private/inbox")


class WorkspacePathSafetyTests(unittest.TestCase):
    def test_workspace_paths_reject_traversal_and_empty_names(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            runtime, "get_workspaces_dir", return_value=os.path.join(tmp, "workspaces")
        ):
            for invalid in ("", ".", "..", "../outside", "nested/name", r"..\outside"):
                with self.subTest(name=invalid):
                    with self.assertRaises(ValueError):
                        studio_cli.get_workspace_dir(invalid)

    def test_workspace_path_is_confined_to_workspace_root(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            runtime, "get_workspaces_dir", return_value=os.path.join(tmp, "workspaces")
        ):
            target = studio_cli.get_workspace_dir("project-1")
            self.assertEqual(os.path.commonpath((os.path.realpath(os.path.join(tmp, "workspaces")), target)),
                             os.path.realpath(os.path.join(tmp, "workspaces")))

    def test_project_session_state_uses_the_shared_workspace_guard(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            runtime, "get_workspaces_dir", return_value=os.path.join(tmp, "workspaces")
        ):
            with self.assertRaises(ValueError):
                context_manager.session_state_path(project="..")
            with self.assertRaises(ValueError):
                context_manager.session_state_path(project="../outside")

    def test_asset_and_reference_dna_paths_use_the_shared_workspace_guard(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            runtime, "get_workspaces_dir", return_value=os.path.join(tmp, "workspaces")
        ):
            for resolver in (asset_router.project_dir, reference_dna.project_dir):
                with self.subTest(resolver=resolver.__module__):
                    with self.assertRaises(ValueError):
                        resolver("..")
                    with self.assertRaises(ValueError):
                        resolver("../outside")

    def test_workspace_symlinks_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = os.path.join(tmp, "workspaces")
            os.makedirs(base)
            outside = os.path.join(tmp, "outside")
            os.makedirs(outside)
            os.symlink(outside, os.path.join(base, "linked"))
            with patch.object(runtime, "get_workspaces_dir", return_value=base):
                with self.assertRaises(ValueError):
                    studio_cli.get_workspace_dir("linked")

    def test_cli_commands_reject_path_like_project_names_instead_of_aliasing(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = os.path.join(tmp, "workspaces")
            project = os.path.join(base, "existing")
            os.makedirs(project)
            with patch.object(runtime, "get_workspaces_dir", return_value=base):
                with self.assertRaises(ValueError):
                    studio_cli.cmd_script_set("../existing", text="Do not overwrite")
                with self.assertRaises(ValueError):
                    studio_cli.get_project_memory_path("../existing")

    def test_duplicate_project_create_does_not_overwrite_existing_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = os.path.join(tmp, "workspaces")
            project = os.path.join(base, "existing")
            os.makedirs(project)
            sentinel = os.path.join(project, "project.json")
            with open(sentinel, "w", encoding="utf-8") as f:
                f.write('{"title":"preserve"}')
            with patch.object(runtime, "get_workspaces_dir", return_value=base), patch.object(
                studio_cli, "call_bridge", return_value=None
            ):
                result = studio_cli.cmd_project_create("existing")
            self.assertEqual(result["status"], "error")
            with open(sentinel, "r", encoding="utf-8") as f:
                self.assertEqual(f.read(), '{"title":"preserve"}')


class ProviderCostPolicyTests(unittest.TestCase):
    def test_unknown_models_are_not_assumed_free(self):
        model = pc._model("example-model", "Example", pc._caps(tools=True))
        self.assertFalse(model["free"])
        self.assertFalse(model["free_tier"])

    def test_gemini_is_not_auto_eligible_without_project_tier_evidence(self):
        self.assertFalse(pc.is_free_tier_model("gemini", "gemini-3.8-flash"))
        self.assertFalse(pc.is_free_tier_model("gemini", "gemini-3.1-flash-lite"))
        self.assertFalse(pc.is_free_tier_model("gemini", "unknown-model"))

    def test_openrouter_requires_free_suffix_and_verified_pricing_evidence(self):
        self.assertFalse(pc.is_free_tier_model("openrouter", "vendor/model:free"))
        self.assertFalse(pc.is_free_tier_model(
            "openrouter", "vendor/model:free", {"free": True}
        ))
        self.assertTrue(pc.is_free_tier_model(
            "openrouter", "vendor/model:free", {"free_tier_verified": True}
        ))
        self.assertFalse(pc.is_free_tier_model(
            "openrouter", "vendor/model", {"free_tier_verified": True}
        ))

    def test_openrouter_zero_pricing_requires_numeric_zero(self):
        self.assertTrue(pc._is_zero_price("0"))
        self.assertTrue(pc._is_zero_price("0.000000"))
        self.assertTrue(pc._is_zero_price(0))
        self.assertFalse(pc._is_zero_price(None))
        self.assertFalse(pc._is_zero_price(""))
        self.assertFalse(pc._is_zero_price("0.00001"))

    def test_openrouter_free_variant_requires_both_zero_prices(self):
        self.assertTrue(pc.is_openrouter_free_variant({
            "id": "vendor/model:free",
            "pricing": {"prompt": "0", "completion": "0"},
        }))
        self.assertFalse(pc.is_openrouter_free_variant({
            "id": "vendor/model:free",
            "pricing": {"prompt": "0", "completion": "0.0001"},
        }))
        self.assertFalse(pc.is_openrouter_free_variant({
            "id": "vendor/model",
            "pricing": {"prompt": "0", "completion": "0"},
        }))
        self.assertFalse(pc.is_openrouter_free_variant({
            "id": "vendor/model:free",
            "pricing": {"prompt": "0", "completion": None},
        }))

    def test_openrouter_tool_support_comes_from_model_metadata(self):
        self.assertTrue(pc.openrouter_supports_tools({
            "supported_parameters": ["tools", "tool_choice"]
        }))
        self.assertFalse(pc.openrouter_supports_tools({
            "supported_parameters": ["temperature", "top_p"]
        }))
        self.assertFalse(pc.openrouter_supports_tools({}))

    def test_legacy_cached_free_flags_are_recomputed(self):
        legacy = {
            "version": 2,
            "fallback_order": [
                "antigravity", "gemini", "groq", "cerebras", "openrouter", "custom"
            ],
            "verified_models": {
                "antigravity": [{"id": "default", "free": True}],
                "gemini": [
                    {"id": "gemini-3.8-flash", "free": True},
                    {"id": "gemini-4-argon", "free": True},
                ],
                "groq": [{"id": "openai/gpt-oss-20b", "free": True}],
                "openrouter": [{"id": "vendor/model:free", "free": True}],
                "cerebras": [{"id": "qwen-3", "free": True}],
                "custom": [{"id": "private-model", "free": True}],
            },
        }

        migrated = pc._merge_defaults(legacy)
        rows = migrated["verified_models"]

        self.assertEqual(migrated["version"], 3)
        self.assertEqual(migrated["fallback_order"], pc.DEFAULT_FALLBACK_ORDER)
        self.assertFalse(rows["antigravity"][0]["free"])
        self.assertFalse(rows["gemini"][0]["free"])
        self.assertFalse(rows["gemini"][1]["free"])
        self.assertFalse(rows["groq"][0]["free"])
        self.assertFalse(rows["openrouter"][0]["free"])
        self.assertFalse(rows["cerebras"][0]["free"])
        self.assertFalse(rows["custom"][0]["free"])

    def test_explicit_unknown_model_does_not_fall_back_to_first_model(self):
        config = {
            "verified_models": {
                "groq": [
                    {"id": "openai/gpt-oss-20b", "label": "GPT OSS 20B"}
                ]
            }
        }
        self.assertIsNone(pc.get_model("groq", "nonexistent-model", config))
        self.assertEqual(
            pc.get_model("groq", "smart-auto", config)["id"],
            "openai/gpt-oss-20b",
        )


class AutomaticRouteTests(unittest.TestCase):
    @staticmethod
    def catalog(include_paid_only=False):
        providers = [
            {
                "id": "antigravity",
                "label": "Antigravity",
                "kind": "cli",
                "configured": True,
                "models": [{
                    "id": "default",
                    "label": "Antigravity",
                    "free": False,
                    "capabilities": {"multimodal": True, "tools": True},
                }],
            },
            {
                "id": "groq",
                "label": "Groq",
                "kind": "direct",
                "configured": True,
                "models": [{
                    "id": "openai/gpt-oss-20b",
                    "label": "GPT OSS 20B",
                    "free": False,
                    "capabilities": {"multimodal": False, "tools": True},
                }],
            },
        ]
        if not include_paid_only:
            providers.extend([
                {
                    "id": "gemini",
                    "label": "Gemini",
                    "kind": "direct",
                    "configured": True,
                    "models": [{
                        "id": "gemini-3.8-flash",
                        "label": "Gemini 3.8 Flash",
                        "free": False,
                        "capabilities": {"multimodal": True, "tools": True},
                    }],
                },
                {
                    "id": "openrouter",
                    "label": "OpenRouter",
                    "kind": "direct",
                    "configured": True,
                    "models": [
                        {
                            "id": "vendor/tool-model:free",
                            "label": "Free Tool Model",
                            "free": True,
                            "capabilities": {"multimodal": True, "tools": True},
                        },
                        {
                            "id": "vendor/backup-tool-model:free",
                            "label": "Backup Free Tool Model",
                            "free": True,
                            "capabilities": {"multimodal": True, "tools": True},
                        },
                        {
                            "id": "vendor/text-only:free",
                            "label": "Free Text Model",
                            "free": True,
                            "capabilities": {"multimodal": False, "tools": False},
                        },
                    ],
                },
            ])
        return {
            "providers": providers,
            "fallback_order": ["antigravity", "groq", "gemini", "openrouter"],
        }

    def test_pipeline_auto_chooses_free_model_before_paid_cli(self):
        profile = {
            "task_type": "pipeline_execution",
            "label": "Eksekusi Produksi",
            "requires_multimodal": False,
            "requires_tools": True,
        }
        route = tr.select_best_route(profile, self.catalog())

        self.assertEqual(route["provider"], "openrouter")
        self.assertEqual(route["model"], "vendor/tool-model:free")
        self.assertTrue(route["free_tier"])
        self.assertEqual(
            [item["model"] for item in route["fallback_chain"]],
            ["vendor/backup-tool-model:free"],
        )
        self.assertTrue(all(item["free_tier"] for item in route["fallback_chain"]))
        self.assertNotIn("antigravity", [route["provider"]] + [
            item["provider"] for item in route["fallback_chain"]
        ])

    def test_auto_returns_clear_error_instead_of_using_paid_fallback(self):
        profile = {
            "task_type": "pipeline_execution",
            "label": "Eksekusi Produksi",
            "requires_multimodal": False,
            "requires_tools": True,
        }
        route = tr.select_best_route(profile, self.catalog(include_paid_only=True))

        self.assertEqual(route["provider"], "")
        self.assertIn("free-tier", route["no_provider_reason"])
        self.assertNotIn("antigravity", [route.get("provider")])

    def test_multimodal_route_rejects_text_only_models(self):
        profile = {
            "task_type": "multimodal_visual",
            "label": "Visual Multimodal",
            "requires_multimodal": True,
            "requires_tools": False,
        }
        catalog = {
            "providers": [
                {
                    "id": "openrouter",
                    "label": "OpenRouter",
                    "kind": "direct",
                    "configured": True,
                    "models": [{
                        "id": "vendor/vision-model:free",
                        "label": "Free multimodal",
                        "free": True,
                        "free_tier_verified": True,
                        "capabilities": {"multimodal": True, "tools": True},
                    }],
                },
                {
                    "id": "groq",
                    "label": "Groq",
                    "kind": "direct",
                    "configured": True,
                    "models": [{
                        "id": "text-only",
                        "label": "Text only",
                        "free": True,
                        "capabilities": {"multimodal": False, "tools": True},
                    }],
                },
            ]
        }
        route = tr.select_best_route(profile, catalog)
        self.assertEqual(route["provider"], "openrouter")

    def test_manual_unconfigured_provider_does_not_silently_switch(self):
        with patch.object(llm_hub.ut, "summary", return_value={}), patch.object(
            llm_hub.pc, "is_configured", return_value=False
        ):
            with self.assertRaises(llm_hub.HubError) as ctx:
                llm_hub._resolve_route(
                    "groq", "openai/gpt-oss-20b", "medium", "buat script", [], "", {}
                )
        self.assertIn("belum siap", str(ctx.exception).lower())

    def test_manual_unknown_model_does_not_silently_switch(self):
        with (
            patch.object(llm_hub.ut, "summary", return_value={}),
            patch.object(llm_hub.pc, "is_configured", return_value=True),
            patch.object(llm_hub.pc, "get_model", return_value=None),
        ):
            with self.assertRaises(llm_hub.HubError) as ctx:
                llm_hub._resolve_route(
                    "groq", "nonexistent-model", "medium", "buat script", [], "", {}
                )
        self.assertIn("tidak tersedia", str(ctx.exception).lower())

    def test_manual_paid_provider_remains_available_when_explicitly_selected(self):
        paid_model = {
            "id": "openai/gpt-oss-20b",
            "free": False,
            "free_tier": False,
            "capabilities": {"tools": True, "multimodal": False},
        }
        with (
            patch.object(llm_hub.ut, "summary", return_value={}),
            patch.object(llm_hub.pc, "is_configured", return_value=True),
            patch.object(llm_hub.pc, "get_model", return_value=paid_model),
        ):
            route = llm_hub._resolve_route(
                "groq", "openai/gpt-oss-20b", "medium", "buat script", [], "", {}
            )

        self.assertEqual(route["provider"], "groq")
        self.assertEqual(route["model"], "openai/gpt-oss-20b")
        self.assertFalse(route["free_tier"])
        self.assertEqual(route["fallback_chain"], [])


if __name__ == "__main__":
    unittest.main()
