# Fase 0 — Audit Repository (Progress Update)

- Repository: `vinzhy80/Ghjs`
- Baseline audit: `main`
- Audit working branch: `phase-0/audit-progress`
- Date: 2026-12-07
- Status: **IN PROGRESS**
- This document records static inspection only. No runtime, Android, integration, or CI tests have been executed in this environment.

## 1. Scope inspected

Production files inspected:
- `android/app/src/main/java/com/contentstudio/app/runtime/BootstrapInstaller.kt`
- `android/app/src/main/AndroidManifest.xml`
- `engine/runtime.py`
- `engine/assets/qa_gate.py`
- `engine/provider_config.py`
- `engine/llm_hub.py`
- `engine/usage_tracker.py`
- `android/app/src/main/assets/studio-bridge.js`

Pull requests inspected:
- PR #1 — Security and reliability hardening (draft, open, unmerged).
- PR #2 — Audit and system fixes (draft, open, unmerged).

PR diffs were inspected for bootstrap extraction, runtime binary lookup, media QA, Android cleartext policy, provider catalog/config, and LLM routing. Neither draft PR is considered merged, tested, or production-ready.

## 2. Confirmed findings from source inspection

### AUD-01 — Bootstrap archive entry path is not constrained (P1)
`BootstrapInstaller.kt` constructs extracted paths using `File(stagingPath, entry.name)` without canonical containment validation. A malicious or malformed archive entry can attempt traversal outside the staging directory.

Required remediation: reject absolute paths, parent traversal, NULs and canonical destinations outside staging; add ZIP-bomb limits (entry count, per-entry and total expanded bytes); add unit tests.

### AUD-02 — Bootstrap symlink handling is not fail-closed (P1)
Symlink records are accepted from `SYMLINKS.txt`. Link paths and targets are not validated in the baseline code, and `Os.symlink` errors are logged then ignored. Installation can continue with missing or unsafe symlinks.

Required remediation: validate link path and target against the intended prefix semantics; distinguish required and optional links; fail installation on required-link failure; test absolute and relative escape attempts.

### AUD-03 — APT transport and repository trust are weakened (P1)
`fixTermuxPaths()` writes `Acquire::AllowInsecureRepositories "true"` and rewrites every `https://` source to `http://`.

Required remediation: preserve HTTPS, remove insecure repository allowance, verify signing keys and CA configuration, and test package index verification.

### AUD-04 — FFmpeg/FFprobe fallback points to a stale Android package ID (P1)
`engine/runtime.py` hardcodes `com.agy` private app paths. Android package namespace observed in the manifest/source is `com.contentstudio.app`. This fallback is inconsistent and may cause QA/render to fail to find binaries.

Required remediation: use injected `PREFIX`/environment and PATH; avoid package-ID assumptions in Python; test lookup precedence.

### AUD-05 — Android cleartext policy is broader than the local bridge requirement (P1)
`AndroidManifest.xml` sets `android:usesCleartextTraffic="true"`. The Android client intentionally connects to the bridge at `http://127.0.0.1:18950`, and that bridge requires a per-installation bearer token on every endpoint. Therefore, simply disabling all cleartext without a scoped loopback exception would break the local bridge. No matching `network_security_config.xml` was found at the inspected path in `main`.

Required remediation: retain HTTP only for the loopback bridge through a narrowly scoped network security policy; deny cleartext to external hosts; preserve bearer-token enforcement and redirect refusal. Verify with tests that provider API requests remain HTTPS.

### AUD-06 — QA acceptance criteria are inconsistent when dependencies are missing (P1)
`qa_gate.py` rejects video when ffprobe is unavailable, but audio can pass without ffprobe. Image dimensions are not checked if Pillow is missing, and visual-frame checks are reported as skipped while the asset still passes.

Required remediation: define mandatory checks per media type; fail closed for required structural validation; make optional visual heuristics explicit and visible to the caller. Add tests for missing Pillow/ffprobe/ffmpeg and corrupt files.

### AUD-07 — Free-provider eligibility and quota reporting need end-to-end proof (P2)
The inspected `task_router.py` explicitly filters automatic routing to models marked `free=True`. `provider_config.py` currently treats custom endpoints as non-free, and keeps Groq/Cerebras available for manual selection while marking their account-specific billing tier as unverified/non-free for Auto. Gemini uses a static free-model allowlist; OpenRouter discovery checks zero input/output pricing, but the later catalog path trusts cached `:free` model IDs and adds `openrouter/free` without a fresh price lookup. `usage_tracker.py` also contains static quota baselines that are not proof of a user's current provider quota.

This is a more careful baseline than an unrestricted fallback, but it still needs tests and freshness rules. Required remediation: preserve the free-only Auto invariant; revalidate cached OpenRouter pricing/model availability or expire the cache; ensure fallback never crosses to paid/credit routes; distinguish provider free-tier limits from unlimited service; test quota exhaustion, 401/403, 429, 5xx, timeout, and restart persistence.

### AUD-08 — Runtime bridge retains legacy package-path fallbacks (P1)
`studio-bridge.js` contains legacy `/data/user/0/com.agy/...` candidates for Python and PTY bridge lookup even though the Android package is `com.contentstudio.app`. Current-prefix candidates are tried first, but stale fallbacks increase ambiguity and can mask packaging/configuration defects.

Required remediation: remove stale hardcoded paths or make all runtime paths injected and verifiable; test cold install and upgrade paths.

### AUD-09 — QA and usage/config persistence need failure-path verification (P2)
`usage_tracker.py` writes JSON through a fixed `.tmp` path and swallows save errors. Baseline `provider_config.py` also writes through a fixed `.tmp` path, catches write failures, and returns `False`; `load_config()` silently substitutes defaults when the JSON is malformed. These behaviors can conceal persistence failures or overwrite recoverable configuration on a later save.

Required remediation: test interrupted writes, malformed JSON, concurrent writes, permissions, app restart, and storage-full behavior. Preserve recoverable corrupt files and surface a clear persistence error rather than silently defaulting.

### AUD-10 — Provider settings can report success when disk persistence failed (P1)
`engine/provider_config.py::apply_settings()` calls `save_config(cfg)` but ignores its boolean result, then returns `sanitized_settings(cfg)` as if the update succeeded. The bridge's `POST /api/settings/providers` handler returns HTTP 200 with `{status: 'ok', ...saved}` whenever the Python command exits normally. Since `save_config()` catches write errors and returns `False` rather than raising, the UI can receive a success response even though provider settings/API keys were not persisted.

Required remediation: propagate the save result; fail the command and bridge response when persistence fails; reload the saved file before reporting success; add tests that simulate permission denied, disk full, and atomic replace failure.

## 3. Review of existing draft PR changes

### PR #1
The inspected diff attempts to add canonical ZIP entry checks, symlink target validation, remove insecure APT configuration and preserve HTTPS, correct FFmpeg/FFprobe lookup via `PREFIX`, and make ffprobe mandatory for audio as well as video.

However, the bootstrap loop still catches symlink creation/validation exceptions and continues. The inspected patch does not add archive expansion limits. The QA patch does not make Pillow-based image decoding/dimensions mandatory. These gaps mean the draft is not sufficient to close AUD-01, AUD-02, or AUD-06. No test result was available to validate it.

### PR #2
The inspected diff attempts to disable global cleartext and introduce a network security config, tighten provider free-model allowlists and key-file permissions, and disable unsafe CLI execution by default.

However, the referenced `network_security_config.xml` was not present at the inspected `main` path; the PR changed-file list includes it, so its branch content must be inspected before judging whether the manifest reference resolves. Provider model IDs and free-tier status require live authoritative verification; a static allowlist alone does not prove that a model remains free or available. The CLI opt-in and workspace checks also need path/symlink and execution-sandbox review. No tests were run.

### Positive control observed — local bridge authentication
`LinuxRuntimeManager` creates a random per-installation bridge token in Android `noBackupFilesDir`, sends it as a bearer token, restricts the HTTP client URL to `127.0.0.1:18950`, and disables redirects. `bridge-auth.js` uses constant-time token comparison and the bridge checks authorization before routing requests. This is a useful existing security boundary; it still requires runtime tests and review of media URL token exposure.

### AUD-11 — Provider and media API keys are stored unencrypted at rest (P2)
`provider_config.py` persists provider keys directly in `config/providers.json`. The bridge also persists Pexels/Pixabay keys as plaintext JSON in `.cache/media_keys.json`. The paths are within the app's private runtime storage as configured, and Android backup is disabled in the inspected manifest, which limits exposure to other ordinary apps; however, the secrets are not encrypted at rest and storage permissions/retention are not yet verified across all runtime layouts.

Required remediation: use Android Keystore-backed encryption or a narrowly scoped encrypted secret store; ensure secrets never enter logs, crash reports, backups, or exported workspace files; test migration of existing keys without losing configuration.

## 4. UI and bridge flow map (initial inventory)

### Android navigation shell
`MainActivity.kt` starts the runtime setup and displays `SetupScreen` until `LinuxRuntimeManager.isReady`; afterward it mounts `AppShell`. The inspected `AppShell.kt` route switch maps these screens:
- Home → Chat (prompt handoff), Workspace details, Settings.
- Workspace list → Workspace details.
- Workspace details → Project board, Voiceover, Chat.
- Gallery.
- Settings → AI keys, Runtime settings, Extensions.
- Chat → Project board, Extensions, Settings.
- Project board → Voiceover or Agent/workspace.
- Voiceover, AI keys, Runtime settings, Extensions.

The bottom navigation exposes Home, Workspace, and Gallery. Back behavior and sticky workspace state are implemented in the shell. This confirms the navigation shell is real Compose navigation rather than a static screen mock; it does **not** prove each screen control is correctly wired or each feature works end-to-end. Individual screen controls and their repository/API calls remain to be traced.

### Local bridge request boundary
The Node bridge listens only on `127.0.0.1:18950`. The request handler checks the per-installation bearer token before dispatching any endpoint. The Android client also rejects non-loopback/non-bridge URLs and refuses redirects. Media stream/thumbnail GET requests are the only routes that may carry the token in the query string. These controls reduce network exposure, but the media URL lifecycle and log/referrer exposure still need tests.

### Endpoint families observed in `studio-bridge.js`
- Health, channels, channel DNA extraction.
- Workspaces, workspace project/files, render start/status, pattern save/apply, voice-duration sync, publish kit.
- Patterns and media library.
- Sessions and chat streaming/cancellation.
- AI model catalog, provider test/status/login, model refresh, provider settings.
- Attachment upload.
- Media config/search/download and yt-dlp update.
- Project/global memory read/write/delete.
- Skills and MCP extension listing.
- Gallery/media index, stream, thumbnail and delete.
- Project listing/deletion aliases, TTS, audio mastering.

Endpoint presence only establishes routing code exists. Request/response contracts, screen callers, backend invocation, path isolation, error propagation, and persisted results still need per-flow verification.

## 5. Not yet audited

The following remain open and are required before Phase 0 can be called complete:
- Full screen/navigation inventory and whether every visible control has a real handler.
- UI → JS bridge → HTTP endpoint → Python engine mapping, including request schemas and error propagation.
- Chat/session creation, streaming, cancellation, context persistence, and restart recovery.
- Provider key entry, storage, redaction, model verification, routing, free-only enforcement, and fallback behavior.
- Project/workspace isolation and path confinement across all file operations.
- Image, audio, TTS, stock retrieval, video assembly, render, export and gallery flows.
- Authentication/authorization boundaries for local bridge endpoints.
- Test inventory, CI workflow configuration, and actual test execution.
- README/product claims versus shipped and working functionality.

## 6. CI evidence (GitHub Actions history)

Inspected workflow file `.github/workflows/engine-tests.yml` and recent Actions runs on `main`:
- Run #77 (commit `4f4f39da`): failed in Python unit tests; Android Kotlin compile passed.
- Run #78 (commit `1f5facad`): failed in Python unit tests; Android Kotlin compile passed.
- Run #79 (commit `741e797d`): failed in Python unit tests; Android Kotlin compile passed.
- Run #80 (commit `13d5a947`): failed in Python unit tests; Android Kotlin compile passed.
- Run #81 (commit `a3c24864`): passed both jobs. Python suite reports 49 tests passed; bridge JavaScript syntax/auth contract passed; Android Kotlin compile passed.

The inspected logs show the #80 failure was a brittle, case-sensitive test assertion: it expected the display string `Pollinations`, while the production error text contained the normalized provider ID `pollinations`. The same test passed in #81 after the assertion was made case-insensitive. This specific red CI streak is therefore evidenced as a test assertion mismatch, not proof that the paid-provider fallback was triggered. Other functional defects remain independent and are not cleared by this green run.

Important coverage limitation: `engine-tests.yml` runs Python unit tests, Node syntax/auth tests, and Kotlin compilation. The repository tree currently contains 9 Python test modules and 1 Node test file, but no `android/app/src/test/` or `android/app/src/androidTest/` test sources. It does not install the app on a device/emulator, exercise real provider requests, render media end-to-end, or verify persisted state after process death. The workflow also triggers only when selected source paths change; changes limited to docs do not run it.

The APK workflow `.github/workflows/build-apk.yml` is manual-only (`workflow_dispatch`) and packages a debug APK. Its presence is not evidence that a usable product build has passed functional QA.

## 7. Verification status

- Repository source inspection: partial.
- Draft PR diff review: partial.
- Automated tests: not run.
- Android build/install: not run.
- End-to-end workflows: not run.
- Production fixes: none applied.
- Audit document update: added bridge-auth architecture, refined the cleartext finding to account for loopback HTTP, confirmed provider-settings persistence false-success behavior, mapped the first navigation/endpoint inventory, refined free-only routing assessment, identified plaintext API-key persistence, and recorded recent CI outcomes plus test inventory/coverage limitations.
- Main branch: unchanged by this audit note.
- APK/build: intentionally deferred.

**Phase 0 remains IN PROGRESS. Do not start Phase 1 or declare any finding fixed until the remaining audit and evidence-based verification are complete.**
