# Fase 0 — Audit Repository (Progress Update)

- Repository: `vinzhy80/Ghjs`
- Baseline audit: `main`
- Audit working branch: `phase-0/audit-progress`
- Date: 2026-12-07
- Status: **STATIC SOURCE AUDIT DELIVERABLE RECORDED; PHASE 0 OVERALL STILL IN PROGRESS**
- This document records static source inspection plus separately verified GitHub Actions evidence. No on-device runtime, app-install, provider API, media-generation, or end-to-end integration tests have been executed by this audit.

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
`studio-bridge.js` contains legacy `/data/user/0/com.agy/..` candidates for Python and PTY bridge lookup even though the Android package is `com.contentstudio.app`. Current-prefix candidates are tried first, but stale fallbacks increase ambiguity and can mask packaging/configuration defects.

Required remediation: remove stale hardcoded paths or make all runtime paths injected and verifiable; test cold install and upgrade paths.

### AUD-09 — QA and usage/config persistence need failure-path verification (P2)
`usage_tracker.py` writes JSON through a fixed `.tmp` path and swallows save errors. Baseline `provider_config.py` also writes through a fixed `.tmp` path, catches write failures, and returns `False`; `load_config()` silently substitutes defaults when the JSON is malformed. These behaviors can conceal persistence failures or overwrite recoverable configuration on a later save.

Required remediation: test interrupted writes, malformed JSON, concurrent writes, permissions, app restart, and storage-full behavior. Preserve recoverable corrupt files and surface a clear persistence error rather than silently defaulting.

### AUD-10 — Provider settings can report success when disk persistence failed (P1)
`engine/provider_config.py::apply_settings()` calls `save_config(cfg)` but ignores its boolean result, then returns `sanitized_settings(cfg)` as if the update succeeded. The bridge's `POST /api/settings/providers` handler returns HTTP 200 with `{status: 'ok', ..saved}` whenever the Python command exits normally. Since `save_config()` catches write errors and returns `False` rather than raising, the UI can receive a success response even though provider settings/API keys were not persisted.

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

## 5. Runtime and integration evidence not available in this audit

The following are explicit verification limits and acceptance requirements for later implementation/QA phases; they are not being represented as completed runtime tests:
- Runtime interaction of every visible control and every screen state. All 23 Android screen source files were statically reviewed, including a scan for placeholder/TODO markers and empty click handlers, but no control was exercised on a device.
- Full dynamic request/response contract for every Bridge endpoint, especially endpoints not covered by existing unit tests.
- Chat/session creation, streaming, cancellation, context persistence, and restart recovery under real process/network/storage failures.
- Provider key entry, live model verification, quota exhaustion, free-only routing and fallback behavior against real provider responses.
- Project/workspace isolation and path confinement with real symlink, race, corrupt-file and permission-denied fixtures.
- Image, audio, TTS, stock retrieval, video assembly, render, export and gallery flows using real media and storage.
- Authentication/authorization behavior under runtime tests, including token loss, expiry-like states and stream URL handling.
- Device installation, cold start, Android background/foreground lifecycle, process death and recovery.
- User-facing README/product claims have been checked; the documentation gap is recorded in AUD-56.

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

- Repository source inspection: completed at static level for the repository inventory and principal Android → Bridge → Python → provider/media/render flows; feature readiness is summarized in Section 22.
- Draft PR diff review: partial.
- Automated tests: GitHub Actions run #81 on the audited main commit passed (49 Python unit tests and 4 Node bridge-auth tests); no local test suite was executed by this audit.
- Android Kotlin compile: passed in GitHub Actions run #81; APK packaging, installation and device runtime validation were not run.
- End-to-end workflows: not run.
- Production fixes: none applied.
- Audit document update: records source findings AUD-01 through AUD-58, CI evidence and coverage limits. The document remains a living audit record; no production fix is claimed.
- Main branch: unchanged by this audit note.
- APK/build: intentionally deferred.

**Phase 0 static repository audit is COMPLETED. Phase 1 has not started. Do not merge or implement the recorded production fixes until the user explicitly approves Phase 1. No finding is marked fixed. Runtime/device and end-to-end verification remain mandatory in later QA.**


## 8. Production pipeline audit — static source findings

Files inspected on `main`: `engine/build.py`, `engine/director.py`, `engine/operator.py`, `engine/assets/router.py`, `generate_worker.py`, `clip_worker.py`, `graphic_worker.py`, `stock_worker.py`, `local_worker.py`, and `qa_gate.py`. This is static inspection; no worker was executed and no media was rendered.

### AUD-12 — Director silently substitutes a different media source (P1)

In `engine/director.py::apply_hard_guardrails()`, a segment source that does not match any inspected media is not rejected. The code falls back to `media_specs[idx % len(media_specs)]`. Matching also accepts basename equality or substring inclusion (`m["filename"] in src`), which can select an unintended file when names overlap. This can silently change the visual content of a scene while still producing a structurally valid plan.

Required remediation: require an unambiguous canonical-path match; reject missing/ambiguous sources and report the affected scene; never substitute another asset by index unless the user explicitly chooses that behavior. Add tests for unknown paths, duplicate basenames, substring collisions, and empty media lists.

### AUD-13 — Clip worker reports success when FFmpeg normalization is skipped (P1)

In `engine/assets/clip_worker.py::_normalize_clip()`, when FFmpeg is unavailable, the raw downloaded file is copied to the requested output path and the function returns success with the message that it was copied unchanged. The caller then returns `status: ok`. The router's QA gate checks media kind, minimum size, stream/duration and minimum dimensions, but does not enforce the project's target aspect ratio or resolution. Therefore a raw clip can be accepted even though the requested crop/blur-fill, 1080p normalization, 30 fps, audio policy, or codec settings were not applied.

Required remediation: fail the normalization stage when FFmpeg is required by the project contract; alternatively make a clearly labelled degraded mode that verifies and reports every unmet output property and requires explicit acceptance. Add tests with FFmpeg absent and with mismatched source aspect/resolution.

### AUD-14 — Director can continue after AI planning failure using a synthetic empty plan (P1)

In `engine/director.py::create_plan_pipeline()`, an exception from `route_call()` is converted to raw response `"{}"`; malformed JSON is also converted to an empty dictionary. The pipeline then invokes hard guardrails and self-healing rather than immediately preserving a clear provider failure. If source media exists, guardrails may construct a fallback plan from those media and the system can proceed without a successful AI-generated plan. This makes the actual outcome ambiguous: a provider failure can become an apparently successful automatic plan.

Required remediation: distinguish provider failure from malformed model output and from a valid plan; expose degraded/manual fallback explicitly in the result and UI; do not label the output as AI-generated when the model call failed. Test timeout, quota exhaustion, invalid JSON, empty media and successful deterministic fallback separately.

### AUD-15 — Stock and image downloads have no bounded streaming limit (P2)

In `engine/assets/stock_worker.py::_download()`, the complete HTTP response is read into memory before it is written to disk. `generate_worker.py::_download_bytes()` uses the same unbounded `resp.read()` pattern for generated image responses. The stock CLI path in `engine/fetch.py` also reads the complete response before writing. These paths have timeouts but no explicit maximum content length or streaming byte cap. Large or unexpectedly sized responses can cause memory pressure or storage exhaustion, particularly on lower-memory Android devices.

Required remediation: stream in bounded chunks to a temporary file; enforce maximum bytes and content type; check Content-Length when present but do not rely on it; delete partial files on failure; atomically rename only after validation. Add oversized-response, interrupted-download and low-storage tests.

### AUD-16 — Stock worker can silently lose anti-duplicate state (P2)

In `engine/assets/stock_worker.py::mark_used()`, updates to `used_assets.json` are written directly to the final file and all write exceptions are swallowed. A crash or write failure can leave truncated JSON or silently disable the project's anti-duplicate history. `load_used()` then returns an empty list on malformed JSON, so later scenes can reuse previously selected assets without warning.

Required remediation: use atomic writes with unique temporary files, preserve malformed state for recovery, surface persistence failure to the router, and test interrupted/concurrent updates.

### Pipeline behavior and boundaries observed

- `director.py` inspects input media, reads workspace/reference DNA, calls the AI router, applies hard guardrails, writes `plan.json` and `contract.json`, then invokes preflight validation/self-healing.
- `run_self_healing_validation()` can call the AI router again and rewrites `plan.json`; failures are returned after the retry limit.
- `assets/router.py::resolve_scene()` supports explicit fallback chains and default source-type routing, checks existing checkpoints, runs a worker, then invokes the shared QA gate. A worker result marked `ok` is not itself sufficient; QA can still reject it.
- Clip fallback can reach graphic generation; stock fallback can reach image generation. Explicit fallback-chain steps not equal to `graphic`, `local`, `stock`, or `generate` are routed to the clip worker by the final `else` branch. This needs schema validation so misspelled/unknown chain entries are rejected rather than interpreted as clip.
- `qa_gate.py` rejects video if ffprobe is unavailable, but permits audio to pass without ffprobe. Image dimension/decode checks are skipped when Pillow is unavailable; frame heuristics are also optional. This corroborates AUD-06.
- `clip_worker.py` uses a fixed per-scene temporary filename under `.clip_tmp`; simultaneous retries/renders for the same project and scene may collide. This is a concurrency risk requiring a separate runtime test.
- `stock_worker.py` selects Pexels/Pixabay only when keys exist and otherwise attempts Wikimedia. The stock source path is not wholly dependent on paid APIs, but successful availability, licensing metadata and actual fallback behavior still require integration verification.

### Scope and verification update

Still not verified: the complete `operator.py` tool execution path and sandbox boundaries; all bridge-to-engine request/response mappings; render process lifecycle/cancellation/recovery; final output validation and atomic promotion; concurrent scene/render behavior; provider quota/fallback in live calls; and real Android end-to-end behavior. Static source inspection alone cannot establish that these workflows succeed on a device.


## 9. Agent operator and tool execution audit — static source findings

Files inspected on `main`: `engine/operator.py` including `CORE_TOOLS`, `execute_local_tool()`, `execute_autonomous_agent()`, tool dispatch, history persistence, and slash-command routing. No agent request was executed.

### AUD-17 — File tools permit arbitrary absolute paths and lack root/symlink confinement (P1)

The local agent exposes `ls_dir`, `read_file`, `write_file`, and `delete_path`. Their handlers accept absolute paths directly; relative paths are joined to `get_root_dir()` and normalized with `abspath()`, but there is no canonical containment check against the permitted root. There is also no explicit symlink resolution/containment check. Consequently, a tool call can target files outside the intended ContentStudio workspace/root, subject to the Android process's filesystem permissions. The delete tool can recursively remove a directory with `shutil.rmtree()`; the write tool can overwrite an existing file.

This is especially important because the tools are exposed to an autonomous LLM loop, and tool calls can be influenced by untrusted prompt content or imported project material.

Required remediation: define separate allowlisted roots and operations; reject absolute paths unless explicitly authorized; resolve real paths and enforce containment after symlink resolution; deny sensitive runtime/config/secret paths; require explicit user confirmation for destructive operations; add traversal, symlink, absolute-path, overwrite and recursive-delete tests.

### AUD-18 — Render preparation does not enforce its own validation precondition (P1)

The `prepare_render` handler only resolves the supplied path, stores it in session as `last_plan_path`, and returns a `[RENDER_READY]` marker. It does not check that the file exists, parse its JSON, call `validate_plan`/ `validate_plan_file`, or verify that the plan belongs to the active/authorized workspace. The tool schema description says the path must be a 100%-validated plan, but that is descriptive text rather than an enforced condition.

Required remediation: validate the exact file immediately before creating an Action Card; enforce workspace ownership and canonical path confinement; persist a validation fingerprint/hash and invalidate it if the plan changes; do not expose a render action on failure. Test nonexistent, malformed, modified-after-validation, and cross-workspace plans.

### AUD-19 — Plan validation can return success after persistence failure (P1)

The `validate_plan` handler mutates output settings, attempts to write the plan file, and silently ignores any exception from that write. It then calls `engine.build.validate_plan(plan_dict, target_p)` using the in-memory object. A valid in-memory object can therefore produce the success message `Preflight validation SUKSES 100%` even though the updated plan was not persisted to disk. This is distinct from AUD-10, which concerns provider settings persistence.

Required remediation: fail immediately on write failure; use atomic write/replace; reload the exact saved file and validate the reloaded content; report success only after persistence and validation both succeed. Add permission-denied, disk-full, replace-failure and stale-file tests.

### AUD-20 — Unhandled tool exceptions can abort an agent turn (P1)

In `execute_autonomous_agent()`, calls to `call_mcp_tool()` and `execute_local_tool()` are not enclosed in a per-tool exception boundary. The outer AI-router call is caught, but an exception thrown by an individual local or MCP tool can escape the agent loop before a structured tool result is appended. This risks a failed request with incomplete step reporting and inconsistent session/history state.

Required remediation: catch exceptions around each tool invocation; return a structured error to the model and UI; continue or stop according to an explicit policy; always finalize session/history state; ensure errors and secrets are redacted. Add tests for local filesystem exceptions, MCP timeout/transport errors, malformed tool arguments and callback exceptions.

### Additional operator observations

- Tool-call execution is sequential within the returned `tool_calls` list, but the implementation does not enforce a per-call confirmation policy for destructive tools such as `delete_path`; the system prompt's natural-language approval protocol is not an authorization boundary.
- The agent loop caps model iterations at `MAX_AGENT_STEPS = 12`, but it does not impose a separate aggregate execution budget for all tools within one iteration. A model response may contain multiple tool calls; expensive operations can therefore accumulate in one turn.
- The agent's top-level return uses `status: "ok"` even when the router failed and `final_reply` contains an error message. Consumers must inspect nested text/steps rather than relying on the top-level status. This requires tracing the bridge/UI interpretation before classifying it as a user-visible defect.
- Tool output classification marks an error only when the returned text begins with `[ERR`; other failure formats or structured objects may be classified as done. This is fragile and should be replaced with typed result objects.
- `prepare_render` creates the action card after the handler returns, regardless of whether the supplied plan path exists or is valid. This corroborates AUD-18.

### Updated audit boundary

The operator's filesystem tool surface is now mapped at source level, but the complete UI caller-to-bridge contract, MCP trust/consent model, project path confinement across `studio_cli.py` and all workers, and runtime behavior remain unverified. Do not treat these findings as runtime reproductions or fixes.


## 10. Python CLI ↔ authenticated bridge integration — confirmed contract mismatch

### AUD-21 — Master CLI bridge requests omit the mandatory bearer token (P1)

The bridge request handler in `studio-bridge.js` authorizes every endpoint before routing and returns HTTP 401 when a valid bearer token is not supplied (or 503 if the bridge token is not configured). The token is captured by `bridge-auth.js` from `CONTENT_STUDIO_BRIDGE_TOKEN` and then deleted from `process.env` so child processes cannot inherit it.

However, `engine/studio_cli.py::call_bridge()` constructs requests with only the `Content-Type: application/json` header; it does not attach an Authorization bearer token. Its exception handler also converts every failure, including HTTP 401, into `None`. Therefore, calls from the Master CLI to bridge endpoints such as workspace/channel APIs cannot authenticate under the inspected production contract. Some commands then silently fall back to direct filesystem operations, which can make the CLI appear to succeed while bypassing bridge-side behavior and UI state synchronization; other bridge-dependent operations may be unavailable.

This is a source-level contract contradiction, not a runtime reproduction. It is strongly supported by the bridge auth gate, token deletion from the child-process environment, and the complete request-header construction in `call_bridge()`.

Required remediation: define a secure internal IPC/auth design that does not expose the bridge secret to arbitrary child processes. Options include a narrowly scoped authenticated local client with a capability token passed only to the intended CLI process, or a dedicated internal IPC channel. Do not weaken the bridge's global authentication requirement. Stop swallowing 401/403 as generic `None`; return structured transport/auth errors and do not silently switch to a divergent persistence path. Add integration tests for authenticated Android requests, internal CLI calls, missing/invalid token, and fallback behavior.

### Additional bridge/CLI contract notes

- The bridge token is intentionally removed from the Node process environment after capture, so simply inheriting `process.env` in a child is not a valid fix.
- The Python CLI's `call_bridge()` catches all exceptions and returns `None`, making authentication failures indistinguishable from a bridge that is offline.
- The CLI project create/delete commands proceed with direct filesystem mutations even if the bridge request failed; this can bypass bridge validation, state updates and endpoint-specific behavior. This is a separate consequence of AUD-21 and should be covered by integration tests.
- The bridge has process-level `uncaughtException` and `unhandledRejection` handlers that log errors. Their presence is not evidence of request-level recovery; individual endpoint and child-process failure behavior still needs testing.


## 11. Android API client, runtime readiness and repository state audit

Inspected on `main`: `StudioApiClient.kt`, `LinuxRuntimeManager.kt`, `StudioRepository.kt`, `ChatController.kt`, and the bridge's `studioPythonEnv()` / `handleHubChat()` implementation. These checks refine AUD-21 and add three source-level findings.

### AUD-21 refinement — Confirmed on the primary chat execution path

The primary Android chat request authenticates correctly: `LinuxRuntimeManager.sendChatStream()` uses `openBridgeConnection()`, which attaches the per-installation bearer token. The bridge then starts `engine/operator.py` through `handleHubChat()`. However, that child is launched with `studioPythonEnv()`, which spreads `getAntigravityEnv(false)`; the bridge token has already been deleted from `process.env`, and `studioPythonEnv()` does not add it back. The Python operator's `call_bridge()` also sends only `Content-Type`, not Authorization. Thus the Android → bridge → operator path authenticates at ingress, but an operator tool's subsequent Python → bridge call cannot authenticate. This confirms the defect on the primary agent flow, not merely a standalone CLI path.

### AUD-22 — Workspace path containment check accepts sibling-prefix escapes (P1)

In `LinuxRuntimeManager.readWorkspaceTextFile()` and `deleteWorkspaceFile()`, the canonical target path is checked with `targetFile.path.startsWith(wsDir.path)`. This is not a path-component boundary check. If the active workspace directory is `../workspaces/project`, a canonical target such as `../workspaces/project-backup/secret.txt` still starts with the string `../workspaces/project` and can pass the check. A relative path containing `./project-backup/secret.txt` can therefore cross into a sibling workspace whose name shares the prefix. The helper is used by UI-facing workspace file operations; the actual caller reachability and exploitability still need runtime/integration testing.

Required remediation: compare canonical `Path` objects using `target.toPath().startsWith(root.toPath())` after resolving symlinks, and reject targets equal to disallowed roots; apply the same shared guard to every read/write/delete/import helper. Add tests for sibling-prefix names, `.`, symlink escapes, root equality and normal nested files.

### AUD-23 — Runtime setup can report readiness while required production capabilities are absent (P2)

In `LinuxRuntimeManager.startSetup()`, missing FFmpeg only produces a warning and setup continues to `_isReady = true` after bridge health succeeds. The edge-tts installation command's exit status is not checked; the code appends `edge-tts terverifikasi` after `runInPrefix()` returns even when the package install command may have failed. The bridge does have a later `ensureEdgeTts()` check/auto-install path, so this is not proof TTS is permanently unavailable. It does mean the setup log and generic ready state do not accurately communicate which production capabilities are actually installed and usable. Render can be offered even when FFmpeg is missing.

Required remediation: separate runtime/bridge readiness from capability readiness; explicitly probe FFmpeg/ffprobe and Edge TTS imports/voice invocation; show feature-specific unavailable/degraded states; do not label an unchecked install as verified. Test clean install, offline install, package-manager failure, missing ffmpeg and later recovery.

### AUD-24 — Model selection updates client state even when server save fails (P1)

In `StudioRepository.setActiveModel()`, the result of `StudioApiClient.postBlocking('/api/settings/providers', payload)` is not checked before updating `_modelsState` and `ChatController.setHubSelection()`. The bridge endpoint can return HTTP 500 with `status: error` if the settings save fails. `StudioApiResponse.isOk` would detect that failure, but this method ignores it and still presents the requested provider/model as active until a later asynchronous refresh may correct the display. In the meantime, the next chat can use the local selection while persisted server settings remain different.

Required remediation: mutate client state only after a successful persisted response; reload authoritative settings before committing the selection; preserve the previous selection and surface a clear error on failure. Add tests for HTTP 500, JSON `status:error` on 200, disk-full and success.

### Additional Android client behavior

- `StudioApiClient` correctly centralizes authenticated requests and rejects redirects via `openBridgeConnection()`; the primary chat request also handles HTTP 401 explicitly.
- Several lower-level convenience functions in `LinuxRuntimeManager` catch exceptions and return `false`, `null`, or empty lists. This is acceptable only if callers preserve and display the error; otherwise it collapses offline, unauthorized, empty and malformed-response states into the same UI state. Need trace individual screens before classifying each as a separate defect.
- `ChatController.sendMessage()` correctly keeps separate state/jobs/connections per session and stops only the selected session. However, if the SSE stream closes without a terminal event, it calls `onDone("")`; this can turn an interrupted/truncated stream into a normal completion with the fallback text `Selesai tanpa output teks.`. The server watchdog usually emits an error first, but disconnect and abrupt process-exit cases need a dedicated integration test before classifying this as an additional finding.
- `StudioRepository.refreshRuntime()` treats any non-null health JSON as bridge-ready even if its status is not `ok`; because the health helper returns a JSON body for non-2xx HTTP responses rather than throwing, this readiness predicate should be tightened to require `status == ok`. This is a candidate UI-state defect requiring a test with a non-2xx health response.


## 12. UI state and user-visible operation audit

Inspected on `main`: `VoiceoverScreen.kt`, `GalleryScreen.kt`, `SettingsModelSection.kt`, `StudioRepository.kt`, and the relevant Android runtime methods. Source inspection only; no device interaction or runtime reproduction.

### AUD-25 — Runtime readiness accepts any non-null health response (P1)

In `StudioRepository.refreshRuntime()`, `bridgeReady` is computed as `health?.optString("status") == "ok" || health != null`. The second condition makes the first status check ineffective for every non-null JSON response. If the health endpoint returns an error payload, degraded status, or other non-`ok` JSON, the repository still records `bridgeReady = true`. This can cause UI surfaces to report a working bridge when the bridge health contract says otherwise.

Required remediation: readiness must require a successful HTTP response and the exact expected health status plus required capability checks; preserve error details in `lastError`. Add tests for `status=ok`, `status=error`, missing status, malformed JSON, HTTP 401/500 and timeout.

### AUD-26 — Voiceover reports audio deletion success without checking filesystem result (P1)

In `VoiceoverScreen.kt`, the audio-list Delete action calls `item.file.delete()`, ignores the returned Boolean, unconditionally sets `statusMessage = "File $name deleted"`, then refreshes the list. If deletion fails because of permissions, a locked/open file, storage error or path mismatch, the UI still reports success. The subsequent refresh may leave the file visible, contradicting the success message.

Required remediation: check the deletion result and/or use a backend delete endpoint that returns a structured result; only show success after verifying the file is absent. Show a failure reason and retain the item on failure. Add tests for successful deletion, permission denied, nonexistent file and refresh failure.

### AUD-24 refinement — Provider selection is optimistic before persistence

In `SettingsModelSection.selectProvider()`, the UI immediately updates `StudioSettings.autoMode` and `ChatController.setHubSelection()` before calling `StudioRepository.setActiveModel()`. The repository method itself does not check `res.isOk` before updating `_modelsState` and chat selection. Thus a server persistence failure can leave three local state holders showing the requested provider even though the server did not save it. The later asynchronous refresh is not an immediate transaction rollback and can fail independently.

Required remediation: use one authoritative selection state; persist first; update UI/chat state only after confirmed success; restore previous selection and surface the error otherwise. Test save failure and refresh failure.

### UI areas reviewed and remaining coverage

- Chat screen: session initialization, workspace switcher, draft prompt auto-send, attachment upload fallback, streaming state and session history. The attachment path falls back to a local cached path when bridge upload fails; this behavior needs end-to-end verification that the Python operator can access that exact path and that user-visible attachment state distinguishes uploaded from merely cached.
- Gallery screen: list/filter/album state is populated from `StudioRepository.refreshGallery()`; a complete audit of asset detail actions, open/share/delete, and path ownership is still pending.
- Voiceover screen: TTS and audio mastering inspect the returned `status == "ok"` before showing success. Voice profile save also checks returned status. Local audio deletion is the confirmed false-success defect above.
- Settings model screen: provider test and key test have result-aware status messages, but provider selection is optimistic as described in AUD-24.
- Extensions screen: skill and MCP lists are read from runtime methods; a deeper audit of MCP configuration, consent, tool execution and extension install/update lifecycle remains pending.
- Home, Project Board, workspace details, settings subsections, setup and routing screens still require complete action-to-endpoint mapping. No claim is made that the UI audit is complete.


### AUD-27 — Home attachment picker queues a content URI as if it were a backend file path (P1)

In `HomeScreen.kt`, the attachment picker uses `ActivityResultContracts.GetContent()` and directly calls `ChatController.addAttachment(uri.toString())`. In contrast, the Chat screen's attachment picker explicitly calls `uploadHubAttachment()` and, if that fails, copies the URI into the app's local attachment cache before adding the resulting path. `ChatController.sendMessage()` forwards pending attachment strings unchanged through `LinuxRuntimeManager.sendChatStream()`; the bridge then passes those strings as `--file` arguments to the Python operator. A `content://..` URI is not a filesystem path readable by the Termux/Python process. Therefore attachments selected from Home can be forwarded in a form the agent cannot open, while attachments selected from Chat use a different path preparation flow.

Required remediation: route Home attachments through the same upload-or-copy pipeline as Chat; do not enqueue a URI string unless the bridge explicitly supports Android content URIs. Show a visible upload/import failure instead of silently queuing a broken reference. Add tests for image, video, denied URI permission, upload failure/local cache fallback and the final path being readable by the Python process.

### AUD-28 — Project Board file deletion removes UI item without verifying disk deletion (P1)

In `ProjectBoardScreen.kt`, the workspace file dialog's Delete action calls `f.delete()`, ignores the Boolean result, removes the item from the in-memory `rawFiles` list and reports `"File deleted"` unconditionally. This can make the file disappear from the current dialog even though it remains on disk; a later refresh can make it reappear. This is a separate user-facing path from the Voiceover audio deletion issue (AUD-26).

Required remediation: use a single guarded delete operation with canonical workspace containment and a structured result; update local state only after confirmed deletion; refresh from the authoritative file index and show failures. Add tests for normal deletion, permission/storage failure, path traversal/symlink escape and refresh after failure.


## 13. MCP extension visibility and render polling audit

Inspected on `main`: `ExtensionsScreen.kt`, `LinuxRuntimeManager.kt`, `studio-bridge.js`, `engine/mcp_client.py`, `ProjectBoardScreen.kt`, and render status API wrappers. Static source inspection only; no live MCP server or render job was executed.

### AUD-29 — MCP extension screen does not show the MCP configuration used by the agent (P1)

The Android Extensions screen loads MCP entries from `GET /extensions/mcp`. That bridge endpoint calls `listMcpServers()`, which scans only Gemini/Antigravity configuration locations (`~/.gemini/config/mcp_config.json` and `~/.config/antigravity/mcp_config.json`) and, as a fallback, folders under `~/.gemini/antigravity-app/mcp`. It labels any server record as `Configured` and any discovered directory as `Ready` without a connection/handshake/tool-discovery probe.

The production agent uses a different configuration source: `engine/mcp_client.py::get_mcp_config_path()` reads `/sdcard/ContentStudio/mcp.json` when writable, otherwise `mcp.json` under `get_root_dir()`. The agent then reads its `servers` map, filters `enabled`, performs MCP `initialize`/ `tools/list`, and calls tools from that configuration. The Android screen therefore does not display the configuration that actually controls the agent's MCP tool availability. It also provides no add/edit/delete/enable controls or connection test; it is a read-only inventory of separate Antigravity/Gemini locations. A user can have active agent MCP servers that are invisible in this screen, or see entries labelled configured/ready that are not reachable by the agent.

Required remediation: expose one authoritative MCP configuration API backed by the exact configuration store used by `engine/mcp_client.py`; implement safe add/edit/delete/enable flows with validation and secret handling; expose distinct configured, disabled, reachable, tools-discovered and error states based on actual probes. Do not label a folder as ready or a JSON entry as connected. Add integration tests proving UI configuration changes affect the next agent tool discovery and that unreachable/invalid servers are reported accurately.

### AUD-30 — Render status polling ignores every polling failure and can leave the UI stuck indefinitely (P2)

In `ProjectBoardScreen.kt`, while `isRendering` is true, a `LaunchedEffect` polls `LinuxRuntimeManager.getRenderStatus(workspaceName)` every second. The UI updates progress and clears `isRendering` only inside `res.onSuccess { .. }` for terminal `done` or `error` states. The `onFailure` branch is absent. `getRenderStatus()` explicitly returns `Result.failure` when the bridge request throws or the response is invalid. Consequently, repeated bridge disconnects, HTTP/API failures or malformed status responses are silently ignored and the screen can remain indefinitely in “Proses Render Berjalan” with no visible explanation or recovery action, even though status cannot be obtained.

Required remediation: distinguish transient polling failures from terminal render failures; show a visible “status unavailable / reconnecting” state, apply bounded retry/backoff and a terminal timeout/recovery path; allow status refresh without starting a duplicate render. Preserve the last known job ID/state so navigation or process recreation does not falsely reset the render. Add tests for transient outage then recovery, persistent 401/500, malformed JSON, completed job after reconnect and app navigation during render.

### Additional coverage notes

- `StudioAssetSheet` currently shows only asset metadata (name, type, size, modified time, workspace and path); it has no preview/open/share/delete actions. This is recorded as a product-capability gap for follow-up prioritization, not a confirmed defect until the intended gallery action contract is finalized.
- The Extensions screen's list methods collapse bridge/API exceptions into empty lists. The current empty state can therefore be indistinguishable from “no extensions configured”; add explicit loading/error/empty states as part of the MCP screen remediation.
- The render flow does include a one-second status polling loop and handles explicit `done`/`error` responses; AUD-30 is specifically the missing failure/recovery path, not a claim that polling is absent.

Updated audit boundary: MCP UI-to-agent configuration parity and render status error handling are now mapped at source level. No runtime MCP handshake, agent tool call, or video render has been executed. Settings subpages, setup lifecycle, complete project CRUD, gallery media operations, and remaining bridge endpoint contracts still require coverage.


### AUD-31 — Save Script writes directly to disk without failure handling or atomic persistence (P2)

In `ProjectBoardScreen.kt::saveScriptContent()`, the Save Script action launches an IO coroutine, calls `mkdirs()` without checking its result, then calls `File.writeText(scriptText)` directly. It does not catch filesystem exceptions, verify the written file, use a temporary file/atomic replacement, or expose a failure state. The success message is posted only after `writeText` returns, so the code does not explicitly claim success after a thrown write; however, permission errors, storage exhaustion or directory creation failure escape the coroutine and leave the user without a controlled save error/recovery path. A direct write also risks truncating the previous script if the process or storage operation fails mid-write.

Required remediation: move script persistence behind a shared workspace-safe repository operation; verify directory creation and canonical workspace containment; write to a unique temporary file, flush/close and atomically replace; reload/verify the saved content before reporting success; catch and surface failures without discarding the editor contents. Add tests for unwritable directory, disk-full/short write, interrupted write, missing scripts directory and successful round-trip.


## 14. AI settings persistence and Gallery capability audit

Inspected on `main`: `SettingsScreen.kt`, `StudioRepository.kt`, `LinuxRuntimeManager.kt`, `studio-bridge.js`, `GalleryScreen.kt`, and `WorkspaceCommon.kt`. Static source inspection only; no provider key was submitted and no gallery media was opened.

### AUD-32 — AI settings UI reports provider verification while ignoring configuration-save failures (P1)

In `SettingsScreen.kt`, `testAndSaveProvider()` first calls the provider connectivity test. When that test succeeds, it attempts to persist a newly entered API key through `LinuxRuntimeManager.saveHubSettings(payload)`, but ignores the returned JSON status. It then displays `Terverifikasi · N model`, clears the input key and reloads settings regardless of whether the persistence request returned an error. `testAndSaveCustom()` follows the same pattern: after a successful test, it ignores the save response and displays `Endpoint terhubung`. The routing control's `saveRouting()` also changes local state immediately and ignores the settings-save response entirely.

The provider test endpoint (`POST /api/settings/providers/test`) only tests connectivity by invoking `provider_config.py test-provider`; persistence is a separate request to `POST /api/settings/providers`. A successful connectivity test therefore does not prove the key or custom endpoint was saved. The UI can discard the only copy of a newly entered key and show success while the stored configuration remains unchanged. Routing controls can likewise display a setting that was not persisted.

Required remediation: treat test and persistence as separate states; inspect the save response and verify by reloading the authoritative settings before clearing secrets or reporting saved/connected. On failure retain the input, restore the previous routing state, and show an actionable error. Add tests for successful test + successful save, successful test + failed save, server timeout, malformed save response, custom endpoint persistence and routing toggle rollback.

### AUD-33 — Gallery asset selection opens metadata only; no media preview or file actions are exposed (P2 capability gap)

In `GalleryScreen.kt`, selecting a gallery tile opens `StudioAssetSheet`. The sheet in `WorkspaceCommon.kt` displays only filename, media type, size, modification date, workspace and relative path. It does not render an image/video/audio preview and exposes no open, play, share, copy-to-project or delete action. The gallery tiles themselves are generic type-label blocks rather than media thumbnails. As implemented, the Gallery is an asset inventory/detail list, not a usable media viewer or asset manager.

This is recorded as a confirmed product capability gap, not a broken API claim: no media preview or action path is present in these UI components. Required product decision/remediation: define supported media actions and implement safe preview/open/share/delete flows with MIME-aware handling, file existence checks and canonical path authorization; show thumbnails where decoding is supported and a clear fallback otherwise. Add tests for image/video/audio preview, unsupported/corrupt files, missing files, external share URI permissions and deletion failure. The existing `StudioRepository.deleteMedia()` endpoint is a possible deletion integration point, but it must be wired to the UI and tested before being treated as functional.


## 15. Workspace guide persistence and Project Board load failure audit

Inspected on `main`: `WorkspaceGuideTab.kt`, `LinuxRuntimeManager.kt`, and `ProjectBoardScreen.kt`. Static source inspection only; no workspace guide was edited and no failing storage/bridge condition was injected.

### AUD-34 — Workspace guide silently ignores failure to persist engine-facing guide.json (P1)

In `WorkspaceGuideTab.kt::update()`, every edit first updates local Compose state and persists a copy to Android SharedPreferences through `StudioSettings.saveGuide()`. It then calls `LinuxRuntimeManager.saveWorkspaceGuide()` inside `runCatching { .. }` but discards the result. `saveWorkspaceGuide()` creates the workspace directory and writes `guide.json` directly with `File.writeText()`; it has no structured result, no atomic replacement and no verification. The method's own documentation says this file is consumed by the engine to inject workspace guidance. If directory creation or file writing fails, the UI continues to show the edited guide and the local preference copy exists, while the engine-facing guide file may remain stale or absent. The failure is swallowed with no user-visible warning.

Required remediation: make guide persistence a repository operation with a structured success/error result; validate workspace path, write atomically and verify by reloading; distinguish local draft from engine-synced state; show sync failure and retry without losing edits. Add tests for permission/storage failure, interrupted write, restart/reload consistency and confirmation that the agent receives the latest saved guide.

### AUD-35 — Project Board silently ignores project and script load failures (P1)

In `ProjectBoardScreen.kt::loadProject()`, the result of `LinuxRuntimeManager.getProject(workspaceName)` is handled only with `onSuccess`; there is no `onFailure` branch or loading/error state. The subsequent `readWorkspaceTextFile(workspaceName, "scripts/main.txt")` is likewise handled only with `onSuccess`. If the bridge is unavailable, the project file is missing/corrupt, or script reading fails, the board can retain default/previous in-memory values or show empty fields without telling the user that authoritative data was not loaded. The screen also has a manual Refresh action whose status message is set to `Project refreshed from disk` immediately after invoking the asynchronous `loadProject()`, not after a successful read. A user can therefore mistake stale/default state for a successfully loaded project and later overwrite data.

Required remediation: expose explicit loading, loaded, partial-load and error states; handle project and script failures separately; do not display a success refresh message until both relevant reads have succeeded; disable destructive/save actions while initial data is unresolved; preserve drafts and offer retry. Add tests for missing project.json, malformed JSON, bridge offline, script missing, script read failure, refresh success/failure and avoiding overwrite after failed load.


## 16. Workspace creation, project recovery and media path security audit

Inspected on `main`: `studio-bridge.js`, `StudioRepository.kt`, and `StudioCreateWorkspaceDialog.kt`. Static source inspection only; no workspace was created/deleted and no symlink or corrupt project fixture was executed.

### AUD-36 — Duplicate workspace creation can overwrite an existing project's project.json (P1, data-loss risk)

`createWorkspace()` sanitizes the submitted name, then calls `fs.mkdirSync(wsPath, { recursive: true })` without checking whether the workspace already exists. It proceeds to create subdirectories and unconditionally writes a fresh, empty `project.json`; the write exception is swallowed. The endpoint then returns success. The Android create dialog does not check for an existing name, and `StudioRepository.createWorkspace()` does not reject a duplicate before issuing the POST. Therefore, submitting the name of an existing workspace can replace its project metadata/scenes/audio/output references with a blank initial project while leaving the workspace's other files in place. This is a source-confirmed destructive path; it has not been reproduced on a device.

Required remediation: make workspace creation exclusive (atomic directory creation or explicit existing-path rejection); never overwrite an existing project on create; return the canonical server name; add duplicate-name and concurrent-create tests that prove existing project.json bytes and media remain unchanged.

### AUD-37 — Corrupt project.json is silently replaced by a default project during read (P1, data-loss risk)

`readWorkspaceProject()` catches JSON parse errors for an existing `project.json` and falls through to constructing a default empty project. It then writes that default JSON to the same path, also swallowing write errors, and returns the default object as if the project were read successfully. A malformed/truncated file can therefore be overwritten on a normal GET/read path, destroying recoverable project content and hiding the original parse error. `writeWorkspaceProject()` similarly treats an unreadable existing file as an empty object before writing a merged replacement.

Required remediation: distinguish missing file from malformed/unreadable file; only initialize defaults when the file is genuinely absent; preserve corrupt originals (backup/quarantine) and return an explicit recovery error; use atomic writes and schema validation. Add tests for truncated JSON, invalid types, permission errors, absent project and recovery without data loss.

### AUD-38 — Media delete path validation does not resolve symlinked parent directories before unlinking (P1 security)

`resolveDeletableMediaPath()` resolves the requested path lexically beneath `CONTENT_STUDIO_DIR`, checks that the first path segment is one of `workspaces`, `library` or `assets`, then uses `fs.statSync(full)` to confirm it is a file. It does not resolve the real path of the target or each parent directory. If an allowed-root subdirectory is a symlink to a directory outside the Content Studio root, a request for a child file through that symlink can pass the lexical prefix check; `fs.statSync` follows the parent symlink and `fs.unlinkSync(full)` can unlink the external target file. This is a source-level symlink-confinement gap; exploitability depends on whether an untrusted or malformed workflow can place such a symlink under an allowed root.

Required remediation: reject symlink components and verify canonical/real parent containment immediately before deletion; use directory-handle/no-follow semantics where available to reduce TOCTOU risk; apply equivalent real-path containment to media streaming and thumbnail paths; test direct symlink, parent symlink, nested symlink, race replacement and ordinary deletion.

### AUD-39 — Workspace name normalization is not propagated back to Android active-workspace state (P2)

The bridge `createWorkspace()` normalizes names by replacing every character outside `[a-zA-Z0-9_-]` with underscores and returns the canonical `created.name`. However, `StudioRepository.createWorkspace(name)` ignores `res.body.workspace.name` and calls `setActiveWorkspace(name)` with the original user input. `StudioCreateWorkspaceDialog` also invokes `onCreated(clean)` with the unnormalized input. For names containing spaces or other normalized characters, the actual directory can be `my_project` while Android selects/navigates to `my project`; subsequent project, render and asset requests can target a different/nonexistent workspace. Duplicate-name collisions after normalization (for example, `my project` and `my_project`) also need explicit conflict handling.

Required remediation: use the canonical workspace name returned by the server for active state and navigation; reject normalization collisions instead of silently mapping two distinct names to one; test spaces, Unicode, punctuation, leading/trailing whitespace, normalized collisions and subsequent project/render calls.


### AUD-40 — Render job ownership, status and temporary workspace are not restart-safe (P1)

The bridge stores render job state only in the process-local `renderJobs = new Map()`. The per-workspace duplicate-render guard checks only that map. The render pipeline uses one fixed `<workspace>/.tmp_render` directory and unconditionally removes it at the beginning of each render. If the bridge process restarts while a render subprocess is still active, the in-memory job/lock is lost; the status endpoint then reports `idle` because the map has no entry. A subsequent render request can be accepted and delete/recreate the same `.tmp_render` directory while the earlier render is still using it. This can corrupt or fail the in-progress render and makes the UI unable to recover the true job state after bridge restart.

Required remediation: persist job records and worker ownership outside process memory; use unique per-job temporary directories; maintain an OS/process-level lock or recoverable queue so a second render cannot start while an orphaned worker is active; on startup reconcile stale jobs and subprocesses instead of returning false `idle`. Add integration tests for bridge restart during scene processing, restart during final mux, orphan process detection, duplicate render after restart, status recovery and cleanup isolation between jobs.


## 17. AI quota routing and built-in artifact tool path audit

Inspected on `main`: `engine/task_router.py`, `engine/llm_hub.py`, `engine/usage_tracker.py`, and provider policy tests. Static source inspection only; no provider request or filesystem tool call was executed.

### AUD-41 — Auto Router can still send requests to a provider already marked quota-exhausted (P1, free-use reliability)

`task_router._quota_ok()` returns `True` when quota inspection throws an exception, so unknown/unreadable quota state is treated as available. More importantly, `select_best_route()` has a final fallback loop that appends the first capability-matching provider without calling `_quota_ok()`. In `llm_hub.run_agent_turn()`, the exhausted-provider skip is conditional on `idx < len(candidates) - 1`; when the final candidate is exhausted, the request is still sent. Together these paths allow an exhausted provider to be selected/called instead of returning a clear no-free-capacity result. This can repeatedly hit 429/limit responses and defeats the stated quota-aware free-only routing contract.

Required remediation: fail closed on quota-state read errors; apply quota checks to every candidate and every fallback branch; never call an exhausted final candidate; distinguish unknown quota from available quota; add tests for all providers exhausted, final-candidate exhaustion, quota ledger read/corruption errors, and fallback chain behavior.

### AUD-42 — LLM built-in artifact tool can read/write outside the active workspace (P1, path traversal)

The model-callable `workspace_read_write_artifact` tool in `llm_hub._execute_tool()` takes the supplied `path`, applies only `lstrip("/")`, then joins it to `_tool_workspace_dir(workspace)`. It does not reject `.` segments, resolve canonical paths, enforce containment, reject symlink traversal, or restrict the target to approved artifact filenames. A path such as `././config/providers.json` can escape the workspace; with no content it reads the file, and with content it opens the target in write mode and overwrites it. The workspace name passed to `_tool_workspace_dir()` is also joined without basename/canonical containment validation. This tool is directly exposed in the LLM function schema and therefore is reachable through model-generated tool calls; no runtime exploit was executed.

Required remediation: resolve and validate workspace identity against the canonical workspaces root; restrict artifact paths to an explicit allowlist (e.g. approved files at workspace root) or enforce canonical containment plus no-symlink checks; deny secrets/config/runtime files; use atomic writes and explicit size limits; add traversal, absolute path, symlink, workspace-name and overwrite tests.


### AUD-43 — Empty/blocked AI response is returned and recorded as a successful assistant turn (P2, false-success UX)

`direct_chat()` exits its generation loop when a parsed response has no tool calls, even if `content` is empty. It returns `{"content": "" ..}` without checking whether the provider supplied a usable text candidate, a finish reason indicating safety/blocking, or an error detail. `run_agent_turn()` then treats the non-exception result as success, records an assistant turn with empty content, and returns normally. In streaming mode, an empty/no-event SSE response follows the same path. The UI can therefore complete a chat turn with no answer and no actionable failure explanation instead of showing a retryable provider/model response error.

Required remediation: validate provider response structure, finish reason and non-empty content (allowing explicitly supported tool-only continuation); translate safety blocks, empty candidates and malformed/no-event streams into structured errors; ensure no empty assistant success is persisted; add Gemini/OpenAI-compatible non-stream and stream tests for empty candidates, safety blocks, malformed events and tool-only turns.

### AUD-44 — Active workspace passed by chat request is dropped before artifact tool execution (P2, cross-project write/read confusion)

`direct_chat()` accepts a `workspace` argument, and `run_agent_turn()` passes the request's workspace into `direct_chat()`. However, both Gemini and OpenAI tool-call branches invoke `_execute_tool(call["name"], call["arguments"] or {})` without forwarding that workspace. The built-in `workspace_read_write_artifact` tool consequently calls `_tool_workspace_dir("")`, which falls back to `engine.operator.load_session()`'s active workspace (or `default`). If the Android request workspace and Python operator session workspace differ or the session is stale, the agent reads/writes artifacts in a different project from the one selected in the UI. This is a source-confirmed argument propagation gap; no multi-workspace runtime test was executed.

Required remediation: pass the exact validated workspace through every tool dispatch; do not silently substitute a global session workspace when the request explicitly names another project; reject missing/mismatched workspace context; add tests with two workspaces and a deliberately stale operator session to verify reads/writes remain scoped to the requested project.



## 18. Media configuration, downloads and bridge request-boundary audit

Inspected on `main`: `android/app/src/main/assets/studio-bridge.js` and `engine/media_fetcher.py`. Also inspected GitHub Actions run #81 and its job logs. Source inspection only for media operations; no API key was entered, no media was downloaded, and no file/path exploit was executed.

### AUD-45 — Pexels/Pixabay keys are saved and read from different filesystem locations (P1, media feature integration failure)

The Bridge defines `MEDIA_KEYS_FILE` as `$HOME/ContentStudio/.cache/media_keys.json` and reads/writes that path in `getMediaConfig()` and `saveMediaConfig()`. In contrast, both `media_fetcher.py::search()` and `_load_stock_keys()` read `$HOME/.cache/media_keys.json`. These are different files. The Settings/Media API can therefore report that a key is configured because the Bridge sees its file, while Python stock search never reads that key and silently skips Pexels/Pixabay. This breaks the UI-to-engine configuration contract for those providers.

Required remediation: define one canonical secret-store path and pass it explicitly to Python (or centralize read/write through one backend); migrate existing keys without logging them; return a clear provider-disabled/error state when a configured key cannot be loaded. Add round-trip tests that save through the Bridge and verify the Python search process sees the exact key without exposing it in stdout/stderr.

### AUD-46 — yt-dlp readiness check does not inspect the directory used by the updater (P2, false capability status)

`media_fetcher.py::_ensure_cache_bin()` installs yt-dlp under `$HOME/.cache/bin/yt-dlp`, and `update_ytdlp()` writes the downloaded executable there. The Bridge's `getMediaConfig()` checks `$HOME/ContentStudio/.cache/bin/yt-dlp` and `$PREFIX/bin/yt-dlp`, but not `$HOME/.cache/bin/yt-dlp`. After a successful update, the UI can still report `ytdlpReady: false` unless another copy happens to exist in one of the checked locations.

Required remediation: use the same injected runtime path for install, lookup and readiness; verify executable invocation/version rather than only file presence/size; add tests for fresh install, update, cache migration and missing/corrupt binary.

### AUD-47 — Media download can select an unrelated pre-existing file and report success (P2, wrong asset/project data)

In `media_fetcher.py::download()`, the code snapshots the directory before the download and looks for newly created entries afterward. If no new file is found, it falls back to the newest file already in `library/media`. It then copies that file into the requested workspace and returns `status: ok`. If the directory is empty, it can also return `status: ok` with `file: null` and no QA result. A no-output/failed or overwrite-style download can therefore be reported as successful while selecting an unrelated old asset, or as successful without producing a file.

Required remediation: obtain the actual output path from yt-dlp's structured progress/after-move output; require that the file was produced or intentionally overwritten by this job; validate existence, type, size and QA before returning success; never use the newest pre-existing file as a fallback. Add tests for empty library, failed download, overwrite, concurrent downloads and unrelated recent files.

### AUD-48 — JSON body size rejection does not stop request buffering (P2, memory exhaustion)

The shared `studio-bridge.js::readJsonBody()` checks whether accumulated text exceeds 2 MiB and rejects the Promise, but it does not pause/destroy the request or stop appending subsequent chunks. The request's `data` handler continues concatenating the entire body until the client finishes sending. Many JSON endpoints use this helper. A request larger than the documented limit can therefore continue consuming memory after the handler has already rejected it; the 2 MiB check is not an effective memory bound. The separate binary attachment reader does destroy the request on overflow, demonstrating a safer pattern already exists elsewhere in the same file.

Required remediation: track a settled/overflow flag, stop buffering immediately, destroy or safely drain-and-discard the request, enforce Content-Length when present plus a streaming byte counter, and return one deterministic 413 response. Add tests for chunked requests without Content-Length, oversized Content-Length, slow uploads and repeated overflow attempts.

### AUD-49 — Media stream and thumbnail path checks are lexical and follow symlinks (P1 security, related to AUD-38)

`resolveSafeMediaPath()` rejects strings containing `.` and checks that the lexically resolved path begins beneath `CONTENT_STUDIO_DIR` or `HOME_DIR`. It then calls `fs.statSync()`, which follows symlinks, without checking real paths or rejecting symlink components. The media stream and thumbnail endpoints use this resolver. A symlink placed under an allowed media root can therefore make a lexically in-root request resolve to a file outside the intended root but still readable by the app process. The scanner's `Dirent.isFile()/isDirectory()` checks do not protect a direct caller-supplied stream path. This is the read/thumbnail counterpart to the delete-path symlink gap in AUD-38.

Required remediation: use an explicit allowlist of canonical media roots; reject symlink components and verify realpath containment for the file and parent directories immediately before opening; use no-follow/open-handle semantics where supported; apply the same policy to stream, thumbnail and delete. Add tests for direct file symlinks, parent-directory symlinks, nested symlinks and race replacement.

### AUD-50 — yt-dlp updater removes the working binary before an unverified direct download (P1, update integrity/recovery)

`media_fetcher.py::update_ytdlp()` unlinks the existing yt-dlp executable before downloading the latest release directly to its final path. `_download_file()` streams the response directly to that destination without a temporary file, checksum/signature verification, content-type validation or size cap. If the connection is interrupted, the host serves an unexpected response, or the downloaded artifact is compromised, the prior working binary has already been removed and the replacement may be partial or untrusted. The workflow does not perform a post-download executable/version check before reporting the update complete.

Required remediation: download to a unique temporary path; verify the official release checksum/signature and expected artifact format; enforce a size bound; execute a version/sanity check; atomically replace the prior binary only after validation; preserve rollback on failure. Add tests for interrupted download, invalid payload, checksum mismatch and failed version invocation.

## 19. CI and runtime verification refinement

The latest verified `main` push run is GitHub Actions run #81 for commit `a3c24864851aad70155d4c580ac560daf840bb52`. Its Python job completed successfully with 49 Python unit tests passing, `node --check` passed for the Bridge/auth files, and the Node auth suite passed 4/4. Its Android job completed the `:app:compileDebugKotlin` task successfully. This is CI evidence, not an end-to-end device test. No app install, real provider call, stock download, attachment upload, media preview, TTS request or render was executed during this audit.

The existing CI suite does not currently exercise the media-key path agreement, yt-dlp update rollback, media download output identity, JSON request overflow behavior, media symlink containment, Android chat attachment round-trip, or app behavior after bridge/process restart. These are now explicit test requirements in the findings above.


## 20. Android chat stream and attachment transfer audit

Inspected on `main`: `ChatController.kt`, `LinuxRuntimeManager.kt`, `StudioApiClient.kt`, `studio-bridge.js`, and `engine/operator.py`. Static source inspection only; no large attachment, interrupted stream, or storage failure was reproduced on a device.

### AUD-51 — Unexpected SSE end-of-stream is converted into a successful chat completion (P1, partial/empty answer false success)

In `LinuxRuntimeManager.sendChatStream()`, the SSE parser sets `finished = true` only after receiving a terminal `done` or `error` event. However, when the input stream reaches EOF while `finished` is still false, it calls `onDone("")`. `ChatController.sendMessage()` then treats that callback as success, uses any accumulated partial `responseBuilder` text, writes the assistant message as completed, clears the error state and refreshes sessions. A dropped connection, truncated response or bridge process failure after some deltas can therefore leave a partial answer marked as a completed successful response; an EOF before any delta becomes the placeholder “Selesai tanpa output teks.”

Required remediation: treat EOF without an explicit terminal event as an incomplete-stream error; preserve partial text but mark the turn failed/interrupted and offer retry/resume; distinguish user-requested cancellation from transport failure. Add tests for EOF before first event, EOF after partial delta, malformed terminal event, explicit done, explicit error, reset followed by fallback, and cancellation.

### AUD-52 — Android attachment upload reads the entire URI into memory before enforcing the 25 MiB limit (P1, app stability)

`LinuxRuntimeManager.uploadHubAttachment()` calls `ContentResolver.openInputStream(uri)?.use { it.readBytes() }` and only checks `bytes.size > 25 * 1024 * 1024` after the entire file has already been allocated in memory. The Bridge separately enforces a 25 MiB request limit, but that server-side cap does not protect Android's earlier `readBytes()` allocation. A user selecting a large video can cause substantial memory pressure or an out-of-memory process termination before the method returns its intended “unsupported/too large” null result.

Required remediation: enforce the byte cap while streaming from ContentResolver into a bounded temporary file or bounded buffer; check reported size when available but do not trust metadata alone; delete partial temp files on failure; upload from the file stream without duplicating the full payload in memory. Add tests for exactly-at-limit, one-byte-over-limit, unknown-size stream, interrupted read and large-file memory behavior.

### AUD-53 — Agent workspace chat-history persistence failures are silently ignored (P2, context continuity)

In `engine/operator.py::save_chat_history()`, history is written to a fixed `.tmp` file and replaced atomically on success, but every exception is swallowed. `execute_autonomous_agent()` calls this function after processing the turn and does not inspect a result (the function returns no status). The agent can therefore return a normal `status: ok` response even when its own workspace-scoped context history was not persisted. The Bridge's separate user-facing session transcript does not substitute for this Python history file: subsequent agent turns load it through `load_chat_history()` to construct the model context.

Required remediation: return and propagate a structured persistence result; do not report the agent turn as fully saved when history persistence failed; use unique temporary files and preserve prior history; surface a retryable storage warning without discarding the current answer. Add tests for permission denial, storage exhaustion, concurrent session writes, process interruption and reload consistency.


### AUD-54 — Deleting a chat session does not stop its active process; the deleted transcript can reappear (P2, destructive action inconsistency)

`ChatController.deleteSession()` calls the Bridge delete endpoint and removes local UI state, but does not cancel `sessionJobs`, disconnect `sessionConnections`, or call `stopChat()`. The Bridge `DELETE /sessions/:id` handler unlinks the session JSON and resets active-session state, but does not inspect or terminate `activeChatProcs`. If that session still has an active Agent Hub process, its `exit` handler later appends the assistant result to the in-memory session object and calls `saveSession(session)`, recreating the deleted JSON file. The UI can report the session removed while the transcript is silently recreated on disk.

Required remediation: make session deletion a coordinated operation: stop/terminate the matching session process first, prevent any later callback from persisting a deleted session, then delete transcript and local state; return a structured result. Add tests for delete while idle, delete during streaming, process-exit race, delete failure and ensuring the session stays absent after refresh/restart.


## 21. Release integrity and user-facing project documentation

### AUD-55 — Downloaded bootstrap and FFmpeg executables are not verified against trusted checksums/signatures before packaging (P1, supply-chain integrity)

`android/scripts/download-bootstrap.sh` downloads the Termux bootstrap ZIP from GitHub Releases or a SourceForge mirror and only prints its byte size; it does not verify a release checksum/signature or expected archive digest. The manual APK workflow also downloads static FFmpeg/FFprobe binaries from mutable external release/build URLs and validates only that both files exist and exceed 1 MiB. The archive is listed with `tar -tf` before extraction, but no cryptographic digest/signature or trusted provenance is checked. These files become executable code or executable runtime components bundled into the Android app. HTTPS transport and a minimum file size do not establish artifact integrity.

Required remediation: pin immutable release artifacts; verify official SHA-256 checksums or signatures from an independently trusted release channel before extraction/copy; reject unexpected archive members and unsafe paths; record source/version/hash in build metadata; fail the build on verification failure. Add tests for checksum mismatch, modified mirror artifact, unexpected archive entries, truncated download and correct pinned artifact. This is a release pipeline risk only; no APK was built during this audit.

### AUD-56 — Repository has effectively no end-user setup, operation or troubleshooting documentation (P2, product readiness)

The root `README.md` contains only the six-byte heading `# Ghjs`. `AGENTS.md` is an internal autonomous-agent operating contract, not a user guide. The repository does not currently provide a usable onboarding path explaining installation/runtime setup, supported Android/device requirements, free-provider configuration and quota limits, media-source licensing/attribution, project backup/recovery, common errors, data/secret storage, or how to verify that a generated/rendered result is complete. This does not prove a runtime defect, but it leaves users without the information needed to configure, operate and troubleshoot the shipped application independently.

Required remediation: create user-facing documentation aligned with verified behavior only: prerequisites, first-run flow, free vs BYOK provider setup and quota behavior, media licensing, supported formats, storage locations, privacy/security boundaries, backup/recovery, known limitations and troubleshooting. Do not document a feature as available until its UI-to-engine flow has passed functional tests.


### AUD-57 — Project/global memory writes can fail silently while the API reports success (P2, memory persistence loss)

In `studio-bridge.js`, `writeMemory()` writes through a fixed `.tmp` path and catches every filesystem error without returning a result. The `POST /memory` handler calls it and unconditionally responds with HTTP 200 and `status: ok`. `readMemory()` also converts malformed JSON into an empty list, so a later memory update can replace the recoverable corrupted file with a new list. The agent may therefore acknowledge that a memory note was saved even though the write failed, or silently lose earlier memory content after a parse failure.

Required remediation: return and propagate structured write errors; use unique temporary files and atomic replacement; distinguish missing from malformed memory files and preserve corrupt originals; verify the persisted list before returning success. Add tests for storage failure, concurrent writes, malformed JSON recovery, delete/write races and read-after-write verification.


## 22. Feature readiness matrix — source-level audit

Status definitions:
- **Integrated (not E2E verified):** UI/API/engine components are connected in source, but this audit has not run the complete user workflow.
- **Partial / degraded:** a meaningful part of the feature exists, but known gaps prevent reliable use or full expected capability.
- **Broken path identified:** source inspection found a concrete defect in the normal flow.
- **Capability gap:** UI or backend does not yet expose the expected user-facing operation.

| Feature area | Source-level implementation | Current audit status | Key evidence / blockers |
|---|---|---|---|
| App bootstrap and runtime | Android setup, embedded Termux bootstrap, local Node bridge and Python engine | Partial / high risk | AUD-01–06, AUD-08, AUD-23, AUD-55; install and cold-start not tested on device |
| AI chat and streaming | Compose chat → authenticated Bridge → Python operator → LLM router/providers → SSE | Broken paths identified; not E2E verified | AUD-20–21, AUD-41–44, AUD-51, AUD-53; provider and process lifecycle still need live tests |
| Provider/model settings | Settings UI → Bridge → provider_config, catalog and usage tracker | Partial; false-success and quota risks | AUD-07, AUD-09–11, AUD-24–25, AUD-32, AUD-41 |
| Workspace/project CRUD | Android workspace/project screens → Bridge JSON/file operations | Broken data-integrity paths identified | AUD-22, AUD-35–39; duplicate creation, corrupt-project overwrite and canonical-name mismatch |
| Project planning and scene pipeline | Director, reference DNA, plan/contract generation, workers and QA | Partial / degraded | AUD-12–16, AUD-18–19; silent source substitution and AI-failure fallback can misrepresent output |
| Local/stock/generated media acquisition | Media search/download API, media_fetcher and stock/local/generate/clip/graphic workers | Broken integration paths identified | AUD-15–16, AUD-45–50; stock API key path mismatch, false download success, download bounds and updater integrity |
| Chat attachments | Android picker/upload endpoint → workspace attachment storage → Python operator file arguments | Partial; one known broken entry path | AUD-27, AUD-52; Home picker passes content URI directly, upload path has unbounded in-memory read |
| Voiceover/TTS/audio mastering | Voiceover UI → Bridge TTS/mastering → Edge TTS and FFmpeg | Integrated at source level, not E2E verified | AUD-06, AUD-23, AUD-26; dependency readiness and delete feedback require validation |
| Render/export | Project Board → Bridge render job → FFmpeg pipeline → output/gallery | Partial / not restart-safe | AUD-06, AUD-13, AUD-30–31, AUD-40; QA acceptance and job recovery defects |
| Gallery/media manager | Media index, stream/range, thumbnail and delete endpoints; Gallery UI | Capability gap | AUD-33, AUD-38, AUD-49; UI is metadata inventory, and media paths need symlink-safe access |
| Project/global memory | Bridge memory API plus agent/context manager memory files | Partial; persistence false-success risks | AUD-11, AUD-57; memory write/read errors can be hidden |
| Extensions/MCP | Extensions UI inventory, MCP config discovery and Python MCP client | Partial; UI/backend config mismatch | AUD-29; no verified live handshake or full management workflow |
| Publish kit/social distribution | Project publish-kit generation and workspace/channel metadata | Partial; no verified platform publishing workflow in this audit | Source contains publish-kit generation, but no end-to-end official-platform posting flow was verified |
| User onboarding/help | Root README and internal AGENTS contract | Capability gap | AUD-56; no usable end-user setup, free-tier, troubleshooting or recovery guide |
| Automated verification | GitHub Actions: Python tests, Node syntax/auth tests and Kotlin compilation | Limited but green on audited main commit | Run #81: 49 Python tests, 4 Node auth tests and Kotlin compile passed; no device/integration/media/provider tests |

This matrix is a static implementation/readiness assessment, not a claim that every defect has been reproduced. “Integrated” must not be read as “ready for users”: no full user journey has yet been executed on an installed app with real provider credentials, real media, persistent storage and process restarts.


## 23. Phase 0 completion record

The repository tree at audited `main` commit `a3c24864851aad70155d4c580ac560daf840bb52` was enumerated (164 tracked paths). The audit enumerated 164 tracked repository paths and reviewed all 23 Android screen source files plus the principal local Bridge, Python agent/provider router, media workers, workspace/project persistence, render lifecycle, TTS, gallery and CI paths. The readiness matrix in Section 22 classifies each major feature without equating source presence with working product behavior.

The audit contains **58 unique source-backed findings (AUD-01 through AUD-58)**. Two findings (AUD-21 and AUD-24) have additional refinement headings in the document; they are not extra unique findings. Findings include security/path confinement, data-loss and persistence behavior, provider/quota reliability, UI false-success states, media integration, attachment handling, render recovery, CI/release integrity and user-facing documentation gaps.

Verification boundary:
- GitHub Actions run #81 for the audited main commit: 49 Python unit tests passed; JavaScript syntax checks passed; 4 Node bridge-auth tests passed; Android Kotlin compilation passed.
- No APK was built, installed or distributed.
- No device runtime, live AI provider call, quota-exhaustion scenario, attachment transfer, TTS generation, stock download, media preview, video render, process-death recovery or end-to-end user journey was executed by this audit.
- No production source file was changed. Only this audit document was updated on `phase-0/audit-progress`.
- The `main` branch remains unchanged.

**Phase 0 deliverable:** static repository audit, risk register and feature readiness matrix. **Next phase:** implementation and remediation planning only after the user's explicit approval. APK packaging remains deferred until critical user workflows pass functional and reliability QA.


### AUD-58 — User-supplied media filename is passed to yt-dlp as an unconstrained output path (P1, filesystem path escape)

The Bridge's `downloadMedia()` forwards `body.filename` directly as the `--filename` argument to `engine/media_fetcher.py`. In `media_fetcher.py::download()`, that value becomes `out_template` and is joined with `Path("library/media") / out_template` without rejecting absolute paths, parent segments, separators, control characters or yt-dlp output-template path components. A crafted filename can therefore cause the downloader's output target to resolve outside the intended `library/media` directory. The bridge sanitizes the project name with `path.basename`, but does not apply equivalent validation to the output filename. This is a source-level path-confinement defect; no file write was executed.

Required remediation: treat the filename as a basename only; reject absolute paths, separators, parent traversal, NUL/control characters and template directives that can introduce paths; resolve the final output and verify canonical containment under the intended destination before launching yt-dlp. Use a unique per-job directory and only copy a verified output into the workspace. Add tests for absolute paths, `./`, Windows separators, encoded traversal, template injection and normal filenames.


## 24. Review PR draft dan pembandingan baseline — 2026-12-07

Dokumen [PHASE-0-PR-DRAFT-REVIEW-2026-12-07.md](PHASE-0-PR-DRAFT-REVIEW-2026-12-07.md) ditambahkan pada branch audit. Review mencakup daftar file berubah dan patch PR #1/#2, metadata base/head, perbandingan terhadap `main`, serta hasil GitHub Actions pada head masing-masing.

Hasil terverifikasi:
- PR #1: OPEN/DRAFT/UNMERGED, 24 file berubah, base `codex/stabilization-audit`, head `codex/security-hardening`, 274 commit ahead dan 91 behind dari `main`; mergeability false. CI run 47598625272 sukses, termasuk bridge/Python tests, Android bootstrap path unit tests, dan build debug APK. Tidak ada bukti instalasi atau uji perangkat.
- PR #2: OPEN/DRAFT/UNMERGED, 34 file berubah, base `main` pada SHA lama `404e4524..`, head `audit/security-workspace-provider-fixes`, 120 commit ahead dan 91 behind dari `main`; mergeability false. CI run 47605368582 sukses untuk Node bridge dan Python tests; tidak menjalankan Android/device tests.
- Kedua PR memiliki perubahan yang tumpang tindih pada file kritis dan tidak boleh digabung langsung.
- Gap PR #1 yang masih terbuka: kegagalan symlink bootstrap masih ditelan, ZIP expansion limits tidak ditambahkan, Pillow/image QA masih dapat dilewati, dan versi yt-dlp pada deskripsi PR tidak cocok dengan konstanta versi dalam patch.
- Gap PR #2 yang masih terbuka: quota tracker row hilang/status unknown masih dapat dianggap tersedia; capability OpenRouter Free Router masih statis; free-tier/model availability belum dibuktikan secara live; foreground service dan loopback cleartext belum diuji pada perangkat.

Tidak ada kode produksi yang diubah atau PR yang digabung. Hasil CI PR tidak dianggap sebagai bukti kesiapan produk. Fase 0 tetap IN PROGRESS; uji runtime, provider, perangkat, dan end-to-end masih belum dilakukan.

Progres Fase 0 diperbarui dari 52% menjadi **55%** karena deliverable review PR draft dan rekonsiliasi baseline kini memiliki bukti terperiksa. Persentase ini tidak berarti PR sudah layak digabung atau aplikasi sudah siap digunakan.

## 25. Pemetaan layar Android, aksi UI, dan kontrak bridge — 2026-12-07

### 25.1 Inventaris layar dan jalur navigasi

Inventaris diambil dari pohon main (164 path, tree tidak terpotong) dan file sumber pada commit yang diaudit. AppShell.kt menjadi dispatcher navigasi utama. Route yang terlihat di source:
- Home → HomeScreen: buka Settings; pilih Research/Auto mode; pilih workspace; pilih lampiran; kirim prompt.
- Workspace list → WorkspaceListScreen: buka workspace dan dialog pembuatan workspace.
- Workspace detail → WorkspaceDetailsScreen: tab proyek/aset/panduan; pencarian lokal; buka Board, Voiceover, Chat; buat workspace/project; buka aset.
- Project Board → ProjectBoardScreen: muat/simpan data project, simpan script, pecah script menjadi scene, pilih aset/audio, preview audio, navigasi Voiceover, pola produksi, dan operasi render/export.
- Chat → ChatScreen: pilih workspace, buka Board, sesi baru/riwayat, kirim pesan/slash command, lampiran, pilih model, memory, edit/undo pesan, approve/dismiss action plan, preview media, retry, serta pengaturan.
- Voiceover → VoiceoverScreen: pilih mode, voice/rate/pitch, script, teleprompter, rekam audio, countdown/cancel, import audio, playback, dan pilih project.
- Gallery → GalleryScreen: filter album/tipe, lihat aset, dan buka preview.
- Settings → SettingsHomeScreen dan sub-route AI keys, runtime, extensions.
- Extensions → ExtensionsScreen; crash flow → CrashScreen.

Daftar file UI lain yang terinventarisasi: SetupScreen, CrashScreen, HomeSheets, SettingsAgentsSection, SettingsAppSection, SettingsEngineSection, SettingsModelSection, WorkspaceGuideTab, WorkspaceCommon, StudioCreateWorkspaceDialog, StudioModelPickerSheet, StudioProviderLoginDialog, StudioMediaComponents, StudioThinkingBlock, dan StudioMarkdownText. Daftar ini inventaris layar/komponen, bukan bukti setiap kontrol sudah diuji.

### 25.2 Kontrak transport dan repository

- StudioApiClient.kt adalah HTTP client Android tunggal untuk bridge lokal: GET, POST, DELETE; default connect timeout 6 detik, read timeout 25 detik untuk GET dan 45 detik untuk POST/DELETE. Request menggunakan LinuxRuntimeManager.openBridgeConnection; respons non-2xx menjadi StudioApiResponse dengan error. Belum ada wrapper PUT/PATCH.
- StudioRepository.kt memuat bootstrap data runtime/workspace/gallery/model; operasi yang tampak meliputi workspace create/delete, media delete, model selection, provider test/login/status/code, dan provider key test-and-save.
- AppShell.kt menjalankan ChatController.ensureInitialized() dan StudioRepository.bootstrap() saat pertama tampil; route dan sticky workspace disimpan dalam state Compose lokal.
- Bridge studio-bridge.js mengikat server ke 127.0.0.1:18950, menggunakan bridge-auth, dan mendefinisikan route yang terdeteksi secara statis berikut:

| Metode | Endpoint |
|---|---|
| GET | /health, /channels, /workspaces, /patterns, /library, /sessions, /api/models, /api/providers/status, /api/providers/login/status, /api/settings/providers, /media/config, /memory, /extensions/skills, /extensions/mcp, /api/gallery/tree, /api/media/stream, /api/media/thumb, /api/projects |
| POST | /channels, /workspaces, /patterns, /library/copy-to-workspace, /sessions, /api/settings/providers/test, /api/providers/login, /api/providers/login/code, /api/models/refresh, /api/settings/providers, /api/upload-attachment, /chat/stop, /chat, /media/config, /media/search, /media/download, /media/update-ytdlp, /memory, /api/media/delete, /tts, /audio/master |
| DELETE | /memory, /api/media |

Catatan: daftar ini berasal dari pemeriksaan literal route di file Bridge, bukan hasil request runtime. Endpoint dinamis/alias dan panggilan engine langsung masih perlu dicocokkan dengan seluruh pemanggil Android/Python.

### 25.3 Peta alur fitur utama (source-level)

| Aksi pengguna | UI/controller | Transport/engine | Hasil/persistensi | Status audit |
|---|---|---|---|---|
| Kirim prompt dari Home | HomeScreen.submit → AppShell → ChatController | ChatController / bridge /chat → operator.py → llm_hub.py | SSE/chat session JSON | Terhubung di source; perlu uji E2E; lampiran Home memiliki temuan AUD-27 |
| Kirim pesan Chat | ChatScreen.sendCurrentInput → ChatController.sendMessage atau dispatchSlashCommand | bridge /chat dan command path | sesi tersimpan oleh bridge; streaming ke UI | Terhubung di source; provider/live streaming belum diuji |
| Workspace CRUD | WorkspaceListScreen / WorkspaceDetailsScreen → StudioRepository | StudioApiClient → /workspaces → Bridge filesystem | daftar workspace dan file proyek | Terhubung sebagian; lihat temuan data-integrity AUD-22, AUD-35–39 |
| Board/script/scene | ProjectBoardScreen → LinuxRuntimeManager | Bridge project/file actions → project data + director.py/workers | metadata project dan file script/scene | Parsial; belum ada uji simpan-buka ulang dan race |
| Voiceover/TTS | VoiceoverScreen | Bridge /tts → Edge TTS/engine → audio output | file audio workspace | Source-level connected; belum diuji dengan suara, file, atau perangkat nyata |
| Audio mastering | Board audio controls | Bridge /audio/master → FFmpeg | file audio hasil mastering | Endpoint terdaftar; belum ada bukti output tervalidasi |
| Media search/download | Board/library controls | Bridge /media/search, /media/download → media_fetcher.py/providers | file library/workspace | Ada gap integrasi dan path safety; AUD-45–50, AUD-58 |
| Gallery | GalleryScreen → StudioRepository.refreshGallery | /api/gallery/tree, media index/stream/thumb | metadata dan preview aset | Capability gap; AUD-33, AUD-38, AUD-49 |
| Provider/model settings | Settings/model picker → StudioRepository | /api/settings/providers*, /api/models, /api/providers/* → provider config/router | konfigurasi model/provider | Parsial; free-tier/live availability dan false-success perlu uji |
| Memory | Chat memory UI/controller | /memory → Bridge memory files | JSON memory | False-success/persistence risk AUD-57 |
| Extensions/MCP | ExtensionsScreen | /extensions/skills, /extensions/mcp dan MCP client | daftar/konfigurasi extension | Parsial; handshake dan konfigurasi end-to-end belum terbukti |

### 25.4 Temuan kontrak UI yang perlu ditindaklanjuti

1. P1/P2 — Home attachment entry point tidak terbukti memakai upload flow yang sama dengan Chat. HomeScreen menggunakan GetContent() dan langsung memanggil ChatController.addAttachment(uri.toString()). Ini konsisten dengan AUD-27: URI content:// perlu diuji pada jalur yang akhirnya mengirim file ke bridge; jangan menyamakan URI lokal dengan file yang sudah diunggah ke workspace.
2. P2 — Workspace delete membangun URL dengan interpolasi nama mentah. StudioRepository.deleteWorkspace() memanggil deleteBlocking("/workspaces/$name"). Harus diverifikasi apakah seluruh nama workspace dibatasi ke karakter aman dan apakah Bridge melakukan decode/validasi canonical path. Jangan menganggap aman hanya karena nama berasal dari UI.
3. P2 — Provider selection memperbarui state UI sebelum memeriksa keberhasilan penyimpanan. setActiveModel() mengirim POST, lalu memperbarui _modelsState dan ChatController tanpa memeriksa res.isOk; respons error tetap dikembalikan setelah state lokal berubah. Ini berpotensi menampilkan model aktif yang tidak tersimpan di backend. Perlu reproduksi dengan bridge menolak POST dan uji reload state.
4. P2 — StudioApiClient hanya mengekspos GET/POST/DELETE. Ini bukan bug otomatis, tetapi setiap fitur yang memerlukan PUT/PATCH harus menggunakan kontrak POST yang eksplisit atau implementasi client tambahan; verifikasi seluruh caller agar tidak ada metode semantik yang salah.
5. P2 — Home prompt mengosongkan teks sebelum hasil pemrosesan diterima. HomeScreen.submit() mengosongkan prompt lalu menavigasi ke Chat. Chat mengirim pesan kemudian; perlu uji kegagalan saat perpindahan route atau controller tidak siap agar input pengguna tidak hilang.
6. P2 — State navigasi dan sticky workspace berada di memori Compose. AppShell menyimpan stack dan stickyWorkspace melalui remember, bukan persisted state. Perlu uji process death/rotation untuk memastikan tidak ada konteks project yang hilang atau salah dipulihkan.

Semua butir di atas merupakan temuan source-level atau risiko yang memerlukan reproduksi, bukan klaim bahwa skenario runtime telah diuji. Kode produksi tidak diubah.

### 25.5 Batas verifikasi dan pekerjaan tersisa

- Semua 23 file layar Android telah masuk cakupan inventaris sebelumnya; sesi ini menambah pemetaan route, callback penting, repository, transport, dan route literal Bridge.
- Belum seluruh aksi di file besar (ChatScreen, ProjectBoardScreen, VoiceoverScreen, Settings dan Extensions) ditelusuri satu per satu hingga fungsi engine/penyimpanan.
- Belum semua route diuji dengan request valid, invalid, tanpa auth, timeout, payload besar, atau path traversal.
- Belum ada uji Android perangkat, provider gratis live, upload URI, TTS, mastering, download, render, restart, atau E2E.
- Karena cakupan granular belum lengkap dan belum ada eksekusi runtime, checklist Fase 0 untuk pemetaan UI dan seluruh endpoint tetap belum ditandai selesai. Progres fase tetap 55%.


### 25.6 Koreksi hasil verifikasi lanjutan

Pemeriksaan handler Bridge untuk workspace memperjelas risiko pada butir 25.4 nomor 2:
- createWorkspace() mengubah nama menjadi karakter [A-Za-z0-9_-] dan mengganti karakter lain dengan underscore.
- deleteWorkspace() mengambil basename, menolak nama kosong/dot, lalu memeriksa hasil path.resolve agar tetap berada di bawah WORKSPACES_DIR sebelum penghapusan.
- Karena itu, interpolasi nama pada StudioRepository.deleteWorkspace() belum membuktikan path traversal. Risiko ini diturunkan menjadi pemeriksaan kontrak encoding/error handling, bukan temuan path traversal terkonfirmasi.
- Belum diuji nama Unicode, nama dengan slash/percent-encoding, nama bentrok setelah normalisasi, atau efek dua nama berbeda yang menjadi nama normalisasi sama. Create workspace juga memakai mkdir recursive dan perlu diuji perilaku saat nama sudah ada agar tidak menganggap operasi create selalu membuat workspace baru.

Pemeriksaan setActiveModel() juga menunjukkan refreshModels() dijadwalkan setelah update state lokal. Dengan demikian, temuan yang tepat adalah kemungkinan state sementara optimistis saat POST gagal, bukan bukti state salah permanen. Perlu fault-injection untuk mengukur apakah UI segera dikoreksi dan apakah pengguna diberi error yang jelas.


## 26. Pemetaan engine, AI orchestration, dan worker media — 2026-12-07

### 26.1 Pembagian tanggung jawab source

| Komponen | Fungsi yang ditemukan | Titik integrasi |
|---|---|---|
| engine/operator.py | CLI agent, session/workspace context, tool execution, slash command, progress event | Dipanggil Bridge untuk eksekusi percakapan/agent |
| engine/llm_hub.py | Provider adapters, direct chat, streaming, attachment preparation, tool execution, fallback chain, retryability | Jalur utama AI chat dari operator |
| engine/task_router.py | Klasifikasi task dan pemilihan route berdasarkan katalog, model dan usage tracker | Pemilihan provider/model untuk tugas |
| engine/provider_config.py | Config provider, API key, katalog model, status/test/login dan settings | Dipanggil endpoint provider Bridge |
| engine/usage_tracker.py | Pencatatan penggunaan/kuota dan refresh | Dipakai router dan status provider |
| engine/director.py | Riset/perencanaan/produksi plan dan scene | Dipakai agent/workflow produksi |
| engine/reference_dna.py | Struktur referensi/identitas konten | Konteks untuk director dan asset routing |
| engine/assets/router.py | Resolusi aset per scene ke clip/generate/stock/local/graphic worker | Memanggil worker berdasarkan kontrak scene |
| engine/assets/clip_worker.py | Pencarian dan normalisasi klip/video | yt-dlp, FFmpeg/FFprobe |
| engine/assets/generate_worker.py | Generasi gambar dengan provider terpilih | Gemini/Pollinations dan opsi OpenAI yang harus dibatasi kebijakan gratis |
| engine/assets/stock_worker.py | Pencarian/download visual stok, orientasi, deduplikasi penggunaan | Pexels/Pixabay/Wikimedia dan sumber lain sesuai konfigurasi |
| engine/assets/local_worker.py | Menemukan aset lokal dalam workspace | File lokal |
| engine/assets/graphic_worker.py | Grafis statis/bergerak berbasis template | Pillow/FFmpeg |
| engine/assets/qa_gate.py | Sniff tipe, probe media, statistik frame, validasi metadata | Gate kualitas sebelum aset diterima |
| engine/media_fetcher.py | Search/download/QA media dan asset resolution command | Bridge media endpoints dan worker |
| engine/build.py | Validasi plan, segment render, subtitle ASS/SRT, audio mix, final output | Project Board render pipeline |
| engine/runtime.py | Runtime/bootstrap/helper CLI | Integrasi runtime Android |

### 26.2 Jalur kerja yang harus diuji secara end-to-end

1. Chat: Home/Chat → ChatController → Bridge /chat → operator.py → llm_hub.py → task_router/provider adapter → SSE events → session persistence.
2. Research/planning: operator tool → director.py/reference_dna.py → plan/scene contract → workspace project data.
3. Asset resolution: project scenes → assets/router.py → clip/generate/stock/local/graphic worker → qa_gate.py → scene visual reference.
4. Render: Project Board → Bridge render job → build.py → FFmpeg/FFprobe → output file → project metadata/gallery index.
5. Voiceover: VoiceoverScreen → Bridge /tts → TTS engine (Edge TTS path) → audio file; optional mastering via /audio/master → FFmpeg.
6. External media: UI search/download → Bridge → media_fetcher.py → source provider/yt-dlp → QA → library/workspace storage.
7. Provider configuration: Settings → Bridge settings/test/login endpoints → provider_config.py → llm_hub/task_router → usage tracking and UI refresh.

### 26.3 Batas dan risiko yang terkonfirmasi dari source map

- CLI/worker entrypoints tersedia, tetapi inventaris entrypoint bukan bukti worker dapat dijalankan dari APK pada konfigurasi runtime aktual.
- Beberapa worker menerima nama project/output path melalui argumen CLI; canonical containment perlu diaudit di setiap worker, bukan hanya di Bridge.
- LLM hub memiliki fallback chain dan retry logic; efektivitas fallback gratis harus diuji terhadap model yang benar-benar tersedia, tugas multimodal/tools, quota, dan respons provider.
- Generate worker memiliki cabang Pollinations, Gemini, dan OpenAI. Kebijakan no-paid-fallback harus diuji untuk seluruh urutan error, bukan hanya konfigurasi default.
- QA gate mengandalkan tool eksternal (FFprobe dan image inspection/Pillow bila tersedia); status missing dependency harus menghasilkan kegagalan eksplisit dan tidak boleh meloloskan aset yang tidak dapat diperiksa.
- Render pipeline memiliki banyak tahap (plan validation, segment rendering, subtitle generation, audio mixing/finalization); perlu fixture input dan validasi hasil menggunakan FFprobe serta playback.
- Bridge menyimpan beberapa state/session/workspace melalui file lokal; atomic write, concurrent access, process interruption, dan read-after-write perlu diuji lintas modul.

### 26.4 Status pemetaan

Peta subsystem dan alur utama telah dicatat secara source-level. Pekerjaan Fase 0 yang belum selesai: tracing setiap tool/action hingga fungsi konkret, mencocokkan seluruh caller dan payload dengan endpoint, memeriksa path boundary setiap worker, memverifikasi free-only routing melalui fault injection, dan menjalankan tes/fixture. Checklist Fase 0 tetap belum dicentang untuk keseluruhan endpoint, provider, pipeline, dan test baseline. Progres Fase 0 tetap 55%; tidak ada klaim uji runtime.


## 27. Review baseline workflow dan test coverage — 2026-12-07

### 27.1 Workflow yang aktif pada source main

Workflow Engine Tests berjalan pada push/PR jika path engine, android, tests, atau workflow berubah, serta dapat dipanggil manual. Isinya:
- Python 3.12, compileall untuk engine.
- unittest discovery untuk folder tests.
- Node syntax check untuk studio-bridge.js dan bridge-auth.js.
- Node test untuk bridge-auth.
- Android Kotlin compileDebugKotlin dengan Java 17 dan Android SDK 34.

Workflow Build Android APK hanya workflow_dispatch (manual). Ini konsisten dengan kebijakan menunda packaging sampai functional QA lulus. File workflow build APK menyiapkan bootstrap Termux dan binary FFmpeg/FFprobe ARM64 lalu assembleDebug; keberhasilan workflow tersebut tetap bukan bukti aplikasi terpasang/berjalan pada perangkat.

### 27.2 Test yang diperiksa secara statis

- test_provider_free_policy.py menggunakan konfigurasi dan respons HTTP tiruan untuk allowlist/model pricing, free-only auto route, invalidasi katalog setelah key berubah, dan header API key Gemini.
- test_llm_hub_routing.py menggunakan mock untuk konfigurasi provider, model tidak tersedia, fallback aktif/nonaktif, dan penolakan provider Antigravity.
- test_bridge_auth.test.js menguji token hilang/valid, bearer auth, dan query token terbatas pada media GET stream/thumb.
- Tes tersebut memberi regression coverage untuk kebijakan yang diuji, tetapi bukan validasi ketersediaan provider/model, kuota akun/region, billing aktual, multimodal/tools capability, atau performa provider live.
- Test suite yang terdaftar di tree juga mencakup runtime/bootstrap security, Android backup security, generate worker policy, legacy free router policy, provider model selection, reference DNA, dan Retry-After. File-file tersebut belum seluruhnya dibaca/di-review dalam tahap ini.

### 27.3 Gap coverage dan bukti

- Tidak ada bukti dari workflow YAML bahwa tes dijalankan di Android device/emulator atau menguji UI Compose secara instrumented.
- Tidak ada workflow engine test yang menjalankan server Bridge lengkap lalu mengirim request untuk seluruh route.
- Belum ada tes end-to-end untuk upload content URI dari Android, SSE chat sampai selesai, session persistence setelah process death, render video valid, TTS audio, audio mastering, gallery stream/range, media download, atau output QA.
- Provider tests yang diperiksa sebagian besar memakai mock. Klaim gratis harus dibuktikan dengan pemeriksaan pricing/availability terkini dan request live yang tidak menghasilkan biaya; CI saat ini tidak membuktikannya.
- Test count/run number yang dicatat di bagian sebelumnya berasal dari rekaman GitHub Actions pada commit audit yang disebutkan di Section 23, bukan hasil eksekusi lokal pada sesi ini. Tidak ada test baru yang diklaim berjalan pada sesi ini.

### 27.4 Kesimpulan

CI saat ini adalah baseline syntax/unit/compile yang berguna, tetapi coverage belum mewakili kualitas platform AI end-to-end. Acceptance Fase 0 masih membutuhkan test inventory per fitur, bukti workflow terbaru pada SHA baseline, serta skenario integrasi/fault-injection yang dapat diulang. Fase 0 tetap 55%.


## 28. Audit aksi Settings, Extensions, render polling, dan import audio — 2026-12-07

### 28.1 Project Board — kegagalan polling render tidak ditangani

Bukti source:
- `ProjectBoardScreen.kt` baris 534–556 menjalankan `while (isRendering)`, menunggu 1 detik, lalu memanggil `LinuxRuntimeManager.getRenderStatus(workspaceName)`.
- Hanya callback `res.onSuccess` yang diproses. Callback `onFailure` tidak ada.
- `LinuxRuntimeManager.getRenderStatus()` (baris 1624–1634) mengembalikan `Result.failure` jika HTTP request gagal/exception atau response tidak memiliki field status.

Dampak:
- Jika Bridge restart, request timeout, atau response malformed ketika render berjalan, polling berulang tiap detik tanpa error yang ditampilkan, tanpa backoff, dan tanpa batas kegagalan.
- UI dapat terus menunjukkan status rendering meskipun tidak lagi menerima status dari backend. Status render backend mungkin tetap berjalan; kegagalan polling tidak membuktikan job render gagal.
- Severity awal: P2 (reliability/UX), perlu fault-injection untuk mengukur dampak dan memastikan recovery.

Kriteria reproduksi dan perbaikan:
1. Mulai render dengan fixture project valid.
2. Putuskan Bridge atau paksa endpoint status mengembalikan 5xx/timeout/malformed response.
3. Amati apakah UI memberi pesan koneksi/status tidak diketahui dan apakah polling memakai backoff.
4. Pulihkan Bridge dan pastikan UI dapat melanjutkan polling tanpa mengirim job render kedua.
5. Bedakan status job dari status komunikasi; jangan menandai render gagal hanya karena satu request status gagal.

### 28.2 Voiceover — impor audio menggunakan DISPLAY_NAME langsung

Bukti source:
- `VoiceoverScreen.kt` memanggil `LinuxRuntimeManager.importAudioToWorkspace(context, activeWorkspace, uri)`.
- `LinuxRuntimeManager.kt` baris 2033–2050 mengambil `OpenableColumns.DISPLAY_NAME`, lalu membuat `File(destDir, fileName)` dan menyalin stream ke sana.
- Pada fungsi tersebut tidak tampak normalisasi nama, penolakan separator/path traversal, canonical containment check, batas ukuran, atau penanganan nama file bentrok.

Dampak/ketidakpastian:
- DISPLAY_NAME berasal dari provider dokumen dan harus diperlakukan sebagai input eksternal, bukan nama file tepercaya.
- Jika provider mengembalikan nama dengan separator atau path traversal yang diterima filesystem, target berpotensi keluar dari folder audio; perlu validasi eksploitabilitas di Android/Java File semantics dan provider yang dapat dikendalikan sebelum menetapkan sebagai path traversal terkonfirmasi.
- Nama yang sama juga dapat menimpa file audio yang sudah ada karena FileOutputStream membuka target tanpa kebijakan collision yang terlihat.
- Severity awal: P1 untuk potensi integritas file, status terkonfirmasi sebagai input filename tidak divalidasi pada fungsi ini; eksploitabilitas dan batas sandbox masih harus diuji.

Kriteria reproduksi dan perbaikan:
1. Uji provider dokumen yang mengembalikan DISPLAY_NAME dengan slash, backslash, dot segments, nama kosong, karakter kontrol, dan nama sangat panjang.
2. Uji import dua kali dengan nama sama dan pastikan file lama tidak tertimpa tanpa persetujuan.
3. Bentuk nama tujuan dari basename yang tervalidasi, batasi panjang/karakter, buat nama unik bila collision, dan pastikan canonical destination tetap di dalam audio directory sebelum membuka output.
4. Tambahkan batas ukuran/stream limit dan bersihkan file parsial jika penyalinan gagal.

### 28.3 Settings — hasil simpan routing/provider tidak diverifikasi

Bukti source:
- `SettingsScreen.kt` fungsi `saveRouting()` memperbarui state lokal dan `ChatController.setHubEffort()`, lalu memanggil `LinuxRuntimeManager.saveHubSettings(payload)` tanpa memeriksa response `status`.
- Jalur provider dan custom provider juga memanggil `saveHubSettings()` setelah uji koneksi sukses, tetapi response penyimpanan tidak diperiksa sebelum UI menampilkan pesan berhasil.
- `saveHubSettings()` di `LinuxRuntimeManager.kt` mengembalikan JSONObject error jika request gagal; karena hasil ini diabaikan, UI dapat menyampaikan sukses walaupun penyimpanan settings kedua gagal.

Dampak:
- State lokal dapat terlihat tersimpan padahal backend tidak menerima perubahan routing/fallback.
- Pada jalur provider, status verifikasi koneksi dan status persistensi settings dicampur sehingga pesan sukses tidak menjamin seluruh konfigurasi tersimpan.
- Severity awal: P2 (data/config consistency).

Kriteria reproduksi dan perbaikan:
1. Paksa endpoint POST settings mengembalikan error setelah test provider sukses.
2. Verifikasi pesan UI, reload aplikasi, dan nilai konfigurasi server.
3. UI hanya menampilkan sukses setelah respons penyimpanan dikonfirmasi; jika gagal, pertahankan input yang diperlukan dan tampilkan error persistensi secara eksplisit.

### 28.4 Extensions — tampilan daftar bukan pengelolaan ekstensi

Bukti source:
- Tab Skills memuat data melalui `listExtensionSkills()` dan menampilkan nama, deskripsi, path, serta label Active.
- Tab MCP memuat `listExtensionMcp()` dan menampilkan nama, tipe, target.
- Pada kedua daftar tidak ditemukan aksi install, enable/disable, remove, edit konfigurasi, atau uji koneksi server MCP.
- Tab Media memiliki operasi nyata untuk update yt-dlp dan menyimpan Pexels/Pixabay key.

Klasifikasi:
- Skills dan MCP pada layar ini adalah observability/read-only list, bukan extension manager penuh. Jika produk menjanjikan pengelolaan Skills/MCP, fitur tersebut belum terimplementasi pada UI ini.
- Severity P2 untuk kesenjangan kapabilitas/ekspektasi; bukan bug pada operasi read-only yang memang dimaksudkan.

### 28.5 Status dan batas audit

Temuan 28.1 dan 28.3 didukung alur source yang jelas; 28.2 adalah validasi filename yang hilang dengan exploitability yang belum diuji; 28.4 adalah gap fungsi UI yang teramati secara statis. Tidak ada skenario tersebut yang diuji pada perangkat atau runtime dalam sesi ini. Tidak ada kode produksi diubah. Fase 0 tetap 55% karena seluruh route, callback, keamanan dan runtime QA belum selesai.


## 29. Audit batas workspace, impor file, dan jalur unduhan media — 2026-12-07

### 29.1 P1 — Prefix check canonical path tidak membatasi separator direktori

Lokasi:
- `android/app/src/main/java/com/contentstudio/app/runtime/LinuxRuntimeManager.kt`
- `readWorkspaceTextFile()`, baris 1825–1836.
- `deleteWorkspaceFile()`, baris 1844–1855.

Bukti:
- Kedua fungsi mengubah workspace dan target menjadi `canonicalFile`.
- Keduanya hanya memeriksa `targetFile.path.startsWith(wsDir.path)`.
- Tidak ada syarat bahwa target sama dengan root yang diizinkan atau diawali `wsDir.path + File.separator`.

Dampak:
- Prefix string bukan pemeriksaan ancestor path yang aman. Workspace bernama `projek` dapat memiliki sibling `projek_lain`; target canonical `../projek_lain/file` tetap diawali string `../projek`.
- Bila pemanggil dapat mengirim relPath `./projek_lain/file`, pemeriksaan dapat menerima file di luar workspace yang dimaksud. Dampaknya meliputi pembacaan dan penghapusan file sibling yang dapat diakses proses aplikasi.
- Status: defect pada logika containment terkonfirmasi secara source-level; reproduksi runtime dan kemampuan pemanggil mengontrol relPath masih harus diuji.
- Prioritas: P1 (isolasi/integritas data lintas workspace).

Kriteria reproduksi/perbaikan:
1. Buat workspace `projek` dan sibling `projek_lain` dengan file sentinel.
2. Panggil read/delete dari workspace pertama menggunakan `./projek_lain/sentinel`.
3. Pastikan operasi ditolak dan sentinel tidak terbaca/terhapus.
4. Ganti pemeriksaan dengan path boundary yang benar (root equality atau prefix root + separator), validasi workspace root, dan uji symlink serta variasi separator.
5. Tambahkan regression tests untuk read dan delete, bukan hanya salah satunya.

### 29.2 P1 potential — Impor aset dan audio memakai nama dari document provider tanpa validasi yang konsisten

Lokasi:
- `LinuxRuntimeManager.kt` `importAssetToWorkspace()`, baris 1981–1998.
- `importAudioToWorkspace()`, baris 2033–2050.

Bukti:
- Kedua fungsi mengambil `OpenableColumns.DISPLAY_NAME` lalu langsung membuat `File(destDir, fileName)`.
- Keduanya menyalin dengan `FileOutputStream(destFile)`, sehingga nama bentrok dapat menimpa file sebelumnya.
- Fungsi `importFileToWorkspaceAssets()` yang berdekatan sudah melakukan sanitasi karakter dan penanganan collision, tetapi pola pengamanan tersebut tidak digunakan oleh dua fungsi lainnya.

Dampak/ketidakpastian:
- Metadata nama file berasal dari provider dokumen eksternal dan harus dianggap input tak tepercaya.
- Belum dibuktikan apakah semua provider Android yang didukung dapat mengirim separator/path segment yang dieksploitasi oleh konstruktor File pada target runtime. Karena itu path escape dicatat sebagai risiko potensial, bukan eksploitasi terkonfirmasi.
- Risiko overwrite collision lebih langsung: FileOutputStream membuka target yang sudah ada tanpa kebijakan collision/konfirmasi.
- Prioritas: P1 potential untuk integritas file workspace; uji provider dan target Android diperlukan.

Kriteria reproduksi/perbaikan:
1. Uji DISPLAY_NAME dengan slash, backslash, dot segment, nama kosong, kontrol, nama panjang, dan duplikat.
2. Pastikan nama menjadi basename aman dengan batas panjang dan ekstensi yang sesuai.
3. Gunakan nama unik atau minta konfirmasi sebelum overwrite; jangan overwrite diam-diam.
4. Pastikan canonical target tetap di dalam canonical assets/audio directory.
5. Batasi ukuran stream dan hapus file parsial saat copy gagal.

### 29.3 P1 potential — Output template unduhan media diteruskan ke yt-dlp tanpa validasi path

Lokasi:
- `studio-bridge.js`, `downloadMedia()`, baris 3194–3216.
- `engine/media_fetcher.py`, `download()`, baris 503–535.

Bukti:
- Bridge meneruskan `body.filename` sebagai argumen `--filename` tanpa normalisasi atau allowlist.
- Python menyusun output template sebagai `lib_media_dir / out_template`; ketika filename memuat path separator, parent traversal, atau absolute path, hasil Path join/template perlu diperiksa dan tidak ada canonical containment check sebelum yt-dlp dijalankan.
- Argumen dipasang sebagai array `execFile` (bukan shell string), sehingga tidak ada bukti command injection shell pada jalur ini; risiko yang diaudit adalah kontrol lokasi output file.

Dampak/ketidakpastian:
- Jika filename dapat dikontrol oleh request Bridge dan yt-dlp menerima path template tersebut, file dapat ditulis di luar library/media. Perilaku aktual yt-dlp template dan pembatasan filesystem Termux perlu direproduksi sebelum menyebut eksploitasi berhasil.
- Prioritas: P1 potential file integrity; wajib diuji dengan fixture path traversal dan absolute path.

Kriteria reproduksi/perbaikan:
1. Kirim filename dengan `./`, separator Windows, absolute path, template yt-dlp, dan karakter kontrol.
2. Pastikan hanya basename yang diizinkan digunakan; ekstensi dan panjang dibatasi.
3. Setelah proses, canonical output harus berada di dalam canonical library/media.
4. Terapkan file staging dan atomic rename, serta jangan memilih file lama terbaru sebagai hasil unduhan bila tidak ada file baru (lihat perilaku fallback `files_by_mtime` di baris 540–543).

### 29.4 P2 — Ketidaksamaan sumber direktori workspace berpotensi memecah data lintas engine

Lokasi:
- `engine/runtime.py`, `get_workspaces_dir()`, baris 88–92.
- `studio-bridge.js`, konstanta `WORKSPACES_DIR`, baris 27–29.
- `engine/media_fetcher.py`, download copy project, baris 545–555.

Bukti:
- Bridge menetapkan workspace ke `$HOME/ContentStudio/workspaces`.
- Python runtime memilih `/sdcard/ContentStudio/workspaces` bila tersedia dan writable, selain fallback ke root ContentStudio.
- Media fetcher untuk salinan unduhan project menggunakan path relatif `workspaces/<project>` terhadap current working directory, bukan `get_workspaces_dir()`.
- Android runtime manager juga membentuk workspace lokal di `$HOME/ContentStudio/workspaces`.

Dampak/ketidakpastian:
- Jika direktori publik /sdcard ada dan writable sementara Bridge/Android memakai HOME storage, engine worker tertentu dapat membaca/menulis lokasi yang berbeda. Aset yang diunduh bisa tampak sukses di satu direktori tetapi tidak muncul di workspace yang dibaca UI/Bridge.
- Konfigurasi bootstrap/symlink/storage permission dapat membuat lokasi tersebut sama pada sebagian perangkat; belum ada verifikasi runtime di perangkat. Karena itu ini adalah risiko konsistensi konfigurasi, bukan bug universal.
- Prioritas: P2 reliability/data consistency.

Kriteria reproduksi/perbaikan:
1. Catat nilai aktual CONTENTSTUDIO_ROOT, HOME, current working directory, dan get_workspaces_dir() pada runtime Android.
2. Uji kondisi /sdcard/ContentStudio/workspaces tersedia/tidak tersedia dan writable/tidak writable.
3. Jalankan download dengan --project lalu verifikasi file terlihat pada endpoint workspace files/gallery dan pada Project Board.
4. Gunakan satu sumber path runtime yang sama untuk Bridge dan seluruh worker; hindari hardcoded relative workspace root.

### 29.5 Status verifikasi

Semua butir di atas diperoleh dari source main dan belum diuji dengan instrumented Android, provider dokumen buatan, yt-dlp fixture, atau kondisi storage perangkat. Butir 29.1 adalah kelemahan containment yang dapat dibuktikan dari logika prefix; 29.2 dan 29.3 masih membutuhkan reproduksi eksploitabilitas; 29.4 bergantung konfigurasi runtime. Tidak ada perubahan kode produksi pada Fase 0.


### 29.6 Pemeriksaan tes keamanan yang ada

File yang diperiksa:
- `tests/test_android_runtime_security.py`: hanya memastikan proxy lama tidak dikirim/dijalankan.
- `tests/test_android_backup_security.py`: menguji konfigurasi backup manifest dan exclusion rules.
- Keduanya tidak menguji canonical path boundary pada `readWorkspaceTextFile`/ `deleteWorkspaceFile`, nama file dari document provider, collision saat import, output template yt-dlp, atau kesamaan workspace root antar-runtime.
- Dengan demikian, temuan 29.1–29.4 belum memiliki regression test yang terlihat pada dua file tes Android tersebut. Ini adalah gap coverage berdasarkan file tes yang diperiksa, bukan klaim bahwa tidak ada tes serupa di seluruh repository; pencarian tes terkait yang lebih luas masih harus dituntaskan.
- Tidak ada test suite yang dieksekusi pada sesi ini. Source dibaca melalui GitHub connector; tidak tersedia bukti eksekusi lokal/perangkat pada commit main untuk laporan ini.


## 30. Rekonsiliasi progres berbobot Fase 0 — 2026-12-08

### 30.1 Mengapa angka sebelumnya stagnan

Snapshot 55% sebelumnya dipertahankan karena roadmap tidak memiliki bobot per deliverable dan beberapa checklist masih berstatus belum selesai meskipun sebagian hasilnya sudah tercatat pada Section 22–27. Akibatnya, pekerjaan seperti feature readiness matrix dan pengumpulan bukti CI belum tercermin secara eksplisit. Sebaliknya, source inspection yang belum mencakup seluruh endpoint/callback juga tidak boleh dianggap selesai.

Angka lama 55% adalah snapshot historis, bukan pengukuran berbobot yang dapat direproduksi. Mulai snapshot ini, persentase dihitung dengan bobot tetap dan kredit parsial hanya diberikan untuk subdeliverable yang memiliki bukti tertulis.

### 30.2 Rubrik bobot dan skor

| Deliverable | Bobot | Kredit saat ini | Dasar kredit dan sisa pekerjaan |
|---|---:|---:|---|
| Inventaris repository, baseline dan kelompok modul | 8 | 8 | Tree dan kelompok modul telah diinventarisasi; baseline commit dicatat |
| Review PR draft dan pembandingan baseline | 7 | 7 | Dua PR, perubahan tumpang tindih, divergensi, dan CI head ditinjau |
| Pemetaan UI, layar dan aksi pengguna | 12 | 7 | Seluruh 23 file layar diinventarisasi dan alur aksi utama dipetakan; belum semua callback ditelusuri sampai handler dan hasil |
| Pemetaan endpoint, Bridge, engine, worker dan penyimpanan | 15 | 8 | Daftar route dan peta subsystem/alur inti tersedia; belum semua caller, payload, response/error contract dan storage path diverifikasi |
| Matriks kesiapan fitur | 10 | 10 | Section 22 mengklasifikasikan 15 area fitur dan membedakan integrasi source dari E2E readiness |
| Audit keamanan dan privasi | 15 | 8 | 58 temuan unik awal dan temuan lanjutan terdokumentasi; belum semua boundary, route, worker, race, symlink dan exploitability diuji |
| Audit AI/provider gratis | 8 | 3 | Routing dan sebagian test mock/static diperiksa; belum ada verifikasi live ketersediaan, harga, kuota, wilayah dan fallback aktual |
| Audit pipeline media/render | 10 | 5 | Peta worker dan render tersedia serta temuan QA/media dicatat; belum ada fixture/output nyata dan uji E2E |
| Inventaris tes, hasil CI dan batas verifikasi | 8 | 5 | Workflow dan hasil CI historis dicatat; belum ada baseline ulang pada SHA terkini dan tidak ada tes perangkat/E2E |
| Backlog prioritas dan rencana remediasi Fase 1 | 7 | 2 | Banyak temuan memiliki severity, bukti source dan kriteria perbaikan; belum disatukan menjadi backlog lengkap dengan reproduksi/status per temuan dan estimasi dependensi |
| **Total** | **100** | **63** | **63% deliverable audit berbobot** |

Formula: jumlah kredit yang diperoleh ÷ jumlah bobot total × 100 = 63 ÷ 100 × 100 = **63%**.

Kredit parsial bukan klaim bahwa fungsi produk telah lulus. Contoh: 7/12 pada UI berarti inventaris layar dan aksi utama sudah tersedia, bukan seluruh tombol telah diuji. 5/8 pada tes berarti workflow/hasil CI terdokumentasi, bukan runtime Android atau E2E telah lulus.

### 30.3 Checklist roadmap yang dapat ditandai berdasarkan bukti

Dari checklist Fase 0:
- Inventaris repository/struktur: selesai.
- Review PR draft: selesai.
- Feature readiness matrix: selesai pada tingkat klasifikasi source-level; status E2E tiap fitur tetap dinyatakan belum terverifikasi.
- Pengumpulan bukti pengujian yang tersedia tanpa perubahan kode: selesai pada tingkat pengumpulan hasil CI historis dan pencatatan gap.
- Baseline hasil tes dan batas verifikasi: selesai pada tingkat dokumentasi bukti CI yang tersedia dan keterbatasannya.

Masih terbuka:
- Pemetaan granular seluruh aksi UI/callback.
- Tracing seluruh endpoint dan kontrak request/response sampai penyimpanan.
- Audit keamanan menyeluruh dan reproduksi/fault injection.
- Verifikasi aktual provider gratis.
- Uji pipeline media dengan fixture dan output nyata.
- Backlog lengkap dengan langkah reproduksi/status dan kriteria penerimaan per item.

### 30.4 Batas skor

63% adalah kemajuan penyelesaian deliverable **Fase 0 (audit)**, bukan tingkat fungsi, kualitas, atau kesiapan Content Studio. Tidak ada implementasi produksi yang diperbaiki dalam fase audit ini. Fase 1–7 tetap belum dimulai. Angka berikutnya hanya berubah bila kredit pada tabel berubah dengan bukti baru; bobot tidak boleh diubah untuk membuat persentase tampak naik.


## 31. Tracing lanjutan alur Chat, lampiran, Project Board, dan Voiceover — 2026-12-08

Cakupan source yang dibaca pada baseline `main@a3c24864851aad70155d4c580ac560daf840bb52`:
- `HomeScreen.kt`, `ChatScreen.kt`, `AppShell.kt`.
- `ChatController.kt`, `LinuxRuntimeManager.kt`, `StudioRepository.kt`.
- `ProjectBoardScreen.kt`, `VoiceoverScreen.kt`, `SettingsScreen.kt`.
- `studio-bridge.js` untuk kontrak upload lampiran dan persistensi project.

### 31.1 Peta alur aksi UI → controller → Bridge/engine → hasil

| Aksi UI | Handler/caller | Transport/target | Hasil dan batas yang ditemukan |
|---|---|---|---|
| Prompt Home | `HomeScreen.submit()` → `AppShell.onSendPrompt` → `ChatController.setDraftPrompt` dan `requestNewSessionOnNextSend` | Navigasi ke Chat; `ChatScreen` mengonsumsi draft dan `ChatController.sendMessage` → `LinuxRuntimeManager.sendChatStream` → POST `/chat` → Bridge/agent | Prompt disimpan di state controller sebelum navigasi; tidak ada bukti submit langsung ke engine dari Home |
| Lampiran Home | `pickAttachment` memakai `GetContent`; callback memanggil `ChatController.addAttachment(uri.toString())` | `sendMessage()` meneruskan string tersebut sebagai `attachments[]` ke POST `/chat` | Berbeda dari jalur Chat (lihat AUD-59); URI `content://` tidak dikonversi menjadi path file atau diunggah melalui endpoint upload |
| Lampiran Chat | `OpenDocument` callback → `uploadHubAttachment`; bila gagal, `copyUriToAttachmentCache`; hasil dimasukkan ke `ChatController` | POST `/api/upload-attachment` atau path cache lokal; `sendChatStream` meneruskan hasilnya ke `/chat` | Upload hanya menerima ekstensi gambar/video tertentu; fallback cache dan jenis file lain belum dibuktikan dapat dibaca oleh engine |
| Kirim chat/slash command | `sendCurrentInput()` → `sendMessage()` atau `dispatchSlashCommand()` | `ChatController.sendMessage` → ensure server → create session bila perlu → SSE POST `/chat` | Ada perbedaan perilaku kegagalan setelah attachment state dikosongkan (AUD-61) |
| Board load/save project | `loadProject()` dan `saveProjectData()` | `LinuxRuntimeManager.getProject/saveProject` → Bridge project route → `readWorkspaceProject/writeWorkspaceProject` → `project.json` | Project JSON digabung dengan data lama di Bridge; field yang tidak dikirim dipertahankan dari `current` |
| Simpan script | `saveScriptContent()` | Menulis langsung `workspaces/<workspace>/scripts/main.txt` melalui `File.writeText` | Tidak menggunakan operasi Bridge atau atomic temp/rename; tidak ada `runCatching`/hasil `Result` yang diproses di UI (AUD-62) |
| Pecah script menjadi scene | `splitScriptToScenes()` | Membagi teks berdasarkan dua newline, membangun scene template, mengganti `scenesList`, lalu `saveProjectData()` | Mengganti seluruh daftar scene aktif tanpa dialog konfirmasi/backup; setiap blok mendapat prompt generik dan visual kosong (AUD-63) |
| Voiceover record/play/import | `startCountdownAndRecord`, `startRecordingActual`, `playAudio`, `audioImportLauncher` | MediaRecorder/MediaPlayer lokal; impor lewat `importAudioToWorkspace` | Permission mic ditangani; kegagalan prepare/start ditampilkan; nama file impor dan collision telah dicatat pada Section 28/29 |
| Settings provider/routing | `saveRouting`, `testAndSaveProvider`, `testAndSaveCustom` | `StudioRepository.testAndSaveProvider` → `/api/settings/providers/test`; penyimpanan kedua lewat `saveHubSettings` | Status save kedua diabaikan; UI dapat menyatakan terverifikasi/terhubung meski persistensi konfigurasi belum dikonfirmasi (temuan Section 28.3 diperkuat) |

### 31.2 AUD-59 — P1 potential/broken integration — Lampiran dari Home melewati pipeline upload

Lokasi:
- `android/app/src/main/java/com/contentstudio/app/ui/screens/home/HomeScreen.kt`, callback `pickAttachment` sekitar baris 75–81.
- `android/app/src/main/java/com/contentstudio/app/ui/screens/ChatScreen.kt`, callback `attachLauncher` sekitar baris 230–250.
- `android/app/src/main/java/com/contentstudio/app/runtime/ChatController.kt`, `addAttachment()` sekitar baris 266 dan `sendMessage()` sekitar baris 672–720.
- `android/app/src/main/java/com/contentstudio/app/runtime/LinuxRuntimeManager.kt`, `uploadHubAttachment()` dan `sendChatStream()` sekitar baris 2238–2310.
- `android/app/src/main/assets/studio-bridge.js`, POST `/api/upload-attachment` sekitar baris 3874 dan POST `/chat`.

Bukti alur:
1. Home memakai `ActivityResultContracts.GetContent()` lalu langsung memasukkan `uri.toString()` ke `ChatController.addAttachment()`.
2. Chat memakai `OpenDocument`; sebelum masuk ke controller, ia memanggil `uploadHubAttachment()` dan fallback `copyUriToAttachmentCache()`.
3. `ChatController.sendMessage()` meneruskan seluruh nilai pending attachments tanpa transformasi ke `LinuxRuntimeManager.sendChatStream()`; body JSON `/chat` menaruhnya sebagai array `attachments`.
4. Bridge upload menghasilkan path filesystem server (`workspaces/_attachments/..`), bukan URI Android `content://`.

Dampak:
- Lampiran yang dipilih dari Home masuk ke `/chat` sebagai URI konten, bukan path/path upload yang dipakai engine. Tidak ada konversi pada Home atau ChatController. Ini adalah mismatch kontrak source-level dan berpotensi membuat lampiran Home tidak dapat dibaca oleh engine.
- Chat dan Home memiliki perilaku berbeda untuk fitur lampiran yang sama. Belum ada request runtime untuk membuktikan respons backend pada URI `content://`; klasifikasi: P1 potential integration defect, reproduksi E2E masih wajib.

Kriteria reproduksi:
1. Pilih file gambar/video dari Home, kirim prompt, dan periksa payload `/chat` serta argumen attachment di agent.
2. Ulangi dari Chat untuk file yang sama dan bandingkan nilai attachment setelah upload.
3. Pastikan kedua entry point menghasilkan referensi file yang dapat dibaca engine, dengan error eksplisit bila format/ukuran tidak didukung.

### 31.3 AUD-60 — P1 availability risk — Upload attachment membaca seluruh file ke RAM sebelum memeriksa batas 25 MiB

Lokasi: `LinuxRuntimeManager.uploadHubAttachment()` sekitar baris 2248–2254.

Bukti:
- `openInputStream(uri)?.use { it.readBytes() }` membaca seluruh stream menjadi `ByteArray` terlebih dahulu.
- Pemeriksaan `bytes.size > 25 * 1024 * 1024` baru dilakukan setelah alokasi penuh selesai.
- Jalur fallback `resolveUriToLocalPath()` sekitar baris 2760–2783 menyalin stream dengan `copyTo()` tanpa batas byte yang terlihat.
- Bridge `/api/upload-attachment` memang membatasi body dengan `readRawBody(req, 25 * 1024 * 1024)`, tetapi batas server tidak menghindari alokasi besar di client sebelum request dimulai.

Dampak:
- File sangat besar dapat menghabiskan heap Android atau memicu `OutOfMemoryError` sebelum batas 25 MiB diperiksa. Fallback cache juga tidak memiliki batas ukuran di fungsi yang ditelusuri.
- Severity: P1 availability/resource exhaustion potential; belum diuji dengan file fixture besar pada perangkat.

Kriteria reproduksi:
1. Uji file tepat di bawah, tepat pada, dan di atas 25 MiB serta file jauh lebih besar.
2. Terapkan bounded streaming read/copy, hentikan saat batas terlampaui, dan hapus file parsial.
3. Tampilkan pesan ukuran maksimum tanpa memuat seluruh file ke heap.

### 31.4 AUD-61 — P2 data-loss — Pending attachment dihapus sebelum server dan sesi siap

Lokasi: `ChatController.sendMessage()` sekitar baris 690–740.

Bukti:
- Fungsi menyalin `_pendingAttachments.value` ke `currentAttachments`, lalu segera mengosongkan `_pendingAttachments` sebelum coroutine memastikan server aktif dan sebelum sesi server berhasil dibuat.
- `failSend()` menghapus pesan assistant sementara dan menandai error, tetapi tidak mengembalikan `currentAttachments` ke pending state.
- Cabang `ensureServerRunning() == false` dan `resolveServerSessionId()` kosong memanggil `failSend()` setelah attachment dihapus.

Dampak:
- Jika server lokal tidak siap atau pembuatan sesi gagal, pengguna kehilangan lampiran dari composer. `retryLastFailed()` menyimpan prompt teks, tetapi tidak menyimpan/memulihkan attachment list yang gagal dikirim.
- Severity: P2 data-loss/reliability; dapat direproduksi melalui fault injection server/session creation.

Kriteria reproduksi:
1. Tambahkan lampiran, hentikan Bridge, kirim prompt, dan amati composer setelah kegagalan.
2. Ulangi dengan endpoint create-session gagal.
3. Pertahankan attachment sampai server menerima request atau simpan snapshot untuk retry; jangan menggandakan attachment bila request sebenarnya sudah diterima.

### 31.5 AUD-62 — P2 reliability/data integrity — Penyimpanan script langsung menimpa file tanpa jalur error/atomic write

Lokasi: `ProjectBoardScreen.kt`, `saveScriptContent()` sekitar baris 429–439.

Bukti:
- Fungsi membuat direktori bila belum ada, kemudian memanggil `File(scriptsDir, "main.txt").writeText(scriptText)` secara langsung.
- Tidak terlihat `try/catch`, `Result`, temporary file, flush/fsync, atau atomic rename.
- Status sukses hanya diset setelah `writeText` kembali; exception coroutine tidak diubah menjadi pesan error UI oleh fungsi ini.

Dampak/ketidakpastian:
- Kegagalan storage/permission/ruang dapat membuat operasi berhenti tanpa feedback yang konsisten. Penulisan langsung berpotensi meninggalkan file terpotong bila proses terhenti ketika file sedang ditulis; belum direproduksi.
- Severity: P2 reliability dan integritas naskah.

Kriteria reproduksi:
1. Fault-inject direktori read-only, storage penuh, dan proses dihentikan ketika save berlangsung.
2. Pastikan UI menampilkan kegagalan; simpan melalui file sementara dalam direktori yang sama lalu atomic rename.
3. Baca ulang file setelah save untuk memastikan konten persis sama.

### 31.6 AUD-63 — P2 potential destructive UX — Split Script mengganti seluruh daftar scene tanpa konfirmasi

Lokasi: `ProjectBoardScreen.kt`, `splitScriptToScenes()` sekitar baris 441–475.

Bukti:
- Fungsi membagi script dengan separator dua newline, membangun ulang scene IDs, memberi prompt default `Cinematic b-roll visualization: ..`, lalu menjalankan `scenesList.clear()` dan `scenesList.addAll(generatedScenes)`.
- Tidak ada pemeriksaan apakah `scenesList` sudah berisi pekerjaan manual, tidak ada konfirmasi overwrite, dan tidak ada snapshot/undo pada fungsi ini.
- Hasil disimpan melalui `saveProjectData()`; bila save sukses, daftar scene lama diganti di `project.json`.

Dampak/ketidakpastian:
- Menjalankan aksi split pada project yang sudah memiliki scene manual dapat menghilangkan struktur/metadata scene sebelumnya. Penggantian mungkin memang dimaksudkan oleh tombol split, tetapi tidak ada guard/konfirmasi di handler yang diperiksa.
- Prompt generik tidak mempertahankan detail visual/shot design dari scene sebelumnya; ini bukan bukti bug engine, melainkan batas kualitas fungsi split.
- Severity: P2 potential destructive UX; perlu uji alur dan konfirmasi desain produk.

Kriteria reproduksi:
1. Buat beberapa scene manual, edit beat/visual/duration, lalu jalankan Split Script.
2. Pastikan perilaku overwrite dijelaskan dan dikonfirmasi, atau sediakan mode append/replace dan undo.
3. Uji script kosong, satu paragraf, newline CRLF, dan blok sangat banyak.

### 31.7 Batas verifikasi dan pembaruan jumlah temuan

- Section ini menambah tracing konkret untuk Home/Chat attachment, SSE chat, Board project/script, Voiceover recording/import, dan Settings provider save. Ini belum merupakan audit lengkap semua tombol pada seluruh layar.
- Temuan AUD-59–AUD-63 bersumber dari source; tidak ada reproduksi runtime atau test suite baru yang dijalankan.
- Jumlah temuan unik yang tercatat bertambah dari 58 menjadi **64** (AUD-01 sampai AUD-64); status P1 potential tetap dibedakan dari eksploitasi/kerusakan yang telah direproduksi.
- Tidak ada source produksi yang diubah. Branch `main` tetap tidak berubah.


### 31.8 AUD-64 — P1 capability/contract mismatch — UI menerima semua tipe file, tetapi jalur upload/vision hanya menangani gambar dan video

Lokasi:
- `ChatScreen.kt`, `attachLauncher.launch(arrayOf("*/*"))` sekitar baris 964 dan callback OpenDocument sekitar baris 230–250.
- `LinuxRuntimeManager.uploadHubAttachment()` sekitar baris 2238–2268.
- `studio-bridge.js`, POST `/api/upload-attachment` sekitar baris 3874–3900.
- `engine/llm_hub.py`, `encode_attachment()` dan `prepare_attachments()` sekitar baris 168–207.

Bukti kontrak:
1. Chat picker meminta MIME `*/*`, sehingga UI mengizinkan pemilihan file selain gambar/video.
2. `uploadHubAttachment()` meneruskan nama file ke Bridge; handler Bridge hanya mengizinkan ekstensi `.jpg`, `.jpeg`, `.png`, `.webp`, `.gif`, `.bmp`, `.heic`, `.mp4`, `.mov`, `.mkv`, `.webm`, `.avi`. Format PDF, dokumen, teks, dan audio ditolak pada endpoint upload.
3. Ketika upload gagal, Chat mencoba menyimpan URI ke cache lokal lalu mengirim path tersebut sebagai `--file` ke `engine/operator.py`.
4. `llm_hub.encode_attachment()` memeriksa keberadaan path, membuat contact sheet khusus video, lalu selain video mencoba resize sebagai gambar. MIME yang bukan `image/` dipaksa menjadi `image/jpeg`; tidak ada parser PDF, ekstraksi teks dokumen, atau jalur audio attachment pada fungsi ini.

Dampak:
- UI memberi kesan file tipe apa pun dapat dilampirkan, tetapi kontrak backend hanya mendukung gambar/video. File audio/dokumen/teks tidak memiliki pipeline pemrosesan yang sesuai; sebagian dapat dikirim sebagai byte yang salah dilabeli image/jpeg atau tidak ter-encode.
- Ini adalah capability/contract mismatch source-level. Belum ada fixture runtime per MIME untuk menentukan pesan error aktual dari setiap provider.
- Severity P1 untuk alur lampiran umum yang diekspos UI; jika produk memang bermaksud hanya mendukung gambar/video, UI harus membatasi picker dan menjelaskan format yang didukung.

Kriteria penerimaan:
1. Tetapkan daftar tipe yang benar-benar didukung (gambar, video, audio, PDF, teks/dokumen) dan samakan filter picker, batas ukuran, endpoint, engine parser, serta pesan error.
2. Untuk format yang tidak didukung, tolak di UI sebelum upload dengan alasan jelas; jangan mengubah MIME non-image menjadi image/jpeg.
3. Uji minimal JPEG/PNG, MP4, MP3/WAV, PDF, TXT, file kosong, file >25 MiB, MIME mismatch, dan ekstensi palsu.
4. Pastikan kegagalan tidak menghilangkan lampiran atau prompt pengguna.


## 32. Tracing lanjutan Workspace, Gallery, dan Extensions — 2026-12-08

Source yang diperiksa:
- `WorkspaceListScreen.kt`, `WorkspaceDetailsScreen.kt`, `StudioCreateWorkspaceDialog.kt`.
- `GalleryScreen.kt`, `ExtensionsScreen.kt`.
- `StudioRepository.kt` dan `studio-bridge.js` untuk kontrak workspace dan gallery.

### 32.1 Peta alur aksi

| Aksi | Handler | Jalur data | Status source-level |
|---|---|---|---|
| Refresh workspace list | `WorkspaceListScreen.LaunchedEffect` → `StudioRepository.refreshWorkspaces()` | GET `/workspaces` → Bridge `listWorkspaces()` → state `workspaces` | Terhubung; kegagalan ditelan oleh `runCatching`, sehingga layar tidak membedakan daftar kosong dari refresh gagal |
| Buat workspace | `StudioCreateWorkspaceDialog.submit()` → `StudioRepository.createWorkspace()` | POST `/workspaces` → Bridge `createWorkspace()` → folder dan project default | Terhubung; dialog menampilkan error saat status error, lalu membuka workspace dari callback |
| Buka detail workspace | `WorkspaceListScreen.WorkspaceCard` → `AppShell.openWorkspace` | State route + refresh workspace/gallery di detail | Terhubung; tidak ada operasi delete/rename workspace pada daftar UI yang ditelusuri |
| Search aset di workspace | `WorkspaceDetailsScreen` state `query` | Filter lokal atas `folder.finished + folder.raw` | Lokal saja; tidak melakukan pencarian server |
| Tab Proyek/Aset/Panduan | `WorkspaceTabs` → `tabIndex` | Pilih komponen UI | Tab Panduan menggunakan `WorkspaceGuideTab`; save/load guide perlu ditelusuri terpisah |
| Buat “Proyek Baru” dari detail workspace | `onNewProject` → `StudioCreateWorkspaceDialog(title="Proyek Baru")` | `StudioRepository.createWorkspace(clean)` → POST `/workspaces` | Sebenarnya membuat workspace baru, bukan nested project pada workspace aktif (AUD-65) |
| Gallery refresh | `GalleryScreen.LaunchedEffect` | `StudioRepository.refreshGallery()` → `LinuxRuntimeManager.fetchGalleryTree()` → GET `/api/gallery/tree` | Terhubung; exception dibungkus `runCatching`, UI dapat tampak kosong tanpa state error yang terlihat |
| Filter Gallery | Filter chip, album, `typeFilter` | Filter lokal `tree.projects` dan `tree.general.items` | Terhubung lokal; tidak memanggil backend |
| Preview aset | `activeAsset` → `StudioAssetSheet` | Media item stream/thumb URL dan action sheet | Preview/action detail perlu audit terpisah; belum ada uji URL/range di perangkat |
| Refresh Extensions | `refreshData()` dan `refreshMediaConfig()` | GET `/extensions/skills`, `/extensions/mcp`, `/media/config` | Terhubung; kesalahan pembacaan daftar dapat berubah menjadi list kosong karena manager mengembalikan emptyList |
| Skills/MCP | Daftar read-only | Metadata hasil Bridge | Tidak ada aksi install/enable/disable/remove/config test pada UI yang ditelusuri |
| Media Engine | Media config; Pexels/Pixabay key dan yt-dlp actions | `/media/config`, update yt-dlp, save key | Ada operasi konfigurasi nyata; verifikasi persistensi dan sanitasi rahasia masih perlu diuji |

### 32.2 AUD-65 — P2 capability/label mismatch — “Proyek Baru” di dalam workspace membuat workspace baru

Lokasi:
- `WorkspaceDetailsScreen.kt`, `showCreateProject` dan `WorkspaceProjectsTab` sekitar baris 60–210 dan 259–315.
- `StudioCreateWorkspaceDialog.kt`, `submit()` sekitar baris 48–68.
- `StudioRepository.createWorkspace()` sekitar baris 187–198.

Bukti:
- Tombol di detail workspace berlabel `+ Proyek Baru` dan dialog title `Proyek Baru`.
- Dialog yang dipakai tetap `StudioCreateWorkspaceDialog`; teks input-nya `Nama workspace baru`.
- `submit()` memanggil `StudioRepository.createWorkspace(clean)` tanpa parent workspace identifier.
- Repository mengirim POST `/workspaces` dengan `{name}`; tidak ada endpoint nested project pada jalur ini.
- Setelah sukses, callback detail workspace hanya menutup dialog dan memanggil `refreshAll()`; ia tidak membuat project di bawah workspace saat ini.

Dampak:
- Pengguna dapat mengira sedang menambahkan project ke workspace yang sedang dibuka, padahal aplikasi membuat workspace baru di root. Jika konsep produk memang 1 workspace = 1 project, label/struktur navigasi harus diperjelas; jika nested project dimaksudkan, implementasi sekarang tidak memenuhi kontrak tersebut.
- Status: perilaku aktual source-level terkonfirmasi; ketidaksesuaian terhadap model produk perlu keputusan definisi Workspace vs Project.
- Kriteria penerimaan: definisikan model data; ubah label menjadi `Workspace Baru` jika memang membuat workspace root, atau implementasikan parent-child project API dan tampilan daftar project jika nested project adalah kebutuhan.

### 32.3 AUD-66 — P2 UI data accuracy — Label “Jumlah proyek” menampilkan jumlah file

Lokasi:
- `WorkspaceDetailsScreen.kt`, pemanggilan `WorkspaceProjectsTab` sekitar baris 155–175 dan `StudioInfoRow("Jumlah proyek", filesCount.toString())` di sekitar baris 280.
- `studio-bridge.js`, `listWorkspaces()` sekitar baris 1260–1300.

Bukti:
- UI mengisi parameter `filesCount` dari `workspace?.filesCount`.
- Bridge menghitung nilai tersebut dengan iterasi file di workspace (`count`) dan mengembalikannya sebagai `files_count`.
- UI menampilkan nilai itu sebagai `Jumlah proyek`, bukan `Jumlah file/aset`.

Dampak:
- Angka yang ditampilkan tidak merepresentasikan jumlah project; ia merepresentasikan jumlah file yang dihitung Bridge. Ini dapat menyesatkan pengguna ketika menilai isi workspace.
- Kriteria penerimaan: ubah label menjadi `Jumlah file/aset` atau hitung entitas project yang sebenarnya dari data project.

### 32.4 Batas verifikasi

- Peta di atas adalah tracing source-level; tidak ada request runtime untuk endpoint workspace/gallery/extensions pada update ini.
- Empty state dan error state masih perlu diuji saat Bridge mati, HTTP 401/500, JSON malformed, dan direktori kosong.
- Gallery asset sheet, Workspace Guide persistence, seluruh Media Engine save/update action, serta seluruh callback Project Board/Voiceover belum ditelusuri sampai tuntas.
- Jumlah temuan unik bertambah menjadi **66** (AUD-01 sampai AUD-66). Tidak ada kode produksi yang diubah atau test suite yang dijalankan.


## 33. Tracing Workspace Guide, Gallery error handling, dan provider settings — 2026-12-08

Source yang diperiksa:
- `WorkspaceGuideTab.kt`, `StudioSettings.kt`, `LinuxRuntimeManager.kt`.
- `engine/llm_hub.py` dan `engine/operator.py` untuk konsumsi workspace context.
- `GalleryScreen.kt`, `StudioRepository.kt`, `StudioApiClient.kt`, `WorkspaceCommon.kt`.
- `SettingsScreen.kt`, `SettingsModelSection.kt`, `provider_config.py`, serta route provider di `studio-bridge.js`.

### 33.1 Workspace Guide — alur tersambung, tetapi kegagalan persistensi tersembunyi

Alur normal terkonfirmasi secara source-level:
1. `WorkspaceGuideTab.update()` memperbarui Compose state.
2. `StudioSettings.saveGuide()` menulis nilai per-field ke SharedPreferences.
3. `LinuxRuntimeManager.saveWorkspaceGuide()` menulis `guide.json` di direktori workspace.
4. `engine/llm_hub.py` membaca `guide.json`, mengubah field niche/audience/format/narration/banned/referenceNotes/referenceAssets/agentPresets menjadi locked decisions dalam working memory.

Jadi, Workspace Guide bukan sekadar UI-only; ada jalur konsumsi engine. Namun, terdapat gap error handling: pemanggilan `saveWorkspaceGuide()` dibungkus `runCatching` tanpa memeriksa hasil, sementara UI selalu menampilkan “Tersimpan otomatis”. `saveWorkspaceGuide()` sendiri bertipe `Unit` dan memakai `File.writeText()` langsung, tanpa atomic temp/rename. SharedPreferences dapat tersimpan sementara `guide.json` gagal ditulis; UI tetap terlihat sukses dan engine akan memakai panduan lama/tidak ada.

### 33.2 AUD-67 — P2 persistence consistency — Workspace Guide melaporkan auto-save tanpa konfirmasi file engine

Lokasi:
- `WorkspaceGuideTab.kt`, fungsi `update()` dan teks “Tersimpan otomatis”.
- `StudioSettings.kt`, `saveGuide()`.
- `LinuxRuntimeManager.kt`, `saveWorkspaceGuide()` sekitar baris 1958–1972.
- `engine/llm_hub.py`, pembacaan `guide.json` sekitar baris 1203–1225.

Bukti:
- UI memperbarui state dan SharedPreferences lebih dulu.
- File yang dibaca engine ditulis lewat `writeText()` dan exception-nya dibuang oleh `runCatching`.
- Tidak ada `Result<Boolean>` atau callback status untuk membedakan file berhasil/tidak berhasil ditulis.
- Tidak ada atomic replacement untuk `guide.json`.

Dampak: preferensi lokal UI dapat berbeda dari context yang diterima agent. Proses mati/ruang penyimpanan penuh/permission error saat menulis file berpotensi meninggalkan JSON lama atau parsial tanpa peringatan.

Kriteria penerimaan:
1. Simpan guide melalui temp file di direktori sama lalu atomic rename.
2. Kembalikan Result dan tampilkan status saved/error; jangan menyatakan sukses sebelum file engine tersimpan.
3. Setelah save, baca ulang dan validasi JSON serta workspace yang dituju.
4. Uji ruang penuh, direktori tidak writable, proses terhenti saat save, dan restart aplikasi.

### 33.3 AUD-68 — P2 observability/data accuracy — Gallery menyamakan kegagalan load dengan galeri kosong

Lokasi:
- `LinuxRuntimeManager.fetchGalleryTree()` sekitar baris 2789–2893.
- `StudioRepository.refreshGallery()`.
- `GalleryScreen.LaunchedEffect` dan empty state “Belum ada aset”.

Bukti:
- HTTP non-200 dan exception di `fetchGalleryTree()` menghasilkan `GalleryTreeResult()` kosong tanpa error metadata.
- `StudioRepository.refreshGallery()` selalu menulis hasil tersebut ke `_galleryTree`, tanpa mempertahankan status error/loading.
- `GalleryScreen` membungkus refresh dengan `runCatching` dan menampilkan empty state jika daftar kosong.

Dampak: Bridge mati, 401/500, timeout, atau JSON malformed dapat terlihat persis seperti workspace tidak memiliki aset. Pengguna tidak mendapat tindakan pemulihan dan dapat salah menyimpulkan data hilang.

Kriteria penerimaan:
1. Pisahkan `loading`, `success(empty)`, dan `error` pada state Gallery.
2. Jangan menghapus data terakhir yang berhasil dimuat hanya karena refresh gagal.
3. Tampilkan pesan error dan tombol retry; uji Bridge stop, 401, 500, timeout, malformed JSON, dan direktori benar-benar kosong.

### 33.4 AUD-69 — P2 state consistency — pemilihan model di repository optimistik meski POST gagal

Lokasi: `StudioRepository.setActiveModel()` sekitar baris 207–224 dan pemanggil `SettingsModelSection.selectProvider()`.

Bukti:
- Repository mengirim POST `/api/settings/providers`.
- Tanpa memeriksa `res.isOk` atau `res.body.status`, repository tetap mengubah `_modelsState` dan `ChatController.setHubSelection()` ke provider/model yang diminta, lalu baru menjadwalkan refresh.
- `SettingsModelSection.selectProvider()` juga mengubah pilihan lokal `StudioSettings.autoMode` dan ChatController sebelum hasil penyimpanan server diketahui.

Dampak: jika Bridge/server menolak atau gagal menyimpan konfigurasi, UI dan controller dapat sementara menunjukkan model baru padahal config backend masih model lama. Hasil chat berikutnya bergantung pada apakah backend atau client state yang menjadi sumber keputusan pada jalur tersebut; perlu uji fault injection untuk membuktikan perilaku yang tampak oleh pengguna.

Kriteria penerimaan:
1. Periksa status response sebelum mengubah state yang dianggap persisted.
2. Pada kegagalan, pulihkan pilihan sebelumnya dan tampilkan alasan; atau tandai pilihan sebagai belum tersimpan.
3. Uji HTTP 400/500, timeout, dan JSON error; pastikan refresh tidak menimbulkan flicker/state zombie.

### 33.5 AUD-70 — P2 false-success risk — status provider “Terverifikasi” tidak menunggu penyimpanan pengaturan lanjutan

Lokasi: `SettingsScreen.kt`, `testAndSaveProvider()` dan `testAndSaveCustom()` sekitar baris 118–181; `LinuxRuntimeManager.saveHubSettings()`.

Bukti:
- Endpoint `/api/settings/providers/test` menjalankan `verify_and_fetch_models()`; fungsi tersebut menyimpan verified model dan key yang diberikan ke provider config.
- Setelah test berhasil, SettingsScreen melakukan POST penyimpanan tambahan melalui `saveHubSettings()` untuk payload keys/custom.
- Hasil response `saveHubSettings()` tidak diperiksa. UI kemudian mengubah status menjadi “Terverifikasi · N model” atau “Endpoint terhubung”, mengosongkan input key, dan refresh settings.
- `saveRouting()` juga mengabaikan response save, namun state lokal diubah langsung.

Dampak/ketepatan:
- Untuk provider API key, verifikasi endpoint memang telah menyimpan key dan verified models, sehingga tidak tepat menyatakan bahwa key selalu hilang jika POST kedua gagal. Namun, status UI tidak membedakan verifikasi koneksi dari keberhasilan persistensi konfigurasi tambahan (khususnya custom base/model fields dan routing settings).
- Severity P2 consistency/false-success; jalur persis perlu diuji dengan response POST kedua yang gagal.

Kriteria penerimaan:
1. Pisahkan status “koneksi terverifikasi” dan “konfigurasi tersimpan”.
2. Periksa response save dan pertahankan input jika persistensi yang dibutuhkan gagal.
3. Uji POST kedua HTTP 500/timeout setelah test provider sukses; verifikasi custom URL/model/key setelah restart.

### 33.6 Batas verifikasi

- Engine membaca `guide.json` terkonfirmasi dari source `llm_hub.py`; jadi temuan Guide adalah reliability/persistence, bukan klaim tidak ada integrasi engine.
- Temuan Gallery, provider selection, dan save settings masih source-level. Tidak ada fault injection, tes Android, atau E2E dijalankan dalam update ini.
- Jumlah temuan unik bertambah menjadi **70** (AUD-01 sampai AUD-70). Tidak ada source produksi yang diubah.


## 34. Audit pengaturan agen, aplikasi, setup, dan crash recovery UI — 2026-12-08

Source yang diperiksa:
- `SettingsAgentsSection.kt`, `SettingsAppSection.kt`, `SettingsCommon.kt`.
- `SetupScreen.kt`, `CrashScreen.kt`, `HomeSheets.kt`.
- `StudioSettings.kt`, `ProjectBoardScreen.kt`, `studio-bridge.js`, dan `engine/operator.py` untuk mencari konsumen pengaturan konfirmasi aksi sensitif.

### 34.1 Peta aksi dan hasil

| Area | Aksi UI | Jalur yang ditemukan | Catatan |
|---|---|---|---|
| Settings > Agen | Switch konfirmasi aksi sensitif | `StudioSettings.setConfirmSensitive()` → SharedPreferences | Tidak ditemukan konsumen nilai tersebut di ProjectBoard, Bridge, atau engine yang ditelusuri; indikasi toggle belum menegakkan konfirmasi |
| Settings > Ekstensi | Navigasi Skills/MCP | `SettingsNavRow` → `ExtensionsScreen` | Daftar Skills/MCP masih observability/read-only; media config punya aksi terpisah |
| Settings > Aplikasi | Tema | `StudioSettings.setThemeMode()` → SharedPreferences/StateFlow | Terhubung ke state tema |
| Settings > Aplikasi | Bersihkan cache | `StudioSettings.clearCache()` menghapus isi `cacheDir` secara rekursif | Tidak menyentuh direktori workspace berdasarkan fungsi yang diperiksa; dampak terhadap cache attachment/media perlu uji pemakaian |
| Setup | Copy log | Menyalin `logs.joinToString` ke clipboard | Tidak ada sanitasi redaksi pada handler UI; audit konten log/secret tetap diperlukan |
| Setup | Izin background | Intent Android `ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` | Exception ditelan; UI tidak melaporkan kegagalan membuka Settings |
| Setup | Retry | `LinuxRuntimeManager.startSetup(context, forceRetry=true)` | Terhubung; hasil akhir harus diuji pada instalasi bersih dan bootstrap gagal |
| Crash | Salin log | Callback `onCopy` dari AppShell | Terhubung; perlu audit redaksi stack/log sebelum disalin |
| Crash | Mulai ulang | Callback `onRestart` dari AppShell | Terhubung; recovery process/service belum diuji di perangkat |
| Home sheets | Mode riset dan mode model | Callback diteruskan ke Home/AppShell | Persistensi dan dampak aktual pada prompt/engine belum sepenuhnya ditrace |

### 34.2 AUD-71 — P1/P2 safety UX gap — Switch “Konfirmasi aksi sensitif” tidak memiliki enforcement consumer yang ditemukan

Lokasi:
- `SettingsAgentsSection.kt`, switch “Konfirmasi aksi sensitif”.
- `StudioSettings.kt`, `KEY_CONFIRM`, `confirmSensitive`, `setConfirmSensitive()`.
- Pemeriksaan consumer pada `ProjectBoardScreen.kt`, `LinuxRuntimeManager.kt`, `studio-bridge.js`, dan `engine/operator.py`.

Bukti:
- Switch hanya menyimpan boolean ke SharedPreferences dan mengubah subtitle Settings.
- Tidak ditemukan pembacaan `confirmSensitive`/`confirm_sensitive` pada handler render, delete media, publish kit, Bridge, atau engine dalam file consumer yang ditelusuri.
- UI menjanjikan “Minta izin sebelum render, hapus aset, atau publikasi”, tetapi nilai tidak tampak diteruskan ke operasi tersebut.

Dampak:
- Pengguna dapat mengaktifkan kontrol keamanan dengan asumsi operasi sensitif akan meminta persetujuan, padahal enforcement belum ditemukan. Ini adalah mismatch klaim kontrol keamanan dan perilaku implementasi source-level.
- Klasifikasi: P1 jika fitur dimaksudkan sebagai guardrail keamanan wajib; P2 jika hanya preferensi UI yang belum diimplementasikan. Perlu keputusan produk dan penelusuran seluruh call graph sebelum final severity.

Kriteria penerimaan:
1. Hubungkan preferensi ke satu enforcement point yang tidak dapat dilewati oleh semua jalur UI/agent/Bridge untuk render, delete, dan publish; atau hapus/nonaktifkan klaim switch sampai siap.
2. Uji preferensi ON dan OFF untuk operasi dari UI serta tool/agent, termasuk jalur langsung API.
3. Pastikan operasi destruktif tidak berjalan sebelum konfirmasi ketika ON dan tidak meminta konfirmasi tambahan ketika OFF, sesuai kebijakan produk.

### 34.3 Batas verifikasi

- Pemeriksaan ini menelusuri konsumen utama yang terlihat di source; belum merupakan bukti matematis tidak ada pemakaian dinamis/reflection di seluruh repo.
- Setup retry, Android battery optimization intent, clipboard redaction, crash recovery, dan cache deletion belum diuji runtime.
- Jumlah temuan unik menjadi **71** (AUD-01 sampai AUD-71). Tidak ada source produksi yang diubah dan tidak ada test suite yang dijalankan.


## 35. Verifikasi CI baseline pada SHA `main` terkini — 2026-12-08

Pemeriksaan GitHub Actions terhadap commit `main` saat audit:
- `main` menunjuk SHA `a3c24864851aad70155d4c580ac560daf840bb52` (`Make image provider failure assertion case-insensitive`, 2026-12-06 10:35:45 UTC).
- Workflow `Engine Tests`, run `47639290315` (`run_number 81`, event push, SHA yang sama) selesai `success`.
- Job `Python syntax and unit tests` selesai `success`: compile engine modules, deterministic unit tests, dan Bridge JavaScript syntax/auth contract step seluruhnya sukses.
- Job `Android Kotlin compile (no APK packaging)` selesai `success`: Kotlin sources compile berhasil. Ini bukan APK packaging, instalasi, instrumented test, atau device runtime test.
- Run sebelumnya `47639248718` pada parent SHA `13d5a947dbf0f60677d0cfe1a3aaf83c8ff5a972` gagal pada step `Run deterministic unit tests`; compile engine sukses, dan job Kotlin compile sukses. Commit berikutnya mengubah assertion pada `tests/test_generate_worker_policy.py` menjadi case-insensitive, lalu run 81 sukses.
- Combined commit status API melaporkan `pending` dengan `total_count: 0` status contexts, sementara Check Runs yang eksplisit untuk SHA main berstatus completed/success. Untuk penilaian CI, gunakan Check Runs per job, bukan status aggregate kosong ini.

### 35.1 Interpretasi baseline

Ini memberi bukti bahwa pada SHA main tersebut, compile engine, deterministic Python unit tests, Bridge JS syntax/auth contract, dan compile Kotlin berhasil di GitHub-hosted runner. Bukti ini memperbarui baseline CI dokumenter.

Batas penting:
- Tidak ada tes Android instrumented/emulator/device dalam dua job tersebut.
- Tidak membuktikan Bridge bisa start dan melayani semua endpoint pada perangkat Android.
- Tidak membuktikan upload `content://`, chat SSE end-to-end, Workspace Guide save/read setelah restart, gallery media stream/range, render FFmpeg, TTS, audio mastering, atau output QA.
- Ini adalah hasil workflow yang sudah terjadi pada SHA main, bukan test run yang saya jalankan ulang saat sesi audit ini.

### 35.2 Pembaruan bukti test baseline

Kredit kelompok inventaris tes/CI/batas verifikasi bertambah dari 5/8 menjadi 6/8 karena hasil terbaru pada SHA main berhasil dan kegagalan run parent dapat dikaitkan ke perubahan assertion yang diperbaiki pada commit berikutnya. Poin terakhir tetap terbuka untuk baseline rerun yang terkontrol, bukti E2E/device, dan laporan coverage yang lebih lengkap.


## 36. Tracing Home mode controls sampai ChatController dan engine — 2026-12-08

Source yang dibandingkan:
- `HomeScreen.kt`, `HomeSheets.kt`, `AppShell.kt`.
- `StudioSettings.kt`, `ChatController.kt`, `SettingsModelSection.kt`.

### 36.1 AUD-72 — P1/P2 functional mismatch — pilihan provider pada Home hanya mengubah label preference, tidak mengganti provider aktif

Lokasi: `HomeScreen.kt`, callback `AutoModeSheet.onSelect`; `HomeSheets.kt`; `ChatController.kt`; `SettingsModelSection.kt`.

Bukti:
- Home membuka `AutoModeSheet` dengan nilai `StudioSettings.autoMode`.
- Ketika pengguna memilih opsi, Home hanya memanggil `StudioSettings.setAutoMode(it)` lalu menutup sheet.
- Callback Home tidak memanggil `ChatController.setHubSelection()` atau `StudioRepository.setActiveModel()`.
- Jalur Settings > Model AI berbeda: `SettingsModelSection.selectProvider()` memanggil `ChatController.setHubSelection()` dan (bila configured) `StudioRepository.setActiveModel()`.
- ChatController mengirim `_hubProvider` dan `_hubModel` aktual pada POST `/chat`, bukan label `StudioSettings.autoMode`.
- Opsi Home mencakup `Antigravity`, sementara `StudioRepository.ALLOWED_PROVIDERS` tidak memasukkan `antigravity` dan jalur Settings model menolak/mengembalikan provider yang tidak diizinkan.

Dampak:
- Pengguna memilih Gemini/Groq/OpenRouter/Custom di Home tetapi request chat tetap memakai provider/model yang dipilih sebelumnya di ChatController/backend. Label Home dapat tidak sesuai dengan provider yang benar-benar digunakan.
- Opsi Antigravity di Home lebih jauh tidak sesuai dengan allowlist provider API yang didukung Settings.
- Klasifikasi P1 bila Home diposisikan sebagai pemilih provider yang berpengaruh pada eksekusi; P2 bila hanya indikator preferensi. Perilaku runtime aktual perlu diverifikasi dengan payload chat.

Kriteria penerimaan:
1. Home harus memakai satu sumber kebenaran pemilihan model yang sama dengan Settings (provider, model, effort) dan menampilkan state aktual dari repository.
2. Opsi yang tidak didukung harus dihapus atau diberi status yang jujur; jangan biarkan label berubah tanpa efek.
3. Uji setiap opsi Home, periksa persisted config dan payload `/chat`, lalu restart aplikasi dan pastikan pilihan tetap konsisten.

### 36.2 AUD-73 — P2 non-functional control — Mode Riset hanya tersimpan lokal dan belum masuk ke prompt/request engine

Lokasi: `HomeScreen.kt`, callback `ResearchModeSheet.onSelectMode`; `HomeSheets.kt`; `StudioSettings.kt`; `AppShell.kt`; `ChatController.sendMessage()`.

Bukti:
- Pemilihan “Mode Riset”, “Riset Cepat”, atau “Riset Mendalam” hanya memanggil `StudioSettings.setResearchMode(it)`.
- `AppShell.onSendPrompt` hanya mengirim draft prompt, menandai sesi baru, dan membuka Chat.
- `ChatController.sendMessage()` membangun request dari prompt, workspace, mode chat, provider/model/effort, dan attachment. Tidak ada parameter `researchMode` yang dibaca dari `StudioSettings` atau dikirim ke `sendChatStream()`.
- Tidak ditemukan consumer `researchMode` di Bridge/engine dalam jalur yang ditelusuri.

Dampak:
- Pengguna dapat mengira “Riset Cepat” dan “Riset Mendalam” mengubah kedalaman/strategi riset agent, padahal pada jalur Chat yang diperiksa pilihan tersebut hanya mengubah label preference dan tidak mengubah request engine.
- Klasifikasi P2 functional gap; perlu dipastikan apakah fitur memang hanya placeholder atau dimaksudkan memengaruhi research tool/agent.

Kriteria penerimaan:
1. Definisikan kontrak perilaku setiap mode dan teruskan sebagai field request/context yang divalidasi engine; atau sembunyikan pilihan sampai benar-benar berfungsi.
2. Uji prompt sama dengan tiap mode dan verifikasi perbedaan strategi/anggaran riset yang diharapkan tanpa mengarang hasil.
3. Pastikan pilihan mode tetap tersimpan dan UI menunjukkan mode yang benar-benar aktif.

### 36.3 Batas verifikasi

- Temuan ini merupakan mismatch source-level antara Home callbacks dan request ChatController; belum ada capture payload runtime.
- Jumlah temuan unik menjadi **73** (AUD-01 sampai AUD-73). Tidak ada source produksi yang diubah.


## 37. Bridge request parsing dan media download output path — 2026-12-08

Source yang diperiksa:
- `android/app/src/main/assets/studio-bridge.js`: `readJsonBody()` sekitar baris 312–331 dan handler Channels, Workspace, Render, serta beberapa endpoint POST.
- `studio-bridge.js`: `downloadMedia()` sekitar baris 3194–3216.
- `engine/media_fetcher.py`: `download()` sekitar baris 490–545.

### 37.1 AUD-74 — P1/P2 request integrity — beberapa route menelan JSON parse/size error dan tetap menjalankan operasi dengan body kosong

Bukti:
- `readJsonBody()` menolak JSON invalid dan body yang melewati 2 MiB.
- Beberapa handler melakukan `try { body = await readJsonBody(req); } catch (_) {}` lalu melanjutkan operasi memakai `body = {}`.
- Contoh konkret: `POST /channels`, `PUT /channels/:id`, `POST /channels/:id/extract-dna`, `POST /workspaces`, `PUT /workspaces/:name/project`, `POST /workspaces/:name/render`, serta `POST /chat/stop` memakai pola catch kosong.
- Route lain, seperti `/chat`, `/media/search`, `/media/download`, dan `/api/settings/providers`, mengembalikan HTTP 400 ketika JSON invalid. Jadi kontrak error antar-route tidak konsisten.

Dampak:
- Payload rusak/oversized tidak selalu ditolak di boundary. Bergantung handler, request dapat berubah menjadi operasi dengan nilai default, error validasi yang berbeda, atau potensi menulis konfigurasi parsial/default.
- Untuk endpoint destructive/operasional, perilaku diam-diam ini menyulitkan diagnosis dan dapat menimbulkan state tidak sesuai maksud pemanggil.
- Belum dibuktikan bahwa satu request malformed tertentu berhasil merusak data; perlu test route per route.

Kriteria penerimaan:
1. Gunakan satu parser JSON yang menghasilkan 400 untuk malformed JSON dan 413 untuk payload melebihi limit; tidak ada handler yang meneruskan `{}` setelah parse failure.
2. Tetapkan limit body per endpoint dan hitung byte, bukan panjang string UTF-16; hentikan pembacaan/abaikan sisa stream dengan aman setelah limit.
3. Uji body kosong yang memang diizinkan, JSON malformed, tepat di bawah/atas limit, koneksi terputus di tengah body, serta request valid.
4. Pastikan tidak ada perubahan file/state pada semua request yang ditolak.

### 37.2 AUD-75 — P1 security/integrity — nama file download dari request menjadi yt-dlp output template tanpa pembatasan path

Lokasi:
- `studio-bridge.js`, `downloadMedia(body)`: meneruskan `body.filename` sebagai argumen `--filename` ke `engine/media_fetcher.py`.
- `engine/media_fetcher.py`, `download()`: `out_template = opts.filename` jika tersedia, kemudian `cmd` memakai `str(lib_media_dir / out_template)` sebagai `-o` yt-dlp.

Bukti:
- Tidak terlihat sanitasi nama file, penolakan separator/path traversal, pembatasan template yt-dlp, atau verifikasi `resolve()`/canonical containment terhadap `library/media` sebelum proses dijalankan.
- Penggunaan `execFile`/arg list mencegah interpretasi shell pada argumen, tetapi tidak membatasi path output yang ditafsirkan yt-dlp.
- `--project` dibatasi dengan `path.basename()` pada Bridge, tetapi pembatasan tersebut tidak berlaku untuk `--filename`.

Dampak:
- Pemanggil endpoint yang terautentikasi berpotensi memengaruhi lokasi output download di luar `library/media`; risiko aktual bergantung pada sintaks output template yt-dlp dan izin filesystem runtime.
- Ini belum direproduksi pada perangkat atau runtime; klasifikasi P1 potensial sampai dibuktikan dan diperbaiki.

Kriteria penerimaan:
1. Terima hanya nama file sederhana (basename) dengan karakter allowlist; jangan menerima slash/backslash, dot-segments, absolute path, atau sintaks template yt-dlp dari user.
2. Buat output path sendiri dan pastikan canonical path berada di bawah canonical `library/media` sebelum memanggil yt-dlp.
3. Jalankan yt-dlp di direktori output terisolasi; jangan gunakan file lama sebagai hasil bila proses tidak membuat output baru.
4. Uji `./`, `.\\`, absolute path, drive prefix, encoded separator, `%(` template syntax, nama duplikat, symlink, dan kegagalan download.

### 37.3 Catatan tambahan: hasil download dapat salah menunjuk file lama

`media_fetcher.py` membandingkan set entri direktori sebelum/sesudah download dan memilih file baru pertama; bila tidak ada file baru, ia memilih file terbaru yang sudah ada. Karena itu, jika yt-dlp mengakhiri proses sukses tanpa menghasilkan file baru (misalnya file sudah ada/skip), respons dapat menunjuk file lama sebagai `downloaded_file`, lalu menjalankan QA atas file tersebut dan mengembalikan status `ok`. Perlu dibuktikan dengan fixture/yt-dlp stub; kandidat temuan P2 false-success/output provenance (belum diberi ID).

Kriteria penerimaan: hasil harus diambil dari path output yang dikonfirmasi oleh yt-dlp untuk invocation saat ini; jika tidak ada output baru/selesai, kembalikan status skipped/error yang eksplisit dan jangan QA file lama sebagai hasil baru.

### 37.4 Batas verifikasi

- AUD-74 dan AUD-75 adalah temuan source-level; tidak ada exploit, request fuzzing, atau runtime test dilakukan.
- Catatan kandidat AUD-76 perlu ditetapkan setelah test stub memastikan perilaku pada file yang sudah ada.
- AUD-74 dan AUD-75 memiliki bukti kode langsung. Kandidat false-success/output provenance tetap belum diberi nomor dan menunggu fixture. Section 38 kemudian menambahkan AUD-76 (quota guard) dan AUD-77 (reasoning capability). Tidak ada source produksi yang diubah.


## 38. Auto Router: kuota dan hard-lock capability — 2026-12-08

Source yang diperiksa:
- `engine/task_router.py`: `_quota_ok()`, `_model_matches()`, `_route_for()`, `select_best_route()`.
- `engine/usage_tracker.py`: `quota_status()`, `summary()`, `is_available()`.
- `tests/test_provider_free_policy.py`, `tests/test_llm_hub_routing.py`, `tests/test_usage_tracker_retry_after.py`.

### 38.1 AUD-76 — P1/P2 free-tier quota guard dapat dilewati pada fallback terakhir

Bukti:
- `_quota_ok()` mengembalikan `True` jika `usage_tracker is None`, jika provider row tidak ditemukan, jika status selain `exhausted`, dan bahkan saat exception.
- Dua loop utama memang memanggil `_quota_ok()`, tetapi fallback terakhir di `select_best_route()` (ketika `candidates` kosong) memilih provider pertama yang `_route_for()`-nya berhasil tanpa memanggil `_quota_ok()` sama sekali.
- `usage_tracker.is_available()` sendiri membaca `quota_status()`; tetapi saat summary/tracker tidak tersedia, router fail-open.
- Test `test_provider_free_policy.py` menguji model free/paid dan fallback provider, tetapi tidak menguji exhausted quota, tracker `None`, missing row, exception, atau bypass pada fallback terakhir. `test_usage_tracker_retry_after.py` menguji parsing Retry-After, bukan pemilihan rute saat kuota habis.

Dampak:
- Auto Router dapat memilih provider meskipun kuota diketahui habis jika jalur fallback terakhir digunakan; kegagalan pembacaan ledger juga dianggap tersedia.
- Ini bertentangan dengan klaim router memilih provider yang memenuhi batas kuota dan dapat menyebabkan request gagal/berulang ke provider yang sudah rate-limited.
- Klasifikasi P1 untuk jaminan fallback gratis/kuota; severity final bergantung pada apakah aplikasi harus fail-closed saat status kuota tidak diketahui. Untuk tujuan gratis tanpa billing, rekomendasi fail-closed atau minta konfirmasi eksplisit.

Kriteria penerimaan:
1. Terapkan satu predicate availability yang konsisten pada semua jalur, termasuk fallback terakhir.
2. Definisikan status `unknown/stale/error`; jangan samakan dengan `ok` tanpa kebijakan eksplisit.
3. Tambahkan test: exhausted semua provider, exhausted provider prioritas + provider kedua sehat, tracker None, row hilang, status malformed, exception, serta fallback_order kosong.
4. Pastikan tidak ada provider berbayar/kuota tidak diketahui dipilih otomatis; manual BYOK harus tetap memberi peringatan biaya/kuota.

### 38.2 AUD-77 — P2 capability contract — flag `requires_reasoning` tidak ditegakkan oleh selector

Bukti:
- `classify_task()` mengatur `requires_reasoning=True` untuk `deep_creative`.
- `_model_matches()` hanya memeriksa `requires_multimodal`; tidak memeriksa `requires_reasoning`.
- `_route_for()` memfilter `requires_tools`, tetapi tidak menguji capability reasoning sebelum memilih model.
- Katalog model dapat membawa `capabilities.reasoning`, namun flag ini tidak menjadi hard-lock di selector.

Dampak:
- Task yang diklasifikasikan sebagai riset kreatif mendalam dapat diarahkan ke model yang katalog tandai tidak memiliki capability reasoning, walaupun request profile menyatakan capability tersebut diperlukan.
- `reasoning_effort` API/provider bukan bukti bahwa model menyediakan reasoning capability; perlu bedakan effort parameter dari capability model.

Kriteria penerimaan:
1. Putuskan apakah `requires_reasoning` merupakan hard requirement atau sekadar preferensi. Jika hard requirement, filter model dengan `capabilities.reasoning` dan jelaskan fallback bila tidak tersedia.
2. Jika preferensi, ubah nama/kontrak field agar tidak menyatakan requirement.
3. Tambahkan test model reasoning false/true dan seluruh fallback chain.

### 38.3 Batas verifikasi

- Kedua temuan source-level. Belum ada test baru dijalankan atau perubahan produksi.
- Jumlah temuan unik menjadi **77** (AUD-01 sampai AUD-77); kandidat AUD-76 pada Section 37 tentang output download lama belum dipromosikan karena masih menunggu fixture tersendiri, sehingga nomor AUD-76 di Section ini merujuk pada quota guard; catatan Section 37 perlu dibaca sebagai kandidat belum bernomor.


## 39. Provider refresh pipeline dan secret transport — 2026-12-08

Source yang diperiksa:
- `engine/usage_tracker.py`: `refresh_live_catalog_and_limits()` dan `LIVE_MODEL_ENDPOINTS`.
- `engine/provider_config.py`: `provider_models()`, `catalog()`, `verify_and_fetch_models()`.
- `studio-bridge.js`: `POST /api/models/refresh`.

### 39.1 AUD-78 — P2 integration defect — hasil dynamic model refresh tidak menjadi katalog model aktif

Bukti:
- `usage_tracker.refresh_live_catalog_and_limits()` mengambil daftar model live dan menyimpan hasil ke `cfg["dynamic_models"][provider]`.
- `provider_config.provider_models()` membangun model aktif dari `cfg["verified_models"]`; tidak membaca `dynamic_models`.
- `provider_config.catalog()` menggunakan `provider_models()` untuk seluruh provider.
- Endpoint `/api/models/refresh` memanggil `usage_tracker.py refresh` dan mengembalikan hasil sync, tetapi jalur katalog aktif yang diperiksa tidak mengonsumsi field `dynamic_models`.

Dampak:
- UI dapat menerima pesan refresh/sinkronisasi model berhasil, tetapi model baru hasil refresh tidak otomatis muncul di katalog pilihan aktif hanya dari data `dynamic_models` tersebut.
- Pengguna perlu melakukan verifikasi provider terpisah (`verify_and_fetch_models`) yang menulis `verified_models`; perbedaan fungsi refresh vs verify tidak jelas pada kontrak UI/API.

Kriteria penerimaan:
1. Satukan sumber data katalog: refresh harus memperbarui katalog yang benar-benar dibaca selector, dengan aturan free-tier/capability tetap diterapkan.
2. Atau ubah label dan kontrak refresh agar jelas bahwa itu hanya sinkronisasi metadata/kuota, bukan refresh pilihan model.
3. Uji model baru muncul/hilang setelah refresh, restart, key change, dan provider verification; model berbayar tidak boleh masuk Auto Router.

### 39.2 AUD-79 — P1 potential secret exposure — Gemini key dikirim sebagai query parameter pada usage refresh

Lokasi: `engine/usage_tracker.py`, `refresh_live_catalog_and_limits()`, cabang Gemini.

Bukti:
- Request Gemini untuk daftar model dibentuk dengan `url_with_key = f"{url}?key={key}"` dan header hanya `Accept`.
- Jalur verifikasi provider utama di `engine/provider_config.py` sudah memakai header `x-goog-api-key`.
- Query string berpotensi masuk ke access/proxy logs, diagnostics, URL telemetry, atau pesan error pada lapisan jaringan; key tidak perlu ditempatkan di URL untuk API tersebut.

Dampak:
- Memperbesar permukaan kebocoran API key dibandingkan header; belum ada bukti key benar-benar tercatat di log aplikasi Content Studio.
- Klasifikasi P1 potensial karena menyangkut credential; remediasi disarankan memakai `x-goog-api-key` konsisten dan memastikan exception/log redaction.

Kriteria penerimaan:
1. Hapus API key dari URL; gunakan header `x-goog-api-key`.
2. Redaksi key dari exception, log, telemetry, dan output API.
3. Tambahkan test yang memastikan URL tidak mengandung key dan header berisi key, serta test bahwa error provider tidak mengembalikan secret.

### 39.3 Batas verifikasi

- Temuan source-level; tidak ada request provider live atau pemeriksaan log jaringan yang dilakukan.
- Jumlah temuan unik menjadi **79** (AUD-01 sampai AUD-79). Tidak ada source produksi yang diubah.


## 40. Bootstrap extraction, dependency readiness, dan render output QA — 2026-12-08

Baseline yang diperiksa adalah `main` pada saat audit, bukan PR draft yang belum merge:
- `android/app/src/main/java/com/contentstudio/app/runtime/BootstrapInstaller.kt`
- `android/app/src/main/java/com/contentstudio/app/runtime/LinuxRuntimeManager.kt`
- `android/app/src/main/assets/studio-bridge.js`, `executeRenderPipeline()`
- `engine/build.py`, `mix_and_finalize()` dan `render_pipeline()`
- `engine/assets/qa_gate.py`, `verify_asset()`

### 40.1 AUD-80 — P1 supply-chain/filesystem integrity — bootstrap ZIP extraction di main belum membatasi entry path dan symlink failures ditelan

Bukti source pada `BootstrapInstaller.kt`:
- Entry file diekstrak dengan `File(stagingPath, entry.name)` tanpa pemeriksaan canonical path berada di bawah staging root pada file yang diperiksa.
- Tidak ada batas jumlah ZIP entries, ukuran per entry, atau total expanded bytes pada loop extraction.
- `SYMLINKS.txt` membangun `linkPath` langsung dari nama path di arsip dan target dari teks arsip; tidak ada validasi canonical link path/target sebelum symlink dibuat.
- Exception `Os.symlink()` ditangkap, hanya dilog, lalu installer tetap melanjutkan dan memindahkan staging tree ke prefix seolah instalasi berhasil.
- Kode ini berada di `main` baseline. PR #1 sebelumnya memiliki sebagian hardening ZIP/symlink pada draft yang belum merge; perbaikan draft tidak boleh dianggap berlaku pada main.

Dampak:
- Jika asset bootstrap salah, rusak, atau terganti, entry traversal/symlink dapat menulis atau mengarahkan path di luar staging root, dan arsip bomb dapat menghabiskan storage.
- Symlink penting yang gagal dibuat tidak menghentikan instalasi, sehingga prefix dapat dinyatakan terpasang meski tidak konsisten.
- Arsip bootstrap saat ini dikemas sebagai APK asset tepercaya; ini mengurangi paparan input eksternal langsung, tetapi tidak menghilangkan risiko supply-chain/build artifact atau corrupted asset.

Kriteria penerimaan:
1. Normalisasi setiap entry dan pastikan canonical destination berada di bawah canonical staging root; tolak absolute path, `.`, backslash traversal, drive prefix, NUL, duplicate/conflicting entries.
2. Terapkan entry-count, per-entry expanded-size, total expanded-size, dan batas panjang nama yang sesuai ukuran bootstrap resmi.
3. Validasi link path serta symlink target; hanya izinkan target yang berada dalam prefix/staging atau daftar target sistem yang ditetapkan secara eksplisit.
4. Setiap symlink wajib berhasil atau instalasi gagal dan staging dibersihkan; jangan lanjut ke prefix commit dalam kondisi parsial.
5. Tambahkan fixture ZIP normal, traversal, absolute, duplicate, symlink escape, broken symlink, oversized entry, dan ZIP bomb; uji instalasi ulang/interupsi.

### 40.2 AUD-81 — P1/P2 setup integrity — dependency optional dilaporkan “terverifikasi” walau command gagal atau tidak menguji binary

Bukti source pada `LinuxRuntimeManager.kt`:
- Instalasi FFmpeg menjalankan rangkaian `apt-get .. || true`, `dpkg-deb .. || true`, dan `chmod .. || true`; setelah command, kode hanya memeriksa `ffmpegBin.exists()`, tidak menjalankan `ffmpeg -version` atau `ffprobe -version`. Bila binary tidak ada, setup tetap lanjut dengan warning, padahal video render bergantung pada FFmpeg.
- Edge TTS install command menggunakan `python3 -c "import edge_tts" .. || pip install .. || .. || true`; setelah `runInPrefix()` kembali tanpa exception, log selalu menyatakan `edge-tts terverifikasi`, tanpa memeriksa exit code atau mengulang import test.
- Dampak: setup dapat tampak sukses tetapi fitur video/TTS tidak siap; khusus Edge TTS, pesan sukses dapat salah walau modul tidak terpasang.

Kriteria penerimaan:
1. Pisahkan dependency wajib untuk fitur yang dijanjikan dari optional dependency; jika render video wajib, setup harus memverifikasi FFmpeg + FFprobe dapat dieksekusi atau memberi status fitur unavailable yang jelas.
2. Jalankan `ffmpeg -version`, `ffprobe -version`, `python -c 'import edge_tts'` dan periksa exit code/output aktual.
3. Jangan menulis status “terverifikasi” sebelum probe sukses; simpan status capability per dependency dan tampilkan pada Setup/Settings.
4. Uji network failure, repository unavailable, paket parsial, executable ada tetapi tidak dapat dijalankan, serta retry.

### 40.3 AUD-82 — P1/P2 media integrity — final render hanya divalidasi sebagai file non-kosong, bukan media yang benar-benar playable

Bukti:
- Android `executeRenderPipeline()` setelah FFmpeg final hanya memeriksa `exists()` dan `size > 0`, lalu menyimpan `proj.output_file` dan menandai `job.status = 'done'`.
- Tidak ada pemanggilan FFprobe atau `qa_gate.verify_asset()` pada hasil akhir di jalur ini; tidak diverifikasi stream video/audio, duration > 0, resolusi sesuai pilihan, codec/container, atau kemampuan decode.
- Python `engine/build.py` memanggil `mix_and_finalize()`, yang setelah FFmpeg return code 0 langsung `os.replace(tmp_full_file, target_full_file)` tanpa probe final output. Exit code 0 dan file ada bukan bukti output valid secara menyeluruh.
- `qa_gate.py` mempunyai pemeriksaan FFprobe untuk video/audio, tetapi integrasi ke kedua jalur final render yang diperiksa tidak ditemukan.

Dampak:
- File terpotong, salah stream, durasi nol/tidak sesuai, atau resolusi salah dapat masuk Gallery sebagai hasil render sukses; validasi terjadi terlalu dini pada segmen/plan atau hanya berdasarkan exit code.
- Tidak ada klaim bahwa kerusakan ini sudah direproduksi; temuan adalah kekurangan post-render acceptance gate source-level.

Kriteria penerimaan:
1. Render output ke file sementara unik, jalankan FFprobe, pastikan video stream, resolusi, frame rate, duration > 0, audio stream sesuai kontrak, dan ukuran minimal.
2. Lakukan decode smoke test pada awal/tengah/akhir atau `ffmpeg -v error -i output -f null -` sebelum atomic rename ke final path.
3. Jika validasi gagal, jangan set job done dan jangan ubah `output_file`; simpan diagnostic yang aman dan hapus/karantina file parsial.
4. Uji video-only, video+VO, video+BGM, dual audio, subtitle, transisi, storage penuh, process kill, dan FFmpeg return-code 0 dengan output invalid.

### 40.4 AUD-83 — P2 export integrity — kegagalan ekspor audio stems tidak mengubah status render

Bukti:
- `engine/build.py` saat `export_stems=True` menjalankan dua `subprocess.run()` untuk voice.wav dan bgm.wav, tetapi tidak memeriksa `returncode` atau memastikan file output ada dan valid.
- Fungsi tetap mencetak “Stems berhasil diekspor” dan mengembalikan `target_full_file` meski proses ekspor stem gagal.

Dampak:
- Paket output dapat tidak lengkap sementara pengguna melihat render sukses dan pesan ekspor berhasil.
- Ini tidak selalu membatalkan video utama, tetapi kontrak opsi export_stems tidak terpenuhi.

Kriteria penerimaan:
1. Validasi setiap stem yang diminta dan kembalikan status hasil per artefak.
2. Pisahkan status video utama dari status optional stems; jangan laporkan stems sukses jika command gagal atau output hilang.
3. Tambahkan test FFmpeg gagal untuk voice stem dan BGM stem, serta kasus input audio tidak tersedia.

### 40.5 Batas verifikasi

- AUD-80–83 merupakan temuan source-level pada `main`; belum dilakukan fixture ZIP, instalasi Android, render fixture, FFprobe, atau fault injection.
- Draft PR yang belum merge tidak mengubah baseline `main` dan perlu dievaluasi ulang saat PR direvisi/diintegrasikan.
- Jumlah temuan unik menjadi **83** (AUD-01 sampai AUD-83). Tidak ada source produksi yang diubah atau test suite dijalankan dalam audit ini.


## 41. Media download QA result contract dan asset fallback — 2026-12-08

Source: `engine/media_fetcher.py`, fungsi `download()` (sekitar baris 490–625), serta caller Bridge `downloadMedia()`.

### 41.1 AUD-84 — P1/P2 false-success — download command mengembalikan status `ok` walau file tidak ada atau Auto-QA menolak hasil

Bukti:
- Setelah yt-dlp selesai, fungsi mencari file baru pada direktori `library/media`; bila tidak ada file baru, ia memilih file terbaru yang sudah ada. (Kandidat false provenance yang dicatat pada Section 37.)
- Bila direktori kosong atau tidak ada file, `downloaded_file` tetap `None`, tetapi response akhir tetap `status: ok`.
- Bila file ditemukan, fungsi menjalankan `run_qa(target_check)` dan menyimpan hasil ke field `qa`, tetapi tidak memeriksa `qa_res` untuk menentukan status keseluruhan.
- Jadi `status: ok` hanya menandakan proses Python mencapai akhir tanpa exception; bukan bahwa file baru berhasil dibuat atau lolos QA.
- Caller Bridge `downloadMedia()` mem-parsing JSON tersebut dan mengembalikan response sesuai status proses; kontrak status sukses dari engine karenanya dapat menyesatkan UI.

Dampak:
- UI berpotensi melaporkan unduhan sukses dengan file null, file lama, atau file yang QA-nya `ok:false`.
- Aset yang gagal QA masih dapat ditampilkan/dipakai downstream bila caller tidak memeriksa field `qa.ok` secara eksplisit.
- Ini temuan kontrak source-level; belum dilakukan stub yt-dlp atau request runtime.

Kriteria penerimaan:
1. Catat output path spesifik invocation ini; jangan pilih file lama berdasarkan mtime sebagai fallback.
2. Jika tidak ada output baru, kembalikan status `skipped`/`error` yang eksplisit dan `file: null`.
3. Jika QA gagal, kembalikan status `rejected`/`error`, jangan tandai download sukses dan jangan copy ke workspace.
4. Uji sukses baru, yt-dlp sukses tanpa output, file lama saja, file baru corrupt/HTML, QA fail, copy workspace gagal, serta dua download paralel.
5. Gunakan nama file hasil yt-dlp yang tepat (print after move / output template unik) dan hindari memilih arbitrary `new_files[0]` ketika lebih dari satu file muncul.

### 41.2 Batas verifikasi

- AUD-84 dikonfirmasi dari kontrol alur source; belum direproduksi menggunakan stub atau runtime.
- Jumlah temuan unik menjadi **84** (AUD-01 sampai AUD-84). Tidak ada source produksi yang diubah atau test dijalankan.

## 42. Asset worker isolation, bounded downloads, dan QA fail-open — 2026-12-08

Baseline: `main`; source diperiksa pada `engine/assets/qa_gate.py`, `engine/assets/stock_worker.py`, `engine/assets/generate_worker.py`, `engine/assets/clip_worker.py`, dan `engine/assets/router.py`.

### 42.1 AUD-85 — P1/P2 QA fail-open untuk image/audio saat dependency verifikasi tidak tersedia

Bukti:
- `qa_gate.verify_asset()` (sekitar baris 243–282) menolak video ketika FFprobe tidak tersedia, tetapi untuk audio `probe is None` tidak menghasilkan penolakan. Audio tetap dapat lolos hanya berdasarkan magic bytes dan ukuran minimal.
- Untuk image, kegagalan import Pillow ditangkap `ImportError: pass`; bila frame statistics juga unavailable, fungsi berakhir dengan `Aset valid` setelah pemeriksaan magic bytes dan ukuran. Jadi image tidak benar-benar diuji decode/resolusi ketika Pillow tidak tersedia.
- Catatan di docstring menyebut pemeriksaan degradable, tetapi status boolean tetap `True`; caller router memperlakukan itu sebagai QA pass.

Dampak:
- File audio rusak atau image yang hanya memiliki header valid dapat diterima sebagai aset valid pada instalasi yang tidak memiliki dependency QA.
- Kebijakan QA berbeda per jenis media dan tidak memberi caller status `verified` versus `verification_skipped` yang dapat dipakai untuk mencegah publish/render final.

Kriteria penerimaan:
1. Bedakan `PASS`, `FAIL`, dan `INDETERMINATE`; jangan menyamakan dependency tidak tersedia dengan pass untuk workflow yang mensyaratkan QA.
2. Verifikasi image melalui decoder yang wajib tersedia atau nyatakan capability image-QA unavailable; audio wajib FFprobe bila durasi/stream merupakan acceptance criterion.
3. Tambahkan test dependency absent, image header-only/truncated, corrupt audio, audio tanpa stream, dan valid media; pastikan status indeterminate tidak dianggap lulus.

### 42.2 AUD-86 — P1/P2 resource exhaustion — unduhan worker membaca response penuh ke RAM tanpa batas ukuran

Bukti:
- `stock_worker._download()` melakukan `resp.read()` penuh ke `bytes` sebelum menulis file; tidak ada batas byte atau streaming chunk.
- `generate_worker._download_bytes()` juga melakukan `resp.read()` penuh dan dipakai Pollinations serta URL gambar OpenAI.
- `clip_worker.fetch_still_from_url()` membaca seluruh thumbnail dengan `resp.read()` tanpa batas ukuran.
- Pada `stock_worker`, hasil unduhan minimal 1 KB saja yang diperiksa; tidak ada maksimum. `generate_worker` hanya memeriksa magic bytes setelah seluruh response berada di RAM.

Dampak:
- Response besar atau server yang mengirim data berlebihan dapat menghabiskan RAM dan membuat proses worker/Android kehabisan memori; dampak membesar bila beberapa job berjalan bersamaan.
- Batas yt-dlp `MAX_CLIP_BYTES` tidak melindungi jalur HTTP stock/generator/thumbnail ini.

Kriteria penerimaan:
1. Gunakan streaming chunk dengan batas maksimum terpisah untuk image, thumbnail, dan stock media; hormati Content-Length bila tersedia tetapi tetap hitung byte aktual.
2. Tulis ke file `.part` unik, validasi magic bytes/decoder, lalu atomic rename; hapus file parsial saat gagal/cancel.
3. Terapkan timeout total, batas redirect/host sesuai kebijakan provider, dan batas jumlah download paralel.
4. Uji Content-Length palsu/tidak ada, response chunked oversized, koneksi terputus, file invalid, serta dua download paralel.

### 42.3 AUD-87 — P1/P2 race condition — clip worker menggunakan satu temporary filename per scene untuk semua invocation

Bukti:
- `clip_worker.fetch_clip()` membangun `raw_path` sebagai `../.clip_tmp/scene_<index>_raw.mp4`; nama tidak mengandung job ID, nonce, atau lock.
- Setiap invocation menghapus file tersebut sebelum download, lalu yt-dlp menulis ke path yang sama. Normalisasi menulis ke output scene yang sama.
- Bridge/engine dapat menerima permintaan produksi bersamaan; tidak ditemukan koordinasi lock per project+scene pada fungsi worker yang diperiksa.

Dampak:
- Dua job pada project dan scene index sama dapat saling menghapus/menimpa raw clip, membaca file job lain, atau mengembalikan hasil campuran. Bukti ini menunjukkan race window pada desain path; belum direproduksi dengan dua proses.

Kriteria penerimaan:
1. Gunakan temporary directory/file unik per invocation (mis. job UUID) dan output staging terisolasi.
2. Gunakan lock/idempotency per project+scene untuk commit final, atau definisikan aturan last-write-wins yang eksplisit.
3. Bersihkan hanya artefak milik invocation sendiri; atomic rename setelah QA lolos.
4. Uji dua worker untuk scene sama, scene berbeda, cancellation, process kill, dan retry setelah crash.

### 42.4 AUD-88 — P2 data integrity — anti-duplicate stock ledger dapat kehilangan update pada job paralel atau gagal diam-diam

Bukti:
- `stock_worker.mark_used()` melakukan read-modify-write pada `used_assets.json` tanpa lock dan menulis langsung ke file final, bukan temp+atomic replace.
- Exception saat menulis ledger ditelan (`except Exception: pass`); pemanggil tetap melanjutkan dan mengembalikan hasil aset sukses.
- Dua job paralel dapat membaca snapshot lama lalu saling menimpa; kegagalan tulis juga membuat aset tidak tercatat sehingga dapat dipilih ulang.

Dampak:
- Aturan anti-duplikasi antar-scene/proyek tidak konsisten ketika produksi paralel atau storage bermasalah. Ini terutama kualitas hasil dan integritas metadata, bukan bukti file media rusak.

Kriteria penerimaan:
1. Serialisasi update ledger (lock/transaksi database) dan tulis atomik.
2. Kembalikan status pencatatan ledger terpisah dari status file media; jangan sembunyikan kegagalan persistensi.
3. Uji dua worker menandai aset berbeda bersamaan, disk penuh, JSON korup, dan proses mati saat commit.

### 42.5 Batas verifikasi

- AUD-85–88 adalah temuan source-level; belum ada test race, simulasi RAM, file fixture rusak, atau runtime device.
- Total temuan unik menjadi **88** (AUD-01 sampai AUD-88). Tidak ada source produksi yang diubah dan tidak ada test suite dijalankan pada pembaruan ini.

## 43. Voiceover/TTS dan audio mastering workspace boundary — 2026-12-08

Baseline: `main`, `android/app/src/main/assets/studio-bridge.js` (`handleTts`, `handleAudioMaster`) dan pemanggilan `/tts`, `/audio/master`.

### 43.1 AUD-89 — P1 confirmed source-level path escape — audio mastering tidak membatasi input path ke workspace

Bukti:
- `handleAudioMaster()` membaca `body.file`, lalu membentuk `inputPath = path.resolve(wsPath, relOrFileName)`.
- Jika path tersebut tidak ada, fallback hanya mencoba `path.resolve(wsPath, 'audio', path.basename(relOrFileName))`.
- Bila path pertama ada dan merupakan file, handler langsung melanjutkan. Tidak ada pemeriksaan `path.relative(wsPath, inputPath)` atau canonical containment yang menolak `.`, absolute path, maupun symlink keluar workspace.
- Output dibuat di `inputDir` yang berasal dari `path.dirname(inputPath)` dengan nama turunan `<base>_master.m4a`; FFmpeg dipanggil dengan `-y`.

Dampak:
- Pemanggil endpoint yang memiliki token Bridge dapat meminta FFmpeg membaca file di luar workspace dan menulis file hasil di direktori file input tersebut. Ini melewati batas isolasi workspace yang seharusnya.
- Temuan ini adalah kelemahan kontrol path pada source; belum dilakukan request eksploitasi di perangkat. Eksploitabilitas praktis bergantung pada siapa yang dapat mengakses token Bridge dan izin filesystem proses.

Kriteria penerimaan:
1. Tolak absolute path dan normalisasi relative path terhadap workspace audio root yang ditetapkan; canonical/realpath harus tetap di bawah root.
2. Tolak symlink yang keluar dari root; lakukan validasi setelah resolve dan sebelum spawn FFmpeg.
3. Output wajib berada di direktori output audio workspace, bukan di direktori arbitrary input.
4. Tambahkan test `./`, nested traversal, absolute path, symlink escape, valid `audio/name.ext`, serta path yang berubah antara validasi dan open bila race dapat terjadi.

### 43.2 AUD-90 — P2 output integrity — audio mastering menandai sukses berdasarkan exit code dan file non-kosong saja

Bukti:
- `handleAudioMaster()` menjalankan FFmpeg langsung ke `outputPath` final dengan `-y`.
- Saat process close, status `ok` diberikan jika exit code 0 dan output ada serta ukurannya > 0.
- Tidak ada output staging `.part`, atomic rename, FFprobe, validasi stream audio/duration, atau decode test sebelum file dilaporkan sukses.
- Ini terpisah dari AUD-82: temuan ini khusus endpoint mastering audio, bukan final video render.

Dampak:
- File audio parsial/invalid dapat tertinggal jika proses terputus, dan keberadaan file non-kosong tidak cukup membuktikan hasil mastering playable.

Kriteria penerimaan:
1. Render ke file temp unik di direktori output workspace; periksa exit code, FFprobe audio stream, duration > 0, codec/container, dan decode smoke test.
2. Atomic rename setelah QA; hapus temp saat gagal/cancel.
3. Uji file audio valid, input corrupt, disk penuh, FFmpeg exit 0 dengan output invalid, kill process, dan dua mastering paralel.

### 43.3 AUD-91 — P2 resource control — TTS tidak memiliki batas panjang naskah khusus atau pembatasan job paralel pada handler

Bukti:
- `handleTts()` menerima `body.text` setelah `readJsonBody()`; handler tidak menerapkan batas karakter/token khusus TTS sebelum menulis file teks dan menjalankan `python -m edge_tts`.
- Batas parser JSON umum (2 MiB) bukan batas operasional TTS yang mempertimbangkan durasi, memori, waktu proses, atau ukuran hasil.
- Setiap request membuat proses Edge TTS sendiri; tidak tampak semaphore/queue/concurrency cap pada handler yang diperiksa.
- Nama output `tts_${Date.now()}.mp3` tidak memiliki random suffix; dua request pada workspace yang sama dalam satu milidetik berpotensi memilih nama output sama.

Dampak:
- Request panjang atau paralel dapat menumpuk proses, memakai jaringan/CPU/storage, dan memperbesar risiko benturan nama file. Belum ada stress test atau reproduksi timestamp collision.

Kriteria penerimaan:
1. Tetapkan batas karakter yang realistis, estimasi durasi, timeout, dan batas ukuran output.
2. Gunakan job ID/UUID untuk output dan temp file, bukan timestamp saja.
3. Batasi concurrency per workspace/perangkat dan berikan status antrean/cancel.
4. Validasi hasil MP3 dengan FFprobe sebelum status sukses; uji input batas maksimum, timeout, dua request simultan, dan kegagalan jaringan.

### 43.4 Batas verifikasi

- AUD-89–91 merupakan temuan source-level; belum dilakukan request Bridge, stress test TTS, FFprobe fixture, atau uji Android.
- Total temuan unik menjadi **91** (AUD-01 sampai AUD-91). Tidak ada source produksi yang diubah atau test suite dijalankan.

## 44. Test inventory aktual dan gap verifikasi — 2026-12-08

Audit tree `main` menunjukkan 10 file test aktif di direktori `tests/`, dengan 53 test case berdasarkan deklarasi test yang diperiksa. Ini adalah inventory source, bukan jumlah test yang dijalankan pada sesi ini.

| File | Jumlah test | Fokus yang benar-benar diuji dari source test |
|---|---:|---|
| `test_android_backup_security.py` | 3 | Manifest backup dan exclusion rules |
| `test_android_runtime_security.py` | 1 | Proxy legacy tidak dikirim/dijalankan |
| `test_bridge_auth.test.js` | 4 | Token Bridge, bearer auth, pembatasan query token untuk media GET |
| `test_generate_worker_policy.py` | 6 | Paid image provider opt-in, fallback Pollinations, Gemini key header |
| `test_legacy_router_free_policy.py` | 8 | Legacy provider routing, Retry-After, key identifier, free variant |
| `test_llm_hub_routing.py` | 5 | Explicit provider/model failure dan fallback, Antigravity block |
| `test_provider_free_policy.py` | 11 | Free model catalog, paid exclusion, provider key invalidation, Gemini header |
| `test_provider_model_selection.py` | 4 | Verified model selection dan explicit model preservation |
| `test_reference_dna.py` | 7 | Aspect ratio, resolution, scene contract, DNA validation |
| `test_usage_tracker_retry_after.py` | 4 | Retry-After parsing dan retry deadline |
| **Total** | **53** | **Provider/policy dan beberapa Android security contract; bukan E2E produk** |

### 44.1 Area kritis yang belum memiliki test spesifik yang ditemukan dalam inventory

- ZIP bootstrap extraction: traversal, symlink escape/failure, ZIP bomb, partial install cleanup.
- Workspace boundary/canonical path: read/delete sibling prefix, symlink escape, audio mastering `./`/absolute path.
- Android import: malicious DISPLAY_NAME, duplicate overwrite, file size cap, partial copy cleanup.
- Media download: filename traversal, stale-file selection, QA rejected, no-output false success, parallel download.
- Asset workers: bounded response size, corrupted image/audio, QA dependency absent, clip temp collision, stock ledger concurrent update.
- Final render dan audio mastering: FFprobe/decode acceptance, atomic output, process kill, disk full, retry/recovery.
- TTS: input length, voice/rate/pitch validation, output decode, timeout, duplicate filename, concurrency cap, cancellation.
- UI/API contract: Home attachment URI upload, SSE chat terminal states, provider settings persistence, Gallery stream/range, render poll error/backoff, workspace state after process death.
- Runtime/device: install APK, bootstrap real Android, battery/process recreation, real FFmpeg/FFprobe, TTS, storage permissions, low-memory operation.

### 44.2 Batas cakupan test saat ini

- Test provider sebagian besar menggunakan mock/fake response; tidak membuktikan harga aktual, ketersediaan, quota, region, billing, atau kapabilitas model live.
- Android workflow compile Kotlin, tetapi tidak menggantikan instrumented/device test.
- Keberhasilan CI yang sudah dicatat di Section 27/35 hanya membuktikan test job yang ada pada commit terkait, bukan seluruh alur produk.
- Pada pembaruan ini test tidak dieksekusi ulang; inventory dibuat dari isi file di baseline `main`.

### 44.3 Prioritas backlog remediasi untuk rencana Fase 1 (belum dimulai)

| Prioritas | Kelompok temuan | Acceptance gate minimum sebelum dinyatakan selesai |
|---|---|---|
| P0 — security/data boundary | AUD-80, AUD-89, AUD-29 dan temuan import/download path terkait | Canonical containment, fail-closed extraction, symlink handling, fixture traversal/symlink/ZIP bomb; tidak ada akses tulis/baca di luar workspace |
| P0 — hasil palsu / integritas output | AUD-82–84, AUD-85, AUD-90 | Output render/download/audio hanya sukses setelah QA sesuai media; tidak ada stale file atau hasil indeterminate yang dianggap pass |
| P1 — free AI/provider correctness | AUD-76–79 dan provider catalog gaps | Quota unknown/exhausted tidak dipakai otomatis; model capability benar; key hanya header; refresh catalog benar-benar memengaruhi selector; no paid routing tanpa opt-in |
| P1 — data loss / reliability | AUD-59–64, AUD-67–70, AUD-74–75, AUD-87–88 | Attachment retry, atomic persistence, validasi JSON konsisten, job isolation, download bounded, no concurrent overwrite |
| P1 — feature workflow correctness | AUD-65–66, AUD-71–73 dan seluruh UI/backend mismatch | Label sesuai aksi, setting benar-benar memengaruhi engine, error state dapat dipulihkan, alur UI→Bridge→engine→output terbukti |
| P2 — operability dan capability completeness | AUD-81, AUD-83, AUD-86, AUD-91 serta Extensions gaps | Dependency capability akurat, worker resource limits, TTS queue/limits, optional exports berstatus terpisah, fitur yang dijanjikan benar-benar dapat dikelola |

### 44.4 Urutan kerja Fase 1 yang direkomendasikan (proposal, bukan otorisasi mulai)

1. **Fase 1A — security baseline:** workspace/path boundary, archive extraction fail-closed, import/download filename confinement, credential redaction. Tutup P0 security dengan unit/fixture tests.
2. **Fase 1B — output integrity:** standardize PASS/FAIL/INDETERMINATE QA contract; post-render FFprobe/decode; download provenance; atomic finalization untuk video, image, audio, stems.
3. **Fase 1C — provider correctness:** quota fail-closed, live catalog source-of-truth, capability-aware model routing, provider fallback and key transport.
4. **Fase 1D — reliability and persistence:** job IDs/locks, atomic writes, retry/cancel/recovery, upload limits, process restart, render polling and UI state.
5. **Fase 1E — workflow E2E:** Home/Chat attachments, Research mode, Board/scene pipeline, TTS/record/import/mastering, Gallery, Settings, Workspace and Extensions.
6. **Fase 1F — device acceptance:** Android 13 target device plus minimum 4 GB RAM profile; network interruption, low storage, background/foreground, process kill, reinstall and recovery.

Setiap kelompok harus mempunyai test evidence dan tidak boleh ditutup hanya berdasarkan source edit atau compile. Fase 1A–1F adalah usulan sequencing; seluruhnya tetap NOT STARTED sampai Fase 0 selesai dan pengguna memberi persetujuan eksplisit.

### 44.5 Batas verifikasi

- Inventory ini mencakup 10 file test yang ditemukan pada tree baseline; belum mengklaim tidak ada test lain di workflow atau script di luar direktori tersebut.
- Jumlah 53 adalah deklarasi test case yang dibaca, bukan hasil eksekusi.
- Temuan unik tetap **91** (AUD-01 sampai AUD-91). Tidak ada source produksi yang diubah atau test dijalankan.

## 45. Rekonsiliasi ulang status PR draft terhadap main terkini — 2026-12-08

PR #1 dan #2 diperiksa ulang melalui metadata PR dan compare `main..head` saat audit:

| PR | Status | Head branch | Ahead dari main | Behind dari main | Mergeable |
|---|---|---|---:|---:|---|
| #1 — Security and reliability hardening for ContentStudio | OPEN / DRAFT | `codex/security-hardening` | 274 | 91 | false |
| #2 — Audit & perbaikan keamanan, routing gratis, dan guardrail produksi | OPEN / DRAFT | `audit/security-workspace-provider-fixes` | 120 | 91 | false |

Bukti compare:
- Keduanya memiliki merge base `a3c24864851aad70155d4c580ac560daf840bb52`.
- Baseline `main` saat compare adalah `a3c24864851aad70155d4c580ac560daf840bb52`.
- PR #1 metadata: 24 changed files pada PR, 98 commits, updated 2026-12-06; compare main/head menunjukkan 43 changed paths karena divergence.
- PR #2 metadata: 34 changed files, 120 commits, updated 2026-12-06; compare menunjukkan 34 changed paths.
- Kedua PR masih draft dan tidak mergeable; perubahan PR tidak aktif pada `main`.

Implikasi:
- Jangan merge salah satu PR langsung ke main sebagai satu kesatuan. Keduanya tertinggal 91 commit dari main dan bercabang dari merge base yang sama; risiko konflik/regresi besar.
- Perbaikan yang masih dibutuhkan harus dipilih per commit/per file, direbase atau diport ke branch baru dari main terkini, lalu dites ulang terhadap test suite aktual.
- CI sukses historis pada head PR bukan bukti kompatibilitas terhadap main terkini setelah 91 commit divergensi.

Keputusan audit: PR #1 dan #2 tetap **NOT ACCEPTED FOR MERGE** sampai rebase/port selektif, review ulang seluruh patch yang relevan, CI pada main terbaru, serta test runtime/device sesuai risiko.

### 45.1 Batas verifikasi

- Status, branch refs, ahead/behind, merge base, dan mergeable dibaca ulang dari GitHub pada 2026-12-08.
- Tidak ada PR yang diubah, direbase, ditutup, atau digabung. Tidak ada source produksi yang diubah dan tidak ada test run.
## 46. Re-audit provider routing, quota fail-open, and live catalog contract — 2026-12-08

Baseline `main` terbaru yang ditemukan tetap `a3c24864851aad70155d4c580ac560daf840bb52` (commit terakhir pada repository). File provider yang diperiksa ulang memiliki blob berikut: `engine/task_router.py` `38678ab49114115446f2e6df9b0b0bf38ae45275`, `engine/provider_config.py` `240873774f0b92f88f90ab4ed3cafefc08915dee`, `engine/usage_tracker.py` `a12d435847506dab61f9b1fc2a733dbacdb0541e`, dan `engine/llm_hub.py` `96f8dd363336d24e1e4a8616851dd367aef9cc2d`.

Re-audit mengonfirmasi bahwa temuan provider sebelumnya belum tertutup pada baseline:

- **AUD-76 — quota guard masih fail-open dan fallback terakhir melewati quota guard (P1).** `task_router._quota_ok()` mengembalikan `True` jika tracker `None`, tracker tidak dikenal, provider row tidak ditemukan, atau terjadi exception. Untuk row dict, status yang hilang juga default ke `ok`. Lebih kritis, loop terakhir ketika `candidates` kosong membangun route pertama tanpa memanggil `_quota_ok()`. Jadi status kuota unknown/error tidak menahan pemilihan otomatis dan fallback terakhir dapat melewati kuota. Lokasi: `engine/task_router.py` sekitar baris 205–218 dan 294–299. Reproduksi unit deterministik belum dijalankan.
- **AUD-77 — reasoning capability belum menjadi hard constraint (P1).** `classify_task()` menandai `requires_reasoning` untuk `deep_creative`, tetapi `_model_matches()` hanya memeriksa multimodal; tidak memeriksa `capabilities.reasoning`. Model tanpa reasoning dapat dipilih untuk tugas yang mensyaratkannya. Lokasi: `engine/task_router.py` sekitar baris 177–191 dan 220–225.
- **AUD-78 — live catalog refresh tidak menjadi source-of-truth selector (P1).** `refresh_live_catalog_and_limits()` menyimpan hasil ke `cfg["dynamic_models"]`, sedangkan `provider_models()` membangun daftar aktif dari `cfg["verified_models"]`. Tidak ada konsumsi `dynamic_models` pada jalur selector yang diperiksa. Refresh dapat melaporkan model baru tanpa membuatnya tersedia untuk pemilihan.
- **AUD-79 — Gemini key dikirim dalam query URL pada refresh (P1 security).** `usage_tracker.refresh_live_catalog_and_limits()` membangun `../models?key=<API_KEY>` dan tidak menggunakan header `x-goog-api-key` yang dipakai adapter request utama. Ini berpotensi mengekspos credential pada URL telemetry/proxy/access log. Live call tidak dilakukan.
- **Bukti tambahan untuk AUD-100 — capability OpenRouter Free Router diklaim tanpa verifikasi model terpilih (P1).** `provider_models("openrouter")` menambahkan `openrouter/free` secara statis dengan `multimodal=True`, `tools=True`, dan `reasoning=True`. Router kemudian mempercayai metadata ini. Tidak ada bukti pada jalur tersebut bahwa model aktual yang dipilih Free Router memenuhi capability tersebut. Hasil dapat diarahkan ke model yang tidak kompatibel dengan kebutuhan multimodal/tools/reasoning.
- **AUD-93 — quota baseline ditampilkan sebagai angka tetap tanpa provenance/freshness yang terjamin (P1/P2).** `BASELINE_LIMITS` menyimpan nilai request/day dan RPM statis untuk Gemini, Groq, OpenRouter dan beberapa provider lain. Batas nyata dapat berbeda menurut model, tier akun, region, tanggal, dan kebijakan provider. Tracker mencampurkan baseline dengan live header/metadata; angka tetap tidak boleh disajikan sebagai kuota akun yang terverifikasi. Belum ada validasi live atau timestamp/authority gate yang memastikan angka tersebut masih berlaku.

### 46.1 Status verifikasi dan implikasi

- Re-audit source-level terhadap `main` mengonfirmasi AUD-76–AUD-79 masih ada; tidak ada bukti patch dari draft PR sudah masuk ke baseline.
- Pemeriksaan source juga menemukan AUD-93; bukti OpenRouter Free Router pada paragraf sebelumnya memperkuat AUD-100. Temuan ini menambah inventory, bukan menambah persentase progres: audit live provider, harga, kuota, wilayah, capability aktual, dan credential transport belum diverifikasi melalui koneksi provider.
- Tidak ada API key yang diminta atau digunakan, tidak ada provider live yang dipanggil, dan tidak ada test suite yang dijalankan pada pembaruan ini. Karena itu tidak ada klaim bahwa provider/model tersedia atau gratis saat ini.
- Kesimpulan untuk persyaratan gratis: Auto route harus berhenti dengan status yang jelas ketika free status/kuota/capability tidak dapat dibuktikan. Jangan memilih provider/model lain yang berpotensi berbayar secara otomatis. Manual BYOK harus diberi label bahwa biaya ditentukan oleh akun pengguna.
- Reproduksi terisolasi yang masih diperlukan: tracker `None`, missing provider row, missing/unknown status, exception, exhausted quota, dan fallback terakhir; model tanpa reasoning; refresh `dynamic_models` versus selector; serta mock Free Router yang memilih model tanpa capability yang diminta.

Batas audit: temuan AUD-93 adalah kesimpulan source-level dari metadata statis; dampak aktual terhadap provider/model live belum dibuktikan. Tidak ada source produksi diubah dan tidak ada test run.
Tambahan hasil tracing jalur pemanggilan dan ledger kuota:

- **AUD-94 — usage ledger rentan lost update saat request paralel (P1/P2).** `record_usage()`, `update_from_headers()`, dan `mark_retry_after()` masing-masing menjalankan load → mutate → save tanpa lock atau transaksi. Dua request bersamaan dapat membaca snapshot yang sama dan saling menimpa jumlah request/token atau retry deadline. `save_ledger()` juga mengembalikan `False` pada kegagalan, tetapi pemanggil tidak memeriksa hasilnya. Lokasi: `engine/usage_tracker.py` sekitar baris 90–160 dan 200–290. Belum direproduksi dengan concurrent test.
- **AUD-95 — kandidat Auto Router tidak benar-benar di-probe ke provider live (P1).** Komentar `_probe_candidate()` menyebut API key valid/model live-verified, tetapi implementasi direct provider hanya memanggil `pc.is_configured()`. Fungsi tersebut memeriksa keberadaan key dan cached `verified_models`; tidak mengirim request uji ke endpoint model. Akibatnya provider/model yang sudah tidak tersedia, key revoked, atau account tidak punya akses dapat dianggap ready sampai request produksi gagal. Lokasi: `engine/llm_hub.py` sekitar baris 1280–1305 dan `engine/provider_config.py` sekitar baris 712–725. Belum dilakukan koneksi provider live.

Konsekuensi audit: status `connected/ready` perlu dibedakan menjadi key-present, catalog-cached, dan live-verified; hanya hasil live check yang segar boleh disebut terverifikasi. Retry/fallback tetap harus tunduk pada free eligibility, quota, capability, dan batas percobaan. Tidak ada source produksi diubah dan tidak ada test run.

## 47. Audit finalisasi layar Extensions dan kontrak error state — 2026-12-08

### 47.1 Pemetaan kontrol UI Extensions sampai transport

Baseline source: `main@a3c24864851aad70155d4c580ac560daf840bb52`.

| Kontrol/aksi | Handler UI | Runtime/Bridge | Hasil yang ditampilkan |
|---|---|---|---|
| Tab Skills/MCP/Media | `selectedTab = idx` | State lokal Compose | Mengganti panel; tidak ada mutasi backend |
| Refresh | `refreshData(); refreshMediaConfig()` | GET `/extensions/skills`, GET `/extensions/mcp`, GET `/media/config` | Memuat ulang daftar dan status konfigurasi |
| Buka layar | `LaunchedEffect(Unit)` | Jalur GET yang sama | Memuat data awal |
| Update yt-dlp | `LinuxRuntimeManager.updateYtdlp()` | POST `/media/update-ytdlp` | Pesan berhasil/gagal berdasarkan boolean HTTP 200 |
| Simpan Pexels/Pixabay key | `LinuxRuntimeManager.saveMediaConfig()` | POST `/media/config` | Pesan berhasil/gagal berdasarkan boolean HTTP 200; input dikosongkan dan status di-refresh hanya jika true |
| Skills/MCP cards | Hanya menampilkan item hasil GET | Tidak ditemukan aksi create/edit/delete/enable pada layar ini | Read-only inventory, bukan extension manager lengkap |

Sumber yang diperiksa:
- `ExtensionsScreen.kt` blob `99ef522c3d48e31cba0fb5fd76acad487c4c270e`, termasuk `refreshData()`, `refreshMediaConfig()`, refresh button, update yt-dlp, dan save media keys.
- `LinuxRuntimeManager.kt` pada baseline main, fungsi `listExtensionSkills()`, `listExtensionMcp()`, `getMediaConfig()`, `saveMediaConfig()`, dan `updateYtdlp()`.
- `AppShell.kt` blob `432aaa4db9c7d75fb3616c02d08b28b724126d98` untuk navigasi ke Extensions.

### 47.2 Temuan baru

**AUD-96 — P1: kegagalan Skills/MCP list disamarkan sebagai daftar kosong**

Bukti:
- `LinuxRuntimeManager.listExtensionSkills()` dan `listExtensionMcp()` menangkap seluruh exception dan mengembalikan `emptyList()`.
- `ExtensionsScreen.refreshData()` mengisi state dengan list tersebut tanpa menerima status error.
- Jika bridge mati, token gagal, timeout, HTTP error, atau JSON tidak sesuai, layar menampilkan “Tidak ada custom skills aktif” / “Tidak ada server MCP terkonfigurasi”, sama seperti respons sukses dengan array kosong.

Dampak:
- Pengguna tidak dapat membedakan kondisi benar-benar tidak ada extension dari backend yang gagal diakses. Refresh berulang juga tidak memberikan alasan kegagalan.

Kriteria penerimaan:
1. Ganti return type menjadi result terstruktur yang memisahkan success-empty dari failure.
2. UI tampilkan error dan tombol retry; jangan tampilkan empty state pada kegagalan.
3. Tambahkan test untuk array kosong sukses, data sukses, HTTP 401/500, timeout, malformed JSON, dan bridge unavailable.

**AUD-97 — P2: kegagalan refresh Media Config mempertahankan status lama tanpa indikator error**

Bukti:
- `LinuxRuntimeManager.getMediaConfig()` mengembalikan `null` pada HTTP non-200 dan exception.
- `ExtensionsScreen.refreshMediaConfig()` hanya memperbarui state ketika hasil tidak null; pada null, nilai `ytdlpReady`, `pexelsConfigured`, dan `pixabayConfigured` sebelumnya tetap dipakai dan tidak ada error state.

Dampak:
- Status konfigurasi media yang sudah kedaluwarsa dapat tetap ditampilkan seolah-olah status terkini setelah refresh gagal.

Kriteria penerimaan:
1. Pisahkan loading/success/error pada model media config.
2. Tandai status tidak diketahui ketika refresh gagal; jangan mempertahankan nilai lama sebagai status terkini tanpa penanda.
3. Uji HTTP error, timeout, JSON invalid, dan pemulihan refresh sukses.

### 47.3 Penyelesaian pemetaan layar Extensions

Semua kontrol yang ditemukan pada layar Extensions telah dipetakan ke state lokal atau fungsi runtime/endpoint di atas. Skills dan MCP hanya menampilkan daftar read-only pada implementasi yang diperiksa; tidak ditemukan alur pengelolaan extension dari layar ini. Media tab hanya menyediakan update yt-dlp dan simpan API key Pexels/Pixabay. Ini menutup sisa pemetaan aksi layar Extensions pada tingkat source, tetapi tidak menyatakan fitur tersebut lolos runtime.

Kredit pemetaan UI bertambah dari **11/12 menjadi 12/12**. Total progres deliverable Fase 0 menjadi **retired numeric progress tracking (retired audit scorecard)**. Tidak ada kredit tambahan untuk keamanan, provider live, endpoint/engine, media E2E, atau pengujian runtime.

### 47.4 Batas verifikasi

- Pemeriksaan source-level pada baseline main; tidak ada request Bridge, emulator, atau perangkat yang dijalankan.
- AUD-96 dan AUD-97 belum diuji melalui fault injection.
- Tidak ada source produksi yang diubah dan tidak ada test suite yang dijalankan.
- Fase 1–7 tetap NOT STARTED; temuan ini menjadi backlog untuk remediasi setelah Fase 0 selesai dan disetujui.


## 48. Pemetaan inventaris endpoint Bridge dan client Android — 2026-12-08

### 48.1 Batas dan metode

Baseline yang ditelusuri: `main@a3c24864851aad70155d4c580ac560daf840bb52`.
File yang dibandingkan:
- `android/app/src/main/assets/studio-bridge.js` — router HTTP, autentikasi, handler dan fungsi persistence.
- `android/app/src/main/java/com/contentstudio/app/runtime/LinuxRuntimeManager.kt` — HTTP client Android, SSE/chat, upload, gallery, runtime, media, provider, dan memory.
- `engine/studio_cli.py` — subcommand CLI dan pemanggilan Bridge.
- `engine/provider_config.py` — konfigurasi/provider settings yang dipanggil Bridge melalui Python.

### 48.2 Peta kelompok route

| Kelompok | Endpoint yang ditemukan | Client / handler | Status pemetaan source |
|---|---|---|---|
| Health/auth | `GET /health` | `refreshHealth()`; middleware token global | Terpetakan |
| Channel & DNA | `GET/POST /channels`, `PUT/DELETE /channels/:id`, `POST /channels/:id/extract-dna` | LinuxRuntimeManager + fungsi channel/DNA bridge | Terpetakan |
| Workspace/project | `GET/POST /workspaces`, `GET/PUT /workspaces/:id/project`, `GET /workspaces/:id/files`, `DELETE /workspaces/:id` | Workspace UI → LinuxRuntimeManager → Bridge | Terpetakan |
| Render | `POST /workspaces/:id/render`, `GET /workspaces/:id/render/status` | Workspace render actions → bridge render queue/pipeline | Terpetakan; belum E2E |
| Pattern/DNA/VO | `GET/POST /patterns`, `DELETE /patterns/:id`, workspace save/apply pattern, promote DNA, sync VO duration, publish kit | Workspace/board actions → runtime manager → Bridge | Terpetakan |
| Library | `GET /library`, `DELETE /library/:category/:name`, `POST /library/copy-to-workspace` | Library calls → Bridge filesystem handlers | Terpetakan |
| Session/chat | `GET/POST /sessions`, `GET/DELETE /sessions/:id`, `PATCH /sessions/:id`, `POST /chat`, `POST /chat/stop` | ChatController/LinuxRuntimeManager → SSE/Hub process | Terpetakan; belum E2E provider |
| Provider/model | `GET /api/models`, provider test/status/login/login-status/login-code, refresh models, get/save settings | AI settings/chat → LinuxRuntimeManager → Python provider_config | Terpetakan; live provider belum diverifikasi |
| Attachment | `POST /api/upload-attachment` | Android attachment upload → Bridge file write | Terpetakan; validasi konten file belum diverifikasi |
| Media config/stock | `GET/POST /media/config`, search/download/update yt-dlp | Extensions/media UI → LinuxRuntimeManager → media_fetcher/yt-dlp | Terpetakan; provider live dan download E2E belum diuji |
| Memory | `GET/POST/DELETE /memory` | Memory UI/runtime → JSON persistence | Terpetakan; temuan AUD-98 |
| Extensions | `GET /extensions/skills`, `GET /extensions/mcp` | ExtensionsScreen → LinuxRuntimeManager → filesystem/config scan | Terpetakan; temuan AUD-96 |
| Gallery/media | `GET /api/gallery/tree`, `GET /api/media[/index]`, stream/thumb, delete | GalleryScreen → LinuxRuntimeManager → scanner/stream/thumb/delete handlers | Terpetakan; belum device/E2E |
| TTS/audio | `POST /tts`, `POST /audio/master` | VoiceoverScreen → LinuxRuntimeManager → Edge TTS/FFmpeg | Terpetakan; belum audio QA E2E |
| Project alias | `GET /api/projects`, `DELETE /api/projects/:id` | Alias API → list/delete workspace | Terpetakan |

Semua route yang ditemukan pada router telah dicocokkan ke handler Bridge; jalur client Android telah dicocokkan untuk fungsi-fungsi yang memiliki pemanggil langsung di `LinuxRuntimeManager.kt`. CLI merupakan jalur tambahan dan tidak boleh dianggap sebagai jalur yang pasti dipakai UI Android. Inventaris ini belum membuktikan seluruh tombol layar mengaktifkan setiap route saat runtime.

### 48.3 Temuan baru

**AUD-98 — P1: endpoint memory mengirim status sukses walaupun persistence gagal**

Bukti:
- `writeMemory(project, list)` pada `studio-bridge.js` menangkap semua exception filesystem dan tidak mengembalikan status keberhasilan/kegagalan.
- `POST /memory` memanggil `writeMemory()` lalu selalu mengirim HTTP 200 `{status: 'ok'}`.
- `DELETE /memory` juga memanggil `writeMemory()` lalu selalu mengirim HTTP 200 `{status: 'ok'}` dan `removed_id`, walaupun penulisan file gagal.
- File ditulis melalui temporary file dan rename, tetapi error mkdir/write/rename ditelan.

Dampak:
- UI dapat menyatakan memori tersimpan atau terhapus padahal file lama tetap ada. Setelah restart, catatan yang dianggap tersimpan dapat hilang atau catatan yang dianggap terhapus dapat muncul kembali.

Kriteria penerimaan:
1. `writeMemory()` mengembalikan hasil eksplisit atau melempar error yang diteruskan ke router.
2. POST/DELETE hanya mengirim status sukses setelah rename berhasil; selain itu balas error yang konsisten.
3. Tambahkan fault-injection untuk mkdir, writeFile, dan rename; pastikan UI menerima kegagalan dan data sebelumnya tidak rusak.
4. Uji POST → GET → restart simulation → GET, serta DELETE → GET.

### 48.4 Kontrak transport dan keamanan yang terkonfirmasi dari source

- Bridge menolak request yang tidak lolos `isBridgeRequestAuthorized()`; token privat diwajibkan pada semua route. Token query dibatasi untuk GET stream/thumbnail.
- Android `openBridgeConnection()` membatasi URL ke HTTP loopback `127.0.0.1` dan port Bridge, menonaktifkan redirect, dan memasang Bearer token.
- Attachment dibatasi maksimum 25 MiB dan ekstensi allowlist; source belum menunjukkan pemeriksaan signature/magic bytes atau decoding konten sebelum menyimpan.
- Kegagalan transport pada `httpRequest()` hanya mencoba revive untuk ConnectException/EOFException; error HTTP non-2xx dikembalikan sebagai JSONObject dari errorStream, sehingga caller harus memeriksa status response sendiri.
- `studio_cli.call_bridge()` tetap memiliki semantik berbeda: exception dikonversi menjadi `None`. Jangan menyamakan kontrak CLI dengan kontrak Android client.

### 48.5 Status progres

Pemetaan inventaris route dan hubungan source Bridge/client kini terdokumentasi sebagai deliverable audit. Ini tidak menaikkan persentase Fase 0 karena deliverable berbobot endpoint/engine belum dinyatakan selesai: penelusuran seluruh alur dari aksi UI hingga hasil/persistensi masih perlu direkonsiliasi per fitur dan dibuktikan dengan test integrasi. Tidak ada perubahan source produksi dan tidak ada klaim runtime/E2E.


## 49. Audit ketepatan capability dan fail-open quota pada Auto Router — 2026-12-08

Baseline: `main@a3c24864851aad70155d4c580ac560daf840bb52`.
File: `engine/provider_config.py`, `engine/task_router.py`, `engine/usage_tracker.py`, dan pemanggil route pada `engine/llm_hub.py`.

### AUD-99 — P1: Auto Router mengizinkan provider ketika status quota tidak tersedia / pemeriksaan gagal

Bukti pada `engine/task_router.py` fungsi `_quota_ok()`:
- Jika `usage_tracker is None`, hasil langsung `True`.
- Jika dictionary tidak memiliki row provider atau row bukan dictionary, fungsi berakhir dengan `True`.
- Exception apa pun ketika membaca quota juga menghasilkan `True`.
- Status row selain string `exhausted` dianggap tersedia; status kosong/default juga lolos.

Dampak:
- Ketika ledger rusak, status provider tidak ditemukan, atau pemeriksaan quota gagal, router tetap dapat memilih provider. Ini bertentangan dengan klaim fail-closed untuk kuota dan membuat UI tidak dapat membedakan quota sehat dari quota yang tidak diketahui.
- Model yang masuk Auto memang difilter `free is True`, sehingga temuan ini bukan bukti langsung penggunaan model berbayar. Dampak yang dibuktikan adalah pembatasan free-tier dapat terlewati dan request berulang tetap diarahkan ke provider yang status kuotanya tidak diketahui.

Kriteria penerimaan:
1. Status quota yang tidak diketahui harus diperlakukan sebagai unavailable pada Auto, bukan `True`.
2. Bedakan status `ok`, `warning`, `exhausted`, dan `unknown/error`; jangan menganggap string kosong sebagai ok.
3. Tambahkan test untuk tracker None, dictionary tanpa row, row None, status unknown/empty, exception, dan status valid.
4. Pastikan fallback hanya memilih kandidat lain yang status quota-nya diketahui layak.

### AUD-100 — P1: metadata capability model Gemini/OpenRouter Free Router dinyatakan tanpa verifikasi per-model

Bukti:
- `engine/provider_config.py` pada `verify_and_fetch_models()` hanya memeriksa `supportedGenerationMethods` berisi `generateContent` untuk Gemini dan model ID termasuk allowlist. Setelah itu setiap model diberi `multimodal=True` dan `tools=True` tanpa membaca metadata input modality atau dukungan function/tool calling model tersebut.
- `provider_models('openrouter')` menambahkan model sintetis `openrouter/free` dengan `multimodal=True`, `tools=True`, dan `reasoning=True` ketika katalog verified tidak memuat model router tersebut.
- Jalur verifikasi OpenRouter juga menambahkan model sintetis dengan ketiga capability tersebut tanpa memeriksa kemampuan model yang benar-benar dipilih oleh router.

Dampak:
- `task_router._model_matches()` memakai flag multimodal untuk mengunci rute visual; `_route_for()` memakai flag tools untuk mengunci tugas pipeline. Metadata yang terlalu optimistis dapat membuat Auto Router memilih model yang ternyata tidak menerima gambar atau tidak mendukung tools. Request kemudian gagal di provider atau berperilaku berbeda dari kontrak UI.
- Klaim reasoning pada router juga tidak didukung bukti capability per model.

Kriteria penerimaan:
1. Capability berasal dari metadata resmi per model yang relevan atau hasil probe kemampuan yang eksplisit; bila tidak diketahui, set false/unknown.
2. Router OpenRouter harus diperlakukan sebagai router dinamis dengan capability tidak diketahui kecuali dokumentasi/API menyediakan kontrak yang dapat diverifikasi.
3. Jangan menampilkan multimodal/tools/reasoning sebagai tersedia jika model tujuan aktual belum dipastikan.
4. Tambahkan test agar model dengan capability unknown/false tidak lolos hard-lock visual/tools.

### 49.1 Pemisahan free-tier dan batas bukti

- `provider_models()` mengizinkan Gemini hanya untuk model ID dalam `GEMINI_FREE_CHAT_MODELS`; OpenRouter hanya model dengan suffix `:free` ditambah router sintetis. Groq/Cerebras/custom ditandai non-free pada katalog ini.
- Auto Router kemudian memfilter non-CLI ke `free is True`; ini merupakan guardrail biaya yang baik pada tingkat source.
- Katalog model dinamis dan kuota tidak membuktikan bahwa akun pengguna masih memiliki free-tier, kuota belum habis, atau endpoint provider sedang tersedia.
- Belum dilakukan verifikasi live API terhadap key pengguna (tidak ada key yang digunakan), dan tidak ada klaim provider live siap digunakan.

### 49.2 Status audit

Dua temuan ditambahkan: AUD-99 dan AUD-100. Tidak ada source produksi yang diubah dan tidak ada test suite yang dijalankan. Temuan memerlukan regression tests dan fault-injection terkontrol sebelum implementasi perbaikan. Persentase Fase 0 tidak berubah karena audit free-provider/quota belum lengkap secara live dan end-to-end.


## 50. Rekonsiliasi temuan Auto Router dengan regression tests — 2026-12-08

File test baseline yang diperiksa:
- `tests/test_provider_free_policy.py` (195 baris)
- `tests/test_llm_hub_routing.py` (70 baris)
- `tests/test_usage_tracker_retry_after.py` (56 baris)
- `tests/test_provider_model_selection.py` (32 baris)

### Cakupan yang memang sudah ada

- Free policy tests memastikan Gemini hanya menerima allowlist, OpenRouter hanya model `:free` plus free router, Groq/Cerebras/custom tidak diklaim gratis, dan Auto tidak memilih provider yang hanya memiliki model non-free.
- Gemini discovery test memverifikasi header API key tidak diletakkan di URL.
- Explicit model selection test memastikan model ID yang sudah hilang tidak diam-diam diganti.
- Retry-After tests mencakup HTTP-date, tanggal lampau, durasi numerik, dan pembersihan lock ketika remaining quota positif.
- Hub routing tests mencakup explicit provider yang tidak dikonfigurasi, model explicit yang hilang, fallback free saat diaktifkan, serta blokir Antigravity CLI.

### Gap regresi yang terkonfirmasi

1. Tidak ada test untuk `task_router._quota_ok()` saat tracker `None`, row provider hilang/None, status unknown/empty, atau exception. Ini meninggalkan AUD-99 tanpa regression protection.
2. Tidak ada test yang memeriksa capability flags Gemini terhadap metadata modality/function-calling. Fixture Gemini hanya menyuplai `supportedGenerationMethods`; test menerima model lalu tidak memeriksa capability.
3. Test OpenRouter secara eksplisit mengharapkan `openrouter/free` muncul, tetapi tidak memeriksa bahwa capability multimodal/tools/reasoning router sintetis adalah unknown atau dibatasi. Ini belum melindungi AUD-100.
4. Retry-After tests tidak menguji kondisi ledger hilang/rusak ketika router memilih provider; unit quota tracker tidak menutup kontrak fail-closed pada task router.

### Kesimpulan

Temuan AUD-99/AUD-100 bukan sekadar dugaan karena test suite yang tersedia belum memiliki kasus untuk kontrak yang dilanggar. Namun ini adalah audit coverage, bukan bukti bahwa seluruh routing provider gagal pada setiap kondisi. Tidak ada test baru yang ditambahkan dan tidak ada suite dijalankan dalam langkah audit ini; source produksi tetap tidak diubah. Kriteria regresi untuk penutupan kedua temuan telah dicatat pada Section 49.


## 51. Audit download media dan update yt-dlp — 2026-12-08

Baseline source: `main@a3c24864851aad70155d4c580ac560daf840bb52`.
File: `studio-bridge.js`, `engine/media_fetcher.py`, dan `LinuxRuntimeManager.kt`.

### AUD-101 — P1: update yt-dlp tidak atomik dan menghapus binary lama sebelum unduhan baru tervalidasi

Bukti pada `engine/media_fetcher.py:update_ytdlp()`:
1. Jika file lama ada, file tersebut dihapus lebih dahulu.
2. Unduhan dilakukan langsung ke path final `~/.cache/bin/yt-dlp`.
3. Tidak ada file staging, pemeriksaan ukuran minimum, checksum/signature, atau uji `--version` sebelum binary dianggap terpasang.
4. Jika download terputus atau file rusak, binary lama sudah hilang dan path final dapat berisi file parsial.

Dampak:
- Gangguan jaringan atau kegagalan download dapat merusak fitur search/download yang bergantung pada yt-dlp. Pengguna kehilangan versi terakhir yang masih dapat dipakai.

Kriteria penerimaan:
- Download ke file sementara; verifikasi HTTPS, ukuran minimum, checksum resmi yang diverifikasi, dan eksekusi `--version`; atomically replace hanya setelah valid.
- Kegagalan harus mempertahankan binary lama dan membersihkan file sementara.
- Tambahkan test untuk download timeout, file kosong/truncated, checksum mismatch, chmod/rename failure, dan binary lama tetap dapat dipakai.

### AUD-102 — P1: nama output download diteruskan sebagai output template tanpa containment

Bukti:
- Android `LinuxRuntimeManager.downloadMedia()` menerima parameter `filename` dan meneruskannya di JSON request.
- Bridge `downloadMedia()` memasukkan nilai tersebut langsung ke argumen `--filename` untuk `media_fetcher.py`.
- Python membentuk `out_template = opts.filename` lalu menggabungkannya ke `library/media / out_template` sebagai output template yt-dlp. Tidak ada penolakan separator/path traversal atau containment hasil akhir di dalam `library/media`.

Dampak:
- Jika nama file yang dikendalikan pemanggil mengandung path separator atau segmen traversal, output template berpotensi diarahkan ke lokasi di luar folder media. Efektivitas eksploitasi bergantung pada perilaku sanitasi template yt-dlp; belum dilakukan PoC runtime sehingga temuan ini diperlakukan sebagai risiko HIGH yang harus ditutup dengan allowlist basename.

Kriteria penerimaan:
- Terima basename saja; tolak separator POSIX/Windows, segmen `.`, path absolut, control chars, dan placeholder template yang tidak diperlukan.
- Resolve hasil akhir dan pastikan tetap berada di bawah `library/media`.
- Tambahkan test traversal POSIX, Windows, absolute path, dot segments, Unicode, dan nama normal; pastikan tidak ada file di luar root.

### Catatan tambahan

- Argumen section download dibentuk sebagai `--download-sections="*start-end"` dalam list argumen subprocess. Karena tidak memakai shell, karakter quote merupakan bagian literal argumen. Perlu test terhadap versi yt-dlp aktual untuk memastikan parser section menerima atau menolak bentuk ini; belum diklasifikasikan sebagai defect terkonfirmasi.
- `downloadMedia()` mengembalikan raw stdout sebagai `status: ok` jika output bukan JSON valid. Ini dapat menyamarkan format output tak terduga; keberhasilan tetap perlu dibuktikan dengan file hasil yang terdeteksi, tervalidasi, dan dikembalikan.
- Search media menangkap error tiap sumber lalu mengembalikan array hasil yang mungkin kosong; UI perlu membedakan hasil kosong dari semua provider gagal. Belum dipastikan apakah UI memiliki error detail terpisah.
- Tidak ada network download atau PoC dijalankan. Source audit saja; tidak ada production code berubah.


## 52. Audit kontrak hasil download dan media QA — 2026-12-08

Baseline source: `main@a3c24864851aad70155d4c580ac560daf840bb52` (HEAD `main` saat audit ini dijalankan).
File: `engine/media_fetcher.py` dan `android/app/src/main/assets/studio-bridge.js`.

### AUD-103 — P1: Media QA dapat meloloskan file ketika probe stream gagal sebagian

Bukti pada `run_qa()`:
- Probe video, format, dan audio dijalankan dalam blok try terpisah; kegagalan proses/non-zero return code tidak selalu menambah issue.
- Kriteria “file rusak atau tidak dapat dibaca” hanya ditambahkan jika width dan height sama-sama 0 **dan** duration <= 0.
- Jika probe video gagal/tidak menghasilkan stream tetapi probe format masih mengembalikan duration positif, width/height tetap 0 dan tidak ada issue otomatis. Hasil dapat berakhir `ok: true, passed: true`.
- Demikian pula, kegagalan probe audio tidak selalu dibedakan dari file valid tanpa audio.

Dampak:
- QA dapat memberi status lolos tanpa bukti stream yang diwajibkan. Ini melemahkan quality gate dan berpotensi meneruskan aset yang tidak dapat dipakai oleh pipeline berikutnya.
- Belum ada fixture file korup atau mock ffprobe yang membuktikan kombinasi hasil ini pada runtime; temuan ini adalah cacat logika source yang perlu tes deterministik.

Kriteria penerimaan:
1. Simpan status dan stderr/return code masing-masing probe; bedakan “stream tidak ada” dari “probe gagal”.
2. Tentukan kontrak per jenis media: video wajib memiliki video stream valid dan dimensi/durasi valid; audio wajib memiliki audio stream dan durasi valid; image wajib dapat didecode.
3. Jika probe yang wajib gagal atau statusnya tidak diketahui, hasil QA harus fail/unknown, bukan pass.
4. Tambahkan test untuk ffprobe non-zero, JSON kosong, format duration saja tanpa video stream, audio-only valid, video valid tanpa audio, dan file korup.

### AUD-104 — P1: hasil download dapat salah diidentifikasi pada unduhan paralel atau ketika yt-dlp tidak menghasilkan file baru

Bukti pada `download()`:
- Fungsi mengambil snapshot `before_files`, menjalankan yt-dlp langsung di direktori bersama `library/media`, lalu memilih `after_files - before_files`.
- Bila beberapa download berjalan bersamaan, setiap proses dapat melihat file baru milik proses lain dan memilih file yang salah untuk QA/copy ke workspace.
- Jika tidak ada file baru, fungsi fallback memilih file dengan mtime terbaru dari seluruh direktori, termasuk file lama yang tidak terkait dengan request saat ini.
- Jika tetap tidak ada file, fungsi masih mencetak JSON dengan `status: "ok"` dan `file: null`.
- Bridge `downloadMedia()` juga mengubah stdout non-JSON menjadi `{status: "ok", raw: ..}`, sehingga output CLI yang tidak sesuai kontrak tetap dapat dilaporkan sukses.

Dampak:
- Unduhan bersamaan berpotensi mengembalikan/meng-copy aset yang salah. Kegagalan yt-dlp atau tidak adanya artefak dapat tampak sebagai sukses.
- Tidak ada concurrent runtime PoC yang dijalankan; race dinilai dari penggunaan direktori bersama dan mekanisme pemilihan file source.

Kriteria penerimaan:
1. Setiap job menggunakan direktori staging unik atau output path eksplisit yang unik; jangan mencari artefak melalui snapshot folder bersama.
2. Pastikan file output benar-benar dibuat oleh job tersebut, regular file, ukuran minimum masuk akal, dan lolos QA sesuai jenis media.
3. Jika artefak tidak ditemukan/validasi gagal, keluar non-zero dan kirim status error terstruktur.
4. Bridge tidak boleh mengubah stdout non-JSON menjadi status sukses.
5. Tambahkan tes dua download paralel, yt-dlp exit sukses tanpa file, file lama saja, output kosong, dan QA gagal.

### Batas audit

Audit ini berdasarkan source pada HEAD `main`; tidak ada unduhan jaringan, PoC paralel, atau fault injection. Tidak ada source produksi yang diubah. Persentase Fase 0 tetap IN PROGRESS / NOT ACCEPTED karena temuan dicatat tetapi belum ada regression evidence, integrasi E2E, atau penutupan backlog. Fase 1 tetap NOT STARTED.


## 53. Audit lanjutan workspace, upload, audio mastering, dan bootstrap — 2026-12-08

Baseline source: `main` saat inspeksi; file `android/app/src/main/assets/studio-bridge.js` dan `android/app/src/main/java/com/contentstudio/app/runtime/BootstrapInstaller.kt`.

### AUD-105 — P1: target directory copy-to-workspace tidak dibatasi ke workspace

Bukti:
- `copyLibraryAssetToWorkspace()` mengamankan kategori, nama file, dan nama workspace dengan `path.basename()`.
- Namun `targetDir` dari request dipakai langsung sebagai segmen `path.join(wsPath, sub)`, kemudian dibuat dengan `mkdirSync(.., {recursive:true})`.
- Tidak ada validasi bahwa `path.resolve(destDir)` tetap berada di bawah root workspace.
- Endpoint POST `/library/copy-to-workspace` meneruskan `body.target_dir` ke fungsi tersebut.

Dampak:
- Nilai target directory dengan separator/segmen traversal berpotensi menulis salinan aset ke luar workspace. Belum dilakukan PoC runtime; temuan dibuktikan pada aliran data dan operasi filesystem source.

Kriteria penerimaan:
1. Terima daftar subfolder relatif yang diizinkan atau normalisasi dan tolak path absolut, separator traversal, dot segments, dan symlink escape.
2. Periksa containment menggunakan path real/canonical setelah direktori dibuat.
3. Test POSIX/Windows traversal, absolute path, nested valid folder, dan symlink yang mengarah keluar.

### AUD-106 — P1: audio mastering menerima file di luar workspace

Bukti:
- `handleAudioMaster()` membentuk `inputPath = path.resolve(wsPath, relOrFileName)`.
- Bila file tidak ditemukan, fallback memakai `path.resolve(wsPath, 'audio', path.basename(relOrFileName))`.
- Validasi setelah resolve hanya memeriksa keberadaan dan `isFile()`; tidak ada pemeriksaan containment terhadap `wsPath`.
- FFmpeg lalu membaca input tersebut dan menulis output di direktori input yang sama.

Dampak:
- Jika pemanggil dapat mengirim path relatif traversal atau path absolut yang valid, endpoint dapat membaca file di luar workspace dan membuat output mastering di lokasi file tersebut. Belum ada PoC runtime. Temuan beririsan dengan P0-064 pada review PR terdahulu dan harus dianggap blocker sampai satu kontrol containment diuji.

Kriteria penerimaan:
1. Hanya izinkan file regular di dalam workspace dan subfolder audio yang diizinkan.
2. Gunakan `realpath` untuk root dan target; tolak symlink/path yang keluar dari root.
3. Simpan output hanya di direktori workspace yang telah diverifikasi.
4. Test traversal, absolute path, symlink escape, file normal, dan input/output collision.

### AUD-107 — P1: ekstraksi bootstrap tidak membatasi ZIP entry path dan ukuran ekstraksi

Bukti:
- `BootstrapInstaller.install()` membuat `targetFile = File(stagingPath, entry.name)`, lalu menulis entry tanpa validasi canonical containment terhadap staging root.
- Tidak ada batas jumlah entry, ukuran satu entry, atau total byte hasil ekstraksi.
- Jalur symlink `linkPath` juga dibentuk dari string entry `parts[1]` tanpa validasi containment yang terlihat.

Dampak:
- Arsip bootstrap dengan nama entry traversal berpotensi menulis di luar staging directory; arsip dengan ukuran ekspansi ekstrem berpotensi menghabiskan storage. Tidak ada PoC ZIP berbahaya dijalankan dan asset bootstrap merupakan asset aplikasi, sehingga exploitability terhadap distribusi aktual belum dibuktikan.

Kriteria penerimaan:
1. Normalisasi setiap entry dan validasi canonical destination tetap berada di staging root.
2. Terapkan batas entry count, per-entry uncompressed bytes, total uncompressed bytes, dan rasio kompresi.
3. Terapkan containment pada lokasi symlink dan validasi target sesuai kebijakan bootstrap.
4. Test ZIP traversal, absolute path, nested path valid, entry duplikat, symlink traversal, dan ZIP bomb sintetis.

### AUD-108 — P1: kegagalan pembuatan symlink bootstrap hanya dicatat sebagai warning

Bukti:
- Loop pembuatan symlink menangkap setiap exception dan hanya memanggil `Log.w`.
- Instalasi tetap melanjutkan penghapusan prefix lama, rename staging ke prefix, menjalankan konfigurasi, dan akhirnya mencatat bootstrap berhasil.
- Tidak ada verifikasi pasca-instalasi bahwa seluruh symlink wajib berhasil dibuat.

Dampak:
- Bootstrap dapat ditandai berhasil meskipun symlink penting hilang; runtime bisa gagal pada command atau library tertentu dan error baru muncul jauh setelah proses instalasi.
- Belum ada uji perangkat yang memaksa kegagalan symlink.

Kriteria penerimaan:
1. Klasifikasikan symlink wajib dan opsional secara eksplisit.
2. Kegagalan symlink wajib harus menggagalkan instalasi sebelum prefix lama diganti.
3. Verifikasi seluruh link wajib setelah pembuatan dan sebelum commit staging.
4. Tambahkan fault-injection test untuk permission/target/path failure dan pemulihan instalasi.

### AUD-109 — P2: upload lampiran hanya memvalidasi ekstensi, bukan signature konten

Bukti:
- Endpoint `POST /api/upload-attachment` memeriksa ekstensi dari header `x-file-name`/query terhadap allowlist.
- Body dibatasi 25 MiB dan file kosong ditolak, tetapi byte signature/MIME konten tidak diperiksa sebelum disimpan.
- Respons menentukan `kind` image/video berdasarkan ekstensi, bukan hasil identifikasi konten.

Dampak:
- Konten arbitrer dapat disimpan dengan ekstensi media yang diizinkan dan dilabeli sebagai image/video. Ini dapat memicu kegagalan parser atau perilaku downstream yang tidak konsisten saat lampiran diproses agent.
- Belum ada pengujian parser downstream dengan file signature palsu.

Kriteria penerimaan:
1. Deteksi format berdasarkan signature/decoder, bukan nama file atau Content-Type dari klien.
2. Tolak ketidaksesuaian ekstensi dan signature, format yang tidak didukung, serta file rusak.
3. Pertahankan batas ukuran dan tambahkan batas dimensi/durasi/decode bila relevan.
4. Test signature palsu, file terpotong, MIME spoofing, dan format valid.

### Batas audit

Semua temuan pada section ini adalah source-level. Tidak ada payload traversal, ZIP bomb, file spoof, atau fault injection dijalankan. AUD-106 beririsan dengan P0-064 yang telah dicatat pada review PR sebelumnya; AUD-105 juga memperkuat temuan path traversal P0-059 pada jalur lain. Tidak ada source produksi diubah. Progres Fase 0 tetap IN PROGRESS / NOT ACCEPTED; Fase 1 tetap NOT STARTED.


## 54. Audit alur lampiran Chat → Agent Hub — 2026-12-08

Baseline source: `main` HEAD `281298d7b2541ff87f80e385a45c1653b3b37534`.

### AUD-110 — P1: kegagalan upload dan cache lampiran dapat berubah menjadi lampiran nama-palsu tanpa error

Bukti alur:
- `ChatScreen.kt` pada blok pemilihan lampiran (sekitar baris 245–257) mencoba `LinuxRuntimeManager.uploadHubAttachment(context, uri)`.
- Jika upload mengembalikan `null`, UI mencoba `copyUriToAttachmentCache(context, uri)`.
- Jika kedua operasi gagal, UI tetap memanggil `ChatController.addAttachment(label)`, dengan `label` berasal dari `uri.lastPathSegment` atau string URI. Chip lampiran tetap ditampilkan seolah file siap dikirim.
- `ChatController.sendMessage()` meneruskan daftar pending attachment ke `LinuxRuntimeManager.sendChatStream()` tanpa memeriksa bahwa setiap path benar-benar file yang dapat dibaca.
- `engine/llm_hub.py::encode_attachment()` mengembalikan `None` jika path tidak ada (baris 165–200); `prepare_attachments()` mengabaikan item `None` (203–209). `build_vision_content()` hanya menambahkan gambar yang berhasil di-encode (212–224).
- Pada `direct_chat()`, ketika tidak ada gambar hasil encode, payload OpenAI-compatible hanya berisi teks prompt; Gemini juga hanya menerima teks. Tidak ada error yang menginformasikan bahwa lampiran yang dipilih tidak ikut terkirim.

Dampak:
- Pada kondisi upload dan cache lokal gagal (misalnya izin URI hilang, penyimpanan penuh, atau file tidak dapat disalin), UI dapat menampilkan chip lampiran padahal AI menerima prompt tanpa file. Pengguna berisiko menerima jawaban seolah model sudah memeriksa file, padahal tidak.
- Ini adalah kegagalan integritas alur input, bukan bukti bahwa seluruh upload selalu gagal. Belum dilakukan fault injection pada perangkat.

Kriteria penerimaan:
1. Jangan menambahkan label/URI sebagai attachment path jika upload dan cache copy gagal; tampilkan error yang jelas dan pertahankan pilihan ulang.
2. Sebelum mengirim chat, validasi setiap attachment sebagai file regular yang dapat dibaca, ukuran/format didukung, dan path berada pada lokasi cache/attachment yang diizinkan.
3. Jika ada attachment yang gagal diproses, gagalkan pengiriman atau minta konfirmasi eksplisit; jangan diam-diam mengirim prompt tanpa lampiran.
4. Kembalikan status kegagalan per file dari upload API dan tampilkan status upload pada UI.
5. Tambahkan tes untuk upload gagal + cache gagal, path hilang, file tidak terbaca, file valid, dan beberapa lampiran dengan hasil campuran.

### Batas audit

Temuan ini diturunkan dari penelusuran source UI → upload/cache → daftar lampiran → Bridge → Agent Hub → encoder multimodal. Tidak ada fault injection atau uji perangkat. Tidak ada kode produksi diubah. Temuan AUD-109 tetap terpisah: AUD-109 membahas validasi signature konten di endpoint upload, sedangkan AUD-110 membahas false-positive attachment pada alur UI ketika penyimpanan lokal gagal. Progres Fase 0 tetap IN PROGRESS / NOT ACCEPTED; Fase 1 tetap NOT STARTED.


### AUD-111 — P2: kegagalan persistensi working memory percakapan tidak diteruskan ke hasil Agent Hub

Bukti:
- `engine/context_manager.py::save_state()` mengembalikan `False` ketika pembuatan direktori, penulisan file sementara, atau `os.replace()` gagal (baris 156–176).
- `record_turn()` memperbarui `recent_turns`, `visual_memory`, dan `working_memory`, memanggil `save_state()`, tetapi mengabaikan nilai boolean hasilnya dan tetap mengembalikan state seolah pencatatan selesai (baris 323–384).
- `refresh_working_memory()` juga mengabaikan hasil `save_state()` dan tetap mengembalikan objek working memory (baris 195–214).
- `engine/llm_hub.py::run_agent_turn()` memanggil `cm.record_turn()` untuk pesan user dan assistant serta `cm.add_completed_step()`, tetapi tidak memeriksa status persistensi sebelum mengembalikan `status: ok` (baris 1500–1506 dan 1525–1533).

Dampak:
- Jika penyimpanan penuh, izin file berubah, atau atomic replace gagal, jawaban AI masih dapat dikirim sebagai sukses sementara working memory/riwayat konteks lintas giliran tidak tersimpan. Pada giliran atau sesi berikutnya, agent dapat kehilangan keputusan dan konteks yang sebelumnya dianggap sudah direkam.
- Ini tidak berarti jawaban AI gagal dibuat; kegagalannya adalah persistensi konteks. Belum ada fault injection storage pada perangkat/runtime.

Kriteria penerimaan:
1. Jadikan hasil persistensi eksplisit pada kontrak `record_turn` dan `refresh_working_memory`; jangan mengabaikan `False`.
2. Tentukan kebijakan yang jelas: gagalkan turn sebelum menyatakan tersimpan, atau beri status sukses jawaban dengan peringatan persistensi yang terlihat dan status konteks volatile.
3. Tambahkan tes permission denied, disk full/simulated write failure, atomic replace failure, dan pemulihan pada restart.
4. Verifikasi bahwa pesan, keputusan, working memory, dan visual memory benar-benar dapat dibaca kembali setelah proses dimulai ulang.



### AUD-112 — P1: asset router dapat melaporkan sukses walau write-back visual ke project.json gagal

Bukti:
- `engine/assets/router.py::resolve_assets()` menjalankan `_write_back_visuals()` ketika sumber scene adalah `project.json` dan `write_back=True` (baris 413–415).
- Fungsi `_write_back_visuals()` mengembalikan `None` dan diam-diam berhenti jika `project.json` tidak dapat dibaca/di-parse atau field `scenes` bukan list (baris 436–446).
- Jika penulisan kembali gagal, exception ditangkap dan diabaikan (baris 459–464); pemanggil tidak menerima indikator kegagalan.
- Setelah itu `resolve_assets()` tetap membuat report dan menentukan status hanya dari jumlah hasil berstatus `failed` (baris 416–433). Jika worker berhasil menghasilkan file tetapi write-back gagal, respons tetap dapat berstatus `ok`.
- Dokumentasi fungsi menyatakan write-back diperlukan agar render langsung memakai aset hasil router; aset yang dihasilkan tetap berada di folder assets tetapi referensi `scene.visual` di project tidak berubah.

Dampak:
- UI/CLI dapat menampilkan resolusi aset berhasil sementara proyek tidak mereferensikan aset hasilnya. Tahap render berikutnya dapat memakai visual lama/kosong dan pengguna harus mengulang atau memperbaiki alokasi secara manual.
- Belum dilakukan fault injection permission denied, file rusak, atau disk penuh.

Kriteria penerimaan:
1. Ubah `_write_back_visuals()` agar mengembalikan hasil terstruktur (updated/no-op/error) dan alasan.
2. Jika write-back diwajibkan tetapi gagal, hasil resolusi harus `partial`/error, bukan `ok`.
3. Gunakan penulisan atomik dan verifikasi file project dapat dibaca kembali dengan seluruh referensi visual yang diharapkan.
4. Tambahkan tes project.json valid, scenes tidak valid, JSON rusak, permission denied, atomic replace gagal, serta sumber plan.json yang memang tidak memerlukan write-back.



## 55. Rekonsiliasi CLI render dan persistensi status job — 2026-12-08

Baseline source: `main@4b8bbefb082f6623f086907cc5069f05e810edd9`.

### Penguatan bukti P0-062 — endpoint CLI render tidak cocok dengan route Bridge

Pemeriksaan ulang menemukan penyebab konkret yang memperkuat P0-062:
- `engine/studio_cli.py::cmd_render_start()` mengirim `POST /render/{project}` (baris 561–580).
- Pada `android/app/src/main/assets/studio-bridge.js`, satu-satunya route POST untuk memulai render yang terdaftar adalah `POST /workspaces/{name}/render` (baris 3493 dan seterusnya). Route status yang tersedia adalah `GET /workspaces/{name}/render/status` (baris 3543 dan seterusnya); tidak ditemukan handler `POST /render/{project}` pada file Bridge.
- Karena route CLI tidak cocok dengan handler Bridge, pemanggilan tersebut akan masuk jalur exception/response kosong pada `call_bridge()`; `cmd_render_start()` lalu menjalankan fallback yang hanya mengubah `project.stage = "render"` dan mengembalikan `status: ok` tanpa job ID atau bukti bahwa render berjalan.

Dampak dan klasifikasi:
- Ini bukan sekadar kemungkinan Bridge sedang mati: pada baseline yang diperiksa, path CLI memang tidak cocok dengan route Bridge yang tersedia.
- Pengguna CLI dapat menerima status sukses palsu dan mengira render telah dimulai padahal tidak ada job render yang dibuat.
- Temuan ini merupakan penguatan bukti untuk **P0-062**, bukan finding baru, agar tidak menggandakan ID. Belum dilakukan uji runtime HTTP/CLI; kesimpulan berasal dari pencocokan route source.

Kriteria penerimaan tambahan:
1. Samakan kontrak endpoint CLI dan Bridge, gunakan satu route canonical dan tes kontrak route.
2. Hilangkan fallback yang mengembalikan sukses ketika job tidak terkonfirmasi; kegagalan komunikasi/route harus menghasilkan status error yang eksplisit.
3. Tes integrasi harus memastikan CLI menerima job ID yang benar dan status job dapat dipoll hingga terminal state.

### AUD-113 — P2: status render job hanya hidup di memori Bridge dan hilang saat proses restart

Bukti:
- `studio-bridge.js` membuat `const renderJobs = new Map()` pada baris 81.
- Saat POST `/workspaces/{name}/render`, job baru hanya disimpan melalui `renderJobs.set(cleanName, job)` (baris 3532).
- GET `/workspaces/{name}/render/status` mengambil status hanya dari `renderJobs.get(cleanName)`; jika tidak ditemukan, endpoint mengembalikan status `idle` (baris 3543–3558).
- Metadata job (ID, progress, step, status, error, waktu dibuat) tidak terlihat ditulis ke penyimpanan durable. Pipeline hanya menulis `output_file` dan `stage` ke `project.json` setelah render selesai (baris 2721–2730).

Dampak:
- Ketika Bridge/Android process berhenti atau restart saat render berjalan, status dan identitas job hilang. Setelah Bridge hidup kembali, polling mengembalikan `idle` walaupun job sebelumnya pernah berjalan atau mungkin meninggalkan artefak sementara.
- UI tidak memiliki sumber status durable untuk membedakan job yang terputus, gagal, selesai, atau belum pernah dimulai. Pengguna dapat kehilangan progres dan tidak memperoleh mekanisme recovery yang dapat dipercaya.
- Belum dilakukan uji restart saat render aktif; dampak runtime masih perlu direproduksi.

Kriteria penerimaan:
1. Simpan job state secara durable (misalnya record job per workspace dengan ID unik dan updated timestamp), bukan hanya Map proses.
2. Saat Bridge startup, rekonsiliasi job berstatus running dengan proses/artefak aktual; tandai interrupted/failed secara eksplisit dan sediakan retry yang aman.
3. Persist status terminal, error, output path, ukuran, serta waktu mulai/selesai.
4. Tambahkan tes restart/recovery untuk job queued/running/done/error dan pastikan status tidak berubah menjadi idle secara diam-diam.

### Batas verifikasi

- Review dilakukan terhadap source pada `main@4b8bbefb082f6623f086907cc5069f05e810edd9`.
- Ini adalah static source review. Tidak ada HTTP integration test, render runtime, Bridge restart/fault injection, perangkat Android, atau E2E yang dijalankan.
- P0-062 diperkuat dengan ketidakcocokan route yang teramati; AUD-113 adalah finding terpisah tentang hilangnya status job saat restart.
- Tidak ada kode produksi yang diubah. Progres Fase 0 tetap IN PROGRESS / NOT ACCEPTED; Fase 1 tetap NOT STARTED.

## 47. Provider test coverage reconciliation dan metadata correctness — 2026-12-08

File test pada `main` diperiksa ulang: `tests/test_provider_free_policy.py` (11 test), `tests/test_provider_model_selection.py` (4), `tests/test_usage_tracker_retry_after.py` (4), `tests/test_llm_hub_routing.py` (5), dan `tests/test_legacy_router_free_policy.py` (8). Angka ini adalah deklarasi test yang terlihat pada file, bukan hasil eksekusi.

### 47.1 Coverage yang benar-benar ada

- Ada pengujian allowlist model Gemini, penyaringan OpenRouter `:free`, pemeriksaan harga prompt+completion melalui `_is_openrouter_free_model()`, penolakan provider paid-only dari Auto Router, invalidasi cache ketika API key berubah, serta penggunaan header `x-goog-api-key` pada fungsi discovery dan generation tertentu.
- Ada pengujian Retry-After numerik/HTTP-date dan beberapa alur fallback provider eksplisit.
- Test lama `test_legacy_router_free_policy.py` terutama menguji `engine.router` (legacy router), bukan hard-lock dan quota guard pada `engine.task_router` yang digunakan `llm_hub._resolve_route()` saat ini. Jangan menganggap coverage legacy tersebut membuktikan Auto Router V3.
- Tidak ditemukan test khusus pada `task_router._quota_ok()` untuk tracker `None`, row provider hilang, status hilang/unknown, exception, status exhausted, atau jalur fallback terakhir ketika semua kandidat tersaring oleh quota.
- Tidak ditemukan test yang membuktikan `requires_reasoning` ditegakkan oleh `_model_matches()`, bahwa live refresh memutakhirkan katalog yang dibaca selector, atau bahwa `_probe_candidate()` melakukan request live untuk direct provider.
- Tidak ditemukan test untuk konkurensi load-modify-save pada usage ledger, kegagalan `save_ledger()`, TTL/freshness katalog model, maupun verifikasi harga OpenRouter yang membedakan input dan output pada jalur refresh.

### 47.2 Temuan source-level tambahan

- **Bukti tambahan untuk AUD-100 — metadata kapabilitas model diisi dengan asumsi statis, bukan bukti per model (P1).** `verify_and_fetch_models()` memberi `tools=True` untuk semua model Groq dan Cerebras yang lolos daftar model, `tools=True` untuk semua model OpenRouter free, serta `multimodal=True` dan `tools=True` pada setiap model Gemini yang mendukung `generateContent`. `generateContent` bukan bukti bahwa model mendukung image input atau function/tool calling. Metadata tersebut dipakai router sebagai hard-lock; akibatnya router dapat mengirim tugas ke model yang tidak mendukung kapabilitas yang diminta. Lokasi: `engine/provider_config.py` sekitar baris 970–1080. Belum ada live model-by-model capability test.
- **AUD-116 — live refresh OpenRouter hanya memeriksa harga input, bukan harga output (P1 data correctness).** Dalam `usage_tracker.refresh_live_catalog_and_limits()`, model diterima jika `pricing.prompt` nol; `pricing.completion` tidak diperiksa. Ini berbeda dari `provider_config._is_openrouter_free_model()`, yang mensyaratkan prompt DAN completion nol serta suffix `:free`. Refresh menyimpan hasil ke `dynamic_models`, yang saat ini tidak dibaca selector (AUD-78), sehingga dampak auto-route langsung belum dibuktikan. Namun kontrak data refresh salah dan berbahaya bila dipakai UI atau selector di kemudian hari. Lokasi: `engine/usage_tracker.py` sekitar baris 430–455.

### 47.3 Test case wajib sebelum temuan dianggap tertutup

1. `task_router`: tracker `None`, provider row hilang, status hilang, status tidak dikenal, exception dari `is_available`, exhausted, dan fallback terakhir harus tidak memilih provider tanpa kuota yang dapat dipastikan.
2. `task_router`: `deep_creative` harus menolak model `reasoning=False`; `pipeline_execution` harus menolak model `tools=False`; visual harus menolak `multimodal=False`.
3. `provider_config`: model capability harus berasal dari metadata/allowlist yang dapat dipertanggungjawabkan; jangan memberi tools atau multimodal hanya karena endpoint chat tersedia.
4. `usage_tracker`: OpenRouter dengan prompt=0 dan completion>0 wajib ditolak; prompt=0 dan completion=0 hanya lolos jika ID dan status free juga sesuai kontrak.
5. `usage_tracker`: dua writer paralel harus mempertahankan total request/token dan retry deadline; kegagalan atomic save harus terlihat sebagai kegagalan, bukan sukses diam-diam.
6. `llm_hub`: direct provider probe harus membedakan key-present, cached-catalog, dan live-verified; jangan menyebut model live-verified hanya dari cache.
7. `llm_hub`: fallback harus mematuhi free eligibility, kuota, capability, dan tidak mengulang provider/model yang sama.

Status: ini adalah analisis coverage dan source-level. Test tidak dijalankan, tidak ada provider live yang dipanggil, dan tidak ada source produksi diubah. Progres Fase 0 tetap 83% karena hasil test eksekusi dan penutupan acceptance criteria belum tersedia.

## 56. Audit polling status render pada UI Android — 2026-12-08

Baseline source: `main@4b8bbefb082f6623f086907cc5069f05e810edd9`.

### AUD-114 — P1: kegagalan polling status render diabaikan sehingga UI dapat terkunci pada status berjalan

Bukti:
- `ProjectBoardScreen.kt` memulai polling di `LaunchedEffect(isRendering)` dan mengulang `while (isRendering)` dengan jeda satu detik (baris 533–537).
- Setiap iterasi memanggil `LinuxRuntimeManager.getRenderStatus(workspaceName)`.
- UI hanya menangani `res.onSuccess { .. }`; tidak ada `onFailure`, penghitung kegagalan, batas waktu, atau mekanisme keluar dari loop ketika request status gagal (baris 537–553).
- Pada respons sukses dengan status `idle` atau status non-terminal yang tidak dikenal, kode hanya memperbarui progress/step dan tidak menghentikan polling. Ini juga berinteraksi dengan AUD-113: setelah Bridge restart, Map job kosong dan endpoint mengembalikan `idle`, sehingga UI dapat terus menampilkan proses render berjalan tanpa batas.
- Status terminal yang ditangani eksplisit hanya `done` dan `error`.

Dampak:
- Jika Bridge berhenti/restart, koneksi sementara gagal, atau endpoint status tidak dapat dijangkau, UI dapat terus berada pada state render berjalan tanpa menjelaskan bahwa status tidak diketahui.
- Pengguna tidak memperoleh tindakan pemulihan yang jelas (misalnya cek ulang, hentikan polling, atau mulai ulang job). Progress dapat tampak membeku dan tombol render tetap tidak tersedia selama `isRendering` true.
- Ini adalah temuan pada UI Android utama, berbeda dari mismatch route CLI pada P0-062. Belum dilakukan simulasi Bridge mati/restart atau pengujian perangkat.

Kriteria penerimaan:
1. Tangani `Result.failure` dengan retry terbatas/backoff dan pesan status yang terlihat; jangan mengabaikan error polling.
2. Tetapkan batas waktu/status stale dan state eksplisit seperti `unknown/interrupted`; jangan menganggap `idle` sebagai render yang masih berjalan.
3. Saat job ID tersedia, polling harus mengikat status pada job ID yang sama agar job lama/baru tidak tertukar.
4. Sediakan aksi pemulihan yang aman (refresh status/retry atau mulai ulang setelah memastikan tidak ada job aktif).
5. Tambahkan tes UI/state untuk network error, Bridge restart, respons idle, status tidak dikenal, dan transisi done/error.

### Batas verifikasi

- Temuan berasal dari static review `ProjectBoardScreen.kt` dan kontrak `getRenderStatus()` pada `LinuxRuntimeManager.kt`.
- Belum dilakukan instrumented UI test, simulasi jaringan, restart Bridge, atau E2E render.
- Tidak ada kode produksi diubah. Progres Fase 0 tetap IN PROGRESS / NOT ACCEPTED; Fase 1 tetap NOT STARTED.

### 47.4 Baseline CI result verified — 2026-12-08

GitHub Actions workflow `Engine Tests` pada commit code-bearing `main@a3c24864851aad70155d4c580ac560daf840bb52` memiliki run **47639290315** dengan status `completed/success`. Job yang berhasil:
- `Python syntax and unit tests`: compile engine modules, `python -m unittest discover -s tests -v`, JavaScript syntax check untuk Bridge/auth, dan `node --test tests/test_bridge_auth.test.js`.
- `Android Kotlin compile (no APK packaging)`: compile Kotlin source melalui `:app:compileDebugKotlin`; job ini tidak membuat APK.

HEAD `main` saat verifikasi adalah `3878a15c1f8590dc5a6ae7cd0aecd6f02f5b9c80`. Perbandingan `a3c2486..3878a15` menunjukkan 9 commit di depan dan hanya 4 file dokumentasi berubah (`AGENTS.md`, `PROJECT_MEMORY.md`, `README.md`, `SESSION_HANDOFF.md`); tidak ada file source/workflow/test berubah. Dengan demikian run CI tersebut mencakup code tree yang sama dengan HEAD `main` saat pemeriksaan ini.

Batas bukti: status job sukses membuktikan command CI selesai tanpa error, tetapi tidak memberikan bukti tes perangkat Android, UI instrumentation, provider live, fault injection, render/TTS E2E, atau validasi output media. Test coverage gaps Section 47.1–47.3 tetap berlaku. Test tidak dijalankan ulang oleh sesi ini; hasil yang dicatat berasal dari run GitHub Actions yang sudah ada.

Rekonsiliasi skor: checklist source mapping layar sudah dinyatakan 12/12 pada roadmap Section 38, sehingga scorecard berbobot harus memakai kredit UI 12 (bukan 11). Dengan bobot tetap, total menjadi **retired audit scorecard = retired numeric progress tracking**. Kredit test tetap 7/8 karena device/E2E dan cakupan fault-injection masih terbuka. Ini koreksi konsistensi scorecard, bukan kenaikan karena klaim test baru.

Status Fase 0 **retired numeric progress tracking**. Fase 1 tetap NOT STARTED; tidak ada source produksi diubah, PR di-merge, atau APK dibangun.

## 57. Audit pemulihan metadata project/workspace — 2026-12-08

### AUD-115 — P1: project.json rusak diperlakukan sebagai proyek kosong dan dapat menimpa metadata yang masih bisa dipulihkan

Bukti pada `android/app/src/main/assets/studio-bridge.js`:
- `readWorkspaceProject()` mencoba membaca dan parse `project.json`; seluruh exception parse/read ditangkap dan diabaikan (sekitar baris 1107–1120).
- Setelah parse gagal, fungsi membentuk objek default kosong (scene kosong, audio null, output null), mencoba menulis objek default itu ke path `project.json`, juga dengan `catch (_) {}`, lalu tetap mengembalikan objek default (sekitar baris 1121–1141).
- `writeWorkspaceProject()` juga mengabaikan kegagalan parse file existing dan menggunakan `current = {}` sebelum menggabungkan nilai default dengan data dari UI (sekitar baris 1144–1168).
- Endpoint GET `/workspaces/{name}/project` menggunakan `readWorkspaceProject()` dan mengembalikan status `ok` bila fungsi tersebut tidak melempar exception (sekitar baris 3450–3458).

Dampak:
- Jika `project.json` terpotong/rusak atau gagal dibaca sementara, GET project dapat menampilkan proyek kosong seolah metadata valid. Jika default berhasil ditulis, file rusak asli langsung tertimpa; jika write gagal, UI tetap menerima data kosong.
- Pengguna dapat kehilangan akses ke daftar scene, prompt, visual, audio, output reference, dan metadata lain. Penyimpanan berikutnya dari Project Board dapat menulis struktur kosong/parsial di atas file yang gagal diparse, sehingga pemulihan menjadi lebih sulit atau tidak mungkin.
- Ini berbeda dari P0-060: P0-060 membahas kegagalan pembuatan project metadata baru; AUD-115 membahas korupsi/kegagalan baca metadata proyek yang sudah ada.
- Belum dilakukan simulasi file JSON terpotong, permission denied, atau recovery dari backup.

Kriteria penerimaan:
1. Jika file existing gagal dibaca/parse, jangan menggantinya otomatis dengan proyek kosong dan jangan mengembalikan status sukses.
2. Pertahankan file bermasalah untuk recovery; buat backup sebelum migrasi/perbaikan dan tampilkan error yang dapat ditindaklanjuti.
3. Bedakan workspace baru (project.json memang belum ada) dari project existing yang tidak valid.
4. Terapkan write atomik (temporary file + fsync/rename sesuai platform) dan validasi read-back sebelum menyatakan save berhasil.
5. Tambahkan tes file hilang pada workspace baru, JSON valid, JSON truncated, permission denied, gagal write/rename, dan recovery tanpa kehilangan scenes/audio/output metadata.

### Batas verifikasi

- Source review pada `main@4b8bbefb082f6623f086907cc5069f05e810edd9`; jalur UI Project Board memanggil GET/PUT project melalui `LinuxRuntimeManager.getProject()/saveProject()`.
- Belum ada fault injection filesystem, uji pemulihan, instrumented test, atau E2E.
- Tidak ada source produksi yang diubah. Progres Fase 0 tetap IN PROGRESS / NOT ACCEPTED; Fase 1 tetap NOT STARTED.


## 58. Rekonsiliasi validasi artefak final render dan TTS — 2026-12-08

### Penguatan bukti P0-065 — final render belum divalidasi dengan FFprobe sebelum job dinyatakan done

Pemeriksaan pada jalur Android utama:
- `executeRenderPipeline()` di `studio-bridge.js` memeriksa output akhir hanya dengan `fs.existsSync(finalOutPath)` dan `fs.statSync(finalOutPath).size !== 0` (sekitar baris 2715–2719).
- Setelah pemeriksaan tersebut, fungsi langsung menyimpan `proj.output_file` dan `proj.stage`, lalu mengatur `job.status = 'done'`, progress 100, serta output path/size (sekitar baris 2721–2730).
- Tidak ada pemanggilan FFprobe terhadap `finalOutPath` pada jalur finalisasi ini. FFprobe yang ditemukan pada Bridge di bagian lain digunakan untuk membaca durasi voiceover, bukan memvalidasi video final.
- Jalur `engine/build.py::render_pipeline()` juga mengembalikan path dari `mix_and_finalize()` setelah proses FFmpeg, tanpa validasi stream/resolusi/durasi final setelah file dipindahkan dari temporary ke target.

Dampak:
- File kosong dicegah, tetapi file non-kosong yang tidak memiliki video stream valid, durasi positif, codec/container yang diharapkan, atau resolusi sesuai masih dapat ditandai selesai.
- Kartu hasil render dapat muncul untuk artefak yang tidak dapat diputar atau tidak memenuhi spesifikasi output. Pengecekan ukuran bukan validasi integritas media.
- Ini memperkuat P0-065; belum dilakukan uji artefak korup atau file tanpa stream.

Kriteria penerimaan tambahan:
1. Jalankan FFprobe pada file final setelah atomic publish dan sebelum menyimpan status done.
2. Wajib validasi minimal satu video stream, codec/container yang didukung, resolusi sesuai target, durasi finite dan positif, serta audio stream sesuai kontrak audio output.
3. Jika validasi gagal, tandai job error dan jangan mengubah `project.output_file` ke artefak invalid.
4. Tambahkan fixture video valid, file terpotong, file nonzero tanpa stream, hanya audio, resolusi salah, durasi nol/NaN, dan output dual-audio.

### Penguatan bukti P0-066 — endpoint TTS Bridge menyatakan sukses berdasarkan exit code dan ukuran file saja

Bukti:
- Handler TTS Bridge menjalankan `edge_tts` dan pada event `close` mengembalikan HTTP 200 `status: ok` jika `code === 0`, file output ada, dan ukuran file lebih besar dari nol (sekitar baris 2234–2240).
- Handler tersebut tidak menjalankan FFprobe untuk memastikan MP3 dapat dibaca, memiliki stream audio, codec/sample rate yang diharapkan, dan durasi positif.
- Jalur CLI `engine/studio_cli.py::cmd_voice_generate()` memang mencoba membaca durasi dengan FFprobe (baris 441–452), tetapi jika FFprobe gagal/return code nonzero, exception diabaikan dan nilai default 10 detik tetap digunakan. Proses kemudian melanjutkan menyimpan `vo_file` dan sinkronisasi durasi scene (sekitar baris 454 dan seterusnya).

Dampak:
- File TTS non-kosong tetapi rusak/tidak memiliki stream audio dapat dilaporkan berhasil oleh Bridge.
- Pada jalur CLI, kegagalan FFprobe dapat disamarkan sebagai durasi 10 detik; durasi scene kemudian dapat disesuaikan berdasarkan angka fallback yang tidak berasal dari media sebenarnya.
- Ini memperkuat P0-066. Belum dilakukan fault injection terhadap file MP3 rusak atau kegagalan FFprobe.

Kriteria penerimaan tambahan:
1. Validasi artefak TTS dengan FFprobe sebelum mengembalikan sukses atau memperbarui referensi project.
2. Kegagalan FFprobe harus menjadi error/partial yang terlihat; jangan menggunakan durasi default sebagai fakta media tanpa penanda.
3. Pastikan file TTS memiliki audio stream, codec yang didukung, sample rate/channel yang valid, dan durasi finite positif.
4. Tambahkan tes untuk exit code 0 dengan file hilang, file kosong, file non-kosong rusak, file tanpa audio stream, FFprobe gagal, dan file MP3 valid.

### Batas verifikasi

- Review source pada `main@4b8bbefb082f6623f086907cc5069f05e810edd9`; tidak ada media fixture yang diproses.
- Tidak ada FFmpeg/FFprobe runtime, fault injection, tes perangkat, atau E2E yang dijalankan.
- P0-065 dan P0-066 diperkuat dengan bukti dari jalur Bridge/CLI saat ini; tidak dibuat ID duplikat.
- Tidak ada source produksi yang diubah. Progres Fase 0 tetap IN PROGRESS / NOT ACCEPTED; Fase 1 tetap NOT STARTED.


## 59. Inventaris cakupan tes untuk workflow render, TTS, dan persistensi — 2026-12-08

Pemeriksaan tree `main` menunjukkan tes yang terdaftar berada pada `tests/` dan mencakup autentikasi Bridge, kebijakan provider/free routing, reference DNA, dan beberapa keamanan Android/runtime. Workflow `.github/workflows/engine-tests.yml` menjalankan:
- `python -m compileall -q engine`
- `python -m unittest discover -s tests -v`
- `node --check` untuk Bridge dan auth helper, serta `node --test tests/test_bridge_auth.test.js`
- `./gradlew --no-daemon :app:compileDebugKotlin`

Cakupan yang tidak ditemukan pada baseline:
1. Tidak ada tes Bridge integration untuk route `POST /workspaces/{name}/render` dan polling status.
2. Tidak ada tes untuk mismatch CLI `/render/{project}` versus route Bridge, atau untuk mencegah fallback render palsu sukses.
3. Tidak ada tes state machine UI Android untuk polling failure, Bridge restart, status `idle`/unknown, atau timeout.
4. Tidak ada tes persistence/recovery render job setelah Bridge restart.
5. Tidak ada tes final media artifact FFprobe untuk video corrupt, no-stream, wrong resolution, duration invalid, atau audio contract.
6. Tidak ada tes TTS Bridge untuk file MP3 non-kosong tetapi invalid dan kegagalan FFprobe.
7. Tidak ada tes project metadata corruption/recovery untuk JSON truncated, read/write failure, atau atomic replace.
8. Tidak ada tes fault injection untuk attachment upload/cache, context memory persistence, dan asset write-back yang dibahas pada AUD-110–AUD-115.

Batas interpretasi:
- Inventaris ini menyatakan tes tersebut tidak ditemukan pada tree dan workflow yang diperiksa; bukan bukti bahwa semua tes di luar repository tidak ada.
- CI compile/syntax/auth checks tidak membuktikan alur render/TTS/persistensi berfungsi end-to-end.
- Tidak ada test suite yang dijalankan pada sesi audit ini; tidak ada hasil pass/fail baru yang diklaim.

Keluaran yang diperlukan untuk menutup gap:
- Tambahkan unit tests deterministik untuk state/persistence/validation.
- Tambahkan Node Bridge integration tests dengan filesystem/FFmpeg/FFprobe mock dan fault injection.
- Tambahkan Android instrumented/UI state tests untuk render polling dan recovery.
- Tambahkan minimal satu E2E render pada environment yang memiliki FFmpeg/FFprobe, dengan pemeriksaan output melalui FFprobe.
- Catat environment, fixture, perintah, dan hasil aktual; jangan menyamakan Kotlin compile dengan runtime/device verification.

**Progres Fase 0 tetap IN PROGRESS / NOT ACCEPTED.** Inventaris test gap melengkapi audit source, tetapi belum menggantikan pelaksanaan tes atau validasi workflow. Fase 1 tetap NOT STARTED.


## 60. Rekonsiliasi acceptance Fase 0 dan matriks bukti yang masih diperlukan — 2026-12-08

Tujuan bagian ini adalah menyatukan status acceptance criteria roadmap dengan bukti Sections 1–59. Ini bukan penutupan fase dan tidak mengubah skor.

### 60.1 Status acceptance criteria

| Kriteria roadmap | Status faktual | Bukti / gap penentu |
|---|---|---|
| Seluruh modul dan fitur yang terlihat pengguna tercatat | **TERPENUHI pada tingkat source mapping** | Inventaris layar selesai, termasuk Extensions (Section 47; kredit UI 12/12). Belum ada verifikasi bahwa semua kontrol berhasil saat runtime. |
| Semua alur inti memiliki peta UI → Bridge/API → engine/backend → service → output → storage | **BELUM TERPENUHI** | Route Bridge dan pemanggil Android telah dipetakan (Section 48), dan beberapa alur chat, attachment, generation, render, TTS, serta metadata ditelusuri (Sections 54–59). Belum ada satu matriks lengkap per alur yang membuktikan seluruh sambungan, respons error, hasil, dan persistensi. |
| Setiap temuan kritis memiliki lokasi, bukti, dampak, reproduksi atau alasan belum direproduksi | **TERPENUHI UNTUK TEMUAN YANG SUDAH DICATAT; reproduksi runtime masih terbuka** | Findings AUD/P0 menyertakan source evidence, dampak, acceptance tests, dan batas reproduksi. Mayoritas belum dikonfirmasi melalui fault injection/device/runtime. |
| PR tertunda dibandingkan baseline dan tidak diasumsikan aktif di main | **TERPENUHI untuk review snapshot terakhir; perlu recheck sebelum keputusan integrasi** | PR #1/#2 tetap diperlakukan sebagai draft terpisah, bukan baseline main. Keduanya tidak boleh di-merge langsung; perlu rebase/port selektif dan CI baru. |
| Daftar pengujian dan hasil dapat diulang | **BELUM TERPENUHI** | Inventory test dan gap telah dicatat (Sections 44, 50, 59), tetapi belum ada run baru pada sesi audit terakhir. CI run 47639290315 adalah bukti historis pada code-bearing SHA a3c24864851aad70155d4c580ac560daf840bb52, bukan hasil pengujian ulang atas seluruh acceptance matrix. |
| Backlog prioritas dan rencana Fase 1 disetujui pemilik | **BELUM TERPENUHI** | Backlog dan sequencing proposal tersedia, tetapi masih merupakan usulan. Persetujuan pemilik belum diberikan; Fase 1 tetap tidak boleh dimulai. |

### 60.2 Matriks validasi yang dapat diulang

| Kelompok | Pemeriksaan yang diperlukan | Lingkungan/bukti minimum | Status |
|---|---|---|---|
| CI deterministik | Python compile + unittest discovery; Bridge JS syntax/auth tests; Kotlin compile | GitHub Actions pada commit source terkini; simpan run ID dan SHA | Ada run historis sukses 47639290315; belum diulang pada checkpoint audit ini |
| Bridge contract | Route render, chat, upload, TTS, media, workspace/project dan error mapping | Node integration tests dengan Bridge process, request valid/invalid, assertion HTTP/status/body | Belum ada coverage E2E yang cukup |
| Android runtime | Setup cold start, Bridge readiness/auth, navigasi, upload attachment, polling render, restart/reconnect | Emulator/perangkat Android; log tersanitasi dan hasil skenario | Belum dijalankan |
| Provider gratis | Ketersediaan model, harga prompt+completion, capability, kuota akun, 401/403/429/5xx/timeout, fallback | Provider docs terkini dan uji live melalui secret store lokal; jangan kirim API key ke chat/log | Belum diverifikasi live |
| Workspace/persistence | Path containment/symlink, metadata corrupt/recovery, session/history, memory, attachment dan atomic write | Temporary fixture + fault injection (permission denied, disk full, malformed JSON, process interruption) | Belum dijalankan |
| Asset/download | Batas byte, MIME/signature, output path unik, concurrent download, yt-dlp failure, QA PASS/FAIL/INDETERMINATE | Stub HTTP/yt-dlp, fixture valid/corrupt/oversized, dua job paralel | Belum dijalankan |
| Render final | FFmpeg exit 0 dengan output corrupt, FFprobe stream/duration/resolution, decode smoke test, atomic publish | Fixture media dan binary FFmpeg/FFprobe; verifikasi Gallery hanya menampilkan output valid | Belum dijalankan |
| TTS/audio | Batas naskah, concurrency, unique job ID, FFprobe stream/duration, cancellation/restart | Edge TTS tersedia atau stub; fixture MP3 valid/corrupt dan fault injection | Belum dijalankan |
| Recovery/E2E | UI → request → engine/provider/worker → artifact → metadata/storage; stop/restart/network loss/quota exhaustion | Skenario pengguna penuh pada perangkat sasaran; bukti output dan state setelah restart | Belum dijalankan |

### 60.3 Aturan pembuktian dan urutan penutupan

1. Jalankan ulang CI deterministik pada source SHA yang dinyatakan sebagai baseline terkini; jangan menggunakan run historis sebagai bukti untuk commit lain.
2. Tambahkan/eksekusi tes kontrak dan fault injection untuk temuan P0/P1 yang dapat diuji tanpa provider live. Pisahkan temuan yang hanya source-level dari yang berhasil direproduksi.
3. Jalankan skenario Android runtime untuk setup, chat/attachment, workspace persistence, render polling, TTS, dan restart. Catat perangkat/OS, commit, langkah, hasil, serta log yang sudah disanitasi.
4. Verifikasi provider gratis secara live hanya melalui secret store lokal dan sumber resmi terkini. Bila akun/region/kuota tidak dapat diverifikasi, tandai capability sebagai unknown/unverified; jangan mengklaim gratis atau tersedia.
5. Lengkapi matriks setiap alur inti sampai output dan persistensi; tutup atau beri status eksplisit pada setiap gap.
6. Finalisasi backlog prioritas dan rencana Fase 1 untuk persetujuan pemilik. Sampai persetujuan eksplisit diberikan, tidak ada implementasi Fase 1, merge PR, atau APK.

### 60.4 Dampak terhadap progres dan ruang lingkup

- Progres Fase 0 tetap IN PROGRESS / NOT ACCEPTED (retired numeric progress tracking)**. Tidak ada perubahan bobot atau kredit dalam bagian ini.
- Kriteria yang belum terpenuhi mencegah status READY FOR REVIEW/COMPLETE.
- Fase 1–7 tetap NOT STARTED; Fase 1 belum disetujui.
- Tidak ada source produksi yang diubah, test baru yang dijalankan, provider live call, PR merge, atau APK build dalam rekonsiliasi ini.
- Baseline code-bearing yang memiliki CI evidence tetap a3c24864851aad70155d4c580ac560daf840bb52; sebelum validasi berikutnya, re-fetch HEAD main dan bandingkan source tree agar perubahan baru tidak terlewat.

## 61. Audit isolasi artefak render gagal — 2026-12-08

### AUD-118 — P1: FFmpeg gagal dapat meninggalkan MP4 parsial yang tetap ditampilkan Gallery sebagai hasil render

Source review pada `android/app/src/main/assets/studio-bridge.js` (blob `6ff7fd27cef1996a8b4deb08276536047c804fff`) menemukan:
- `executeRenderPipeline()` menulis hasil mux langsung ke `renders/final_<timestamp>.mp4`, bukan ke temporary artifact yang dipublikasikan secara atomik setelah validasi.
- Jika FFmpeg gagal setelah membuat file parsial, catch hanya menghapus `.tmp_render`; file `finalOutPath` tidak dihapus atau dikarantina.
- `buildGalleryTree()` menganggap folder `renders` sebagai finished-output directory dan memasukkan file MP4 non-hidden berdasarkan ekstensi/lokasi, tanpa memeriksa status job atau validitas FFprobe.
- Akibatnya job dapat berstatus error sementara MP4 parsial masih muncul sebagai finished render di Gallery.

Temuan ini berbeda dari P0-065: P0-065 adalah invalid output yang dapat ditandai job done karena validasi akhir tidak memadai; AUD-118 adalah file parsial dari job gagal yang masih dapat terlihat sebagai output selesai.

Kriteria perbaikan: render ke temporary file unik, validasi FFprobe sebelum atomic publish, hapus temporary/partial output pada semua jalur gagal, dan pastikan Gallery hanya menampilkan output yang memenuhi kontrak selesai. Regression tests wajib mensimulasikan FFmpeg non-zero setelah partial write, file hilang/korup, FFprobe gagal, serta publish sukses.

**Batas verifikasi:** source-level saja; belum ada fault injection FFmpeg atau Gallery runtime. Tidak ada source produksi diubah atau tes dijalankan. Progres Fase 0 tetap IN PROGRESS / NOT ACCEPTED; Fase 1 tetap NOT STARTED.

Bukti tambahan: `docs/audit/PHASE-0-RENDER-ARTIFACT-ISOLATION-2026-12-08.md`, commit `1682558678fc3de49bf6cd94a569e41d10ad0997` pada `phase-0/audit-progress`.

## 62. Rekonsiliasi kontrak baca/tulis metadata workspace dan status render — 2026-12-08

Audit source pada `main` mengonfirmasi dan memperdalam tiga jalur yang saling terkait; tidak membuat ID temuan duplikat:

### A. AUD-115 — pemulihan metadata rusak masih fail-open
- `studio-bridge.js`, `readWorkspaceProject()` (sekitar baris 1099): parse `project.json` dibungkus catch kosong. Jika file tidak dapat dibaca/JSON rusak, fungsi membuat objek default dan mencoba menulisnya ke path yang sama; kegagalan write juga ditelan.
- `listWorkspaces()` (sekitar baris 1263) menangkap parse error lalu mengembalikan metadata default dalam daftar workspace. UI dapat melihat project seolah-olah kosong tanpa indikator bahwa file aslinya rusak.
- `writeWorkspaceProject()` (sekitar baris 1141) juga menangkap kegagalan parse file lama, menggabungkan data baru dengan default, lalu menulis ulang file. Mutasi berikutnya dapat mengganti metadata yang tidak berhasil dibaca, bukan mempertahankan file untuk recovery.
- Ini bukti tambahan untuk AUD-115, bukan temuan baru. Dampak yang perlu diuji: hilangnya metadata project/scene/audio/output setelah file korup atau tidak terbaca.

### B. AUD-117 — jalur CLI dan Bridge memiliki kontrak persistensi berbeda
- CLI `engine/studio_cli.py` (`read_json_file()` sekitar baris 72, `read_project_json()` sekitar baris 98, `write_project_json()` sekitar baris 115) juga mengubah kegagalan parse menjadi default object; temuan false-success mutator tetap AUD-117.
- Bridge `writeWorkspaceProject()` menggunakan `fs.writeFileSync()` langsung ke `project.json` (sekitar baris 1165), bukan temp-file + atomic replace. Kegagalan melempar exception ke handler, tetapi proses berhenti saat penulisan dapat meninggalkan file terpotong. Tidak ada read-back/validasi struktur setelah write.
- Perbedaan kontrak ini perlu ditangani sebagai satu persyaratan integrasi: penulisan atomik, hasil persistensi eksplisit, validasi/read-back, dan larangan overwrite otomatis atas metadata yang korup.

### C. AUD-118 dan AUD-113 — output render dan status job belum menjadi transaksi durable
- `executeRenderPipeline()` (sekitar baris 2374) membuat `final_<timestamp>.mp4` langsung di `renders/` (sekitar baris 2629); pemeriksaan akhir hanya memastikan file ada dan ukurannya non-zero. Tidak ada FFprobe final untuk memverifikasi stream video, codec, dimensi, atau durasi.
- Setelah itu `proj.output_file`/`stage` diperbarui dan `writeWorkspaceProject()` dipanggil (sekitar baris 2721). Jika metadata write gagal, catch menandai job error tetapi file final yang sudah terbentuk tidak dibersihkan; jika metadata write sukses, job ditandai done tanpa pemeriksaan media final. Ini memperdalam AUD-118.
- `renderJobs` tetap disimpan dalam Map proses; endpoint status (sekitar baris 3543) mengembalikan idle bila entri tidak ada. Ini konsisten dengan AUD-113: status job hilang setelah Bridge restart dan tidak ada recovery durable yang ditunjukkan oleh jalur ini.

### Batas verifikasi dan acceptance yang belum terpenuhi
- Source baseline yang diperiksa: `engine/studio_cli.py` blob `5640dd7e0d43e2e7e4459e3b578a558b2fadba7a`; `studio-bridge.js` blob `6ff7fd27cef1996a8b4deb08276536047c804fff`.
- Review statis saja. Tidak dilakukan crash/fault injection, corrupt-project fixture, FFprobe runtime, Bridge/device test, atau E2E; tidak ada production source change.
- Test yang diperlukan: malformed/truncated project file harus dipertahankan dan dilaporkan; atomic-write interruption; write/read-back failure; render metadata write failure setelah file terbentuk; FFprobe reject file kosong/korup/tanpa video stream; restart Bridge saat render aktif dan setelah selesai.
- Fase 0 tetap IN PROGRESS / NOT ACCEPTED (retired numeric progress tracking)**. Tidak ada kredit tambahan karena audit ini memperjelas bukti temuan yang sudah ada, bukan menutup acceptance gate. Fase 1 tetap NOT STARTED dan tidak diotorisasi. Tidak ada PR merge atau APK build.
## 63. Validasi CI PR hardening dan status integrasi terhadap HEAD main — 2026-12-08

### 63.1 Bukti CI yang benar-benar tersedia
- PR #2 `audit/security-workspace-provider-fixes` berada pada head `359462d329720ab262c7825b908d7168f27c2657`, base `main` saat dibuat `404e4524ffd8dc156fd674bbe48ff3a2fc3c7d0e`, status OPEN dan DRAFT.
- GitHub Actions Quality Gates pada head PR tersebut lulus: run `47605371491` (pull_request) dan `47605368582` (push). Kedua job yang tersedia — Python compile/unit tests dan Node bridge syntax/regression tests — berstatus SUCCESS.
- Job-step detail mengonfirmasi `Compile Python sources`, `Run Python regression tests`, `Check bridge syntax`, dan `Run bridge regression tests` lulus. Ini bukti CI pada SHA PR #2, bukan validasi runtime Android atau provider live.
- HEAD `main` saat audit adalah `311b2b40a08cac541e2e6d0dc0e7f7d5bc743032`. Tidak ditemukan workflow run pada SHA HEAD ini melalui query push; combined status juga kosong. Jadi hasil PR #2 tidak boleh dipindahkan sebagai status CI main.

### 63.2 Temuan review integrasi PR #2
- PR #2 memuat perbaikan yang ditujukan pada temuan audit: validasi `project.json` fail-closed dan atomic write; render output `.part` lalu FFprobe sebelum publish; persistensi render job dan recovery status interrupted; path/symlink containment; free-only provider routing; dan penolakan rencana scene/media yang tidak terverifikasi.
- Test `tests/workspace-path-security.test.js` mencakup path traversal, absolute path, symlink escape, workspace duplicate/path, dimensi render, media roots, dan recovery job setelah Bridge restart.
- Coverage PR tersebut belum membuktikan seluruh acceptance terkait: belum ada fault-injection test untuk project.json korup/truncated dan atomic-write failure; belum ada simulasi FFmpeg partial-output/FFprobe failure dan metadata write failure; belum ada full render E2E; belum ada Android UI/device test.
- Quality Gates PR #2 hanya menjalankan Python dan Node. PR mengubah beberapa file Kotlin/UI Android, tetapi workflow PR tersebut tidak menjalankan Kotlin compile. Kotlin compile yang pernah lulus pada workflow lain bukan bukti untuk head PR ini.
- PR #2 telah diverifikasi **diverged** terhadap HEAD main saat ini: compare `main=311b2b40a08cac541e2e6d0dc0e7f7d5bc743032` dengan `head=359462d329720ab262c7825b908d7168f27c2657` menunjukkan 120 commits ahead dan 153 commits behind. PR tidak mergeable dan tidak boleh di-merge langsung; perlu rebase/port selektif lalu CI ulang.
- PR #1 juga masih OPEN/DRAFT dan menggunakan base `codex/stabilization-audit`, bukan `main`; tidak diperlakukan sebagai perubahan aktif pada main.

### 63.3 Keputusan audit
- CI PR #2 dicatat sebagai bukti validasi parsial untuk branch tersebut saja. Tidak ada acceptance gate Fase 0 yang ditutup karena source head yang diuji bukan HEAD main dan cakupan test belum mencakup Android/runtime/E2E/fault injection.
- Tidak ada PR merge, perubahan source produksi, atau APK build. Branch PR yang tertinggal tidak dihapus karena masih menyimpan perubahan unik yang perlu ditinjau.
- Fase 0 tetap IN PROGRESS / NOT ACCEPTED (retired numeric progress tracking)**. Ini bukan penilaian kesiapan produk; aplikasi belum dinyatakan siap.
- Langkah berikut yang mengurangi risiko paling besar: buat baseline branch kerja yang benar-benar berasal dari HEAD main, port perubahan PR secara selektif setelah review konflik/semantik, tambahkan fault-injection untuk project persistence dan render publication, lalu jalankan Python/Node/Kotlin CI pada SHA yang sama. Setelah itu baru device/E2E dan provider live verification.
## 64. CI baseline HEAD main — run 47957563895 (2026-12-08)

- Untuk memverifikasi source baseline terbaru, dibuat commit marker non-production `249da70c23a58d6528d88b9940d4d7cb9c164992` pada `main` melalui `tests/ci-trigger.md`. File ini hanya memicu workflow Engine Tests; tidak mengubah kode aplikasi.
- GitHub Actions run: `47957563895` — https://github.com/vinzhy80/Ghjs/actions/runs/47957563895 — pada SHA yang sama.
- Hasil yang sudah selesai: `python -m compileall -q engine` PASS; `python -m unittest discover -s tests -v` PASS; `node --check` untuk Bridge/auth PASS; `node --test tests/test_bridge_auth.test.js` PASS.
- Job `Android Kotlin compile (no APK packaging)` sudah melewati setup Java/Python dan instalasi Android SDK; langkah `:app:compileDebugKotlin` masih IN_PROGRESS saat checkpoint ini. Belum boleh dinyatakan lulus atau gagal.
- Ini adalah pengujian pada baseline main yang sebelumnya tidak memiliki CI run terdeteksi. Hasil Python/Node dapat dihitung sebagai bukti deterministik pada SHA ini; Kotlin dan runtime/device masih terbuka.
- Tidak ada APK packaging. Fase 0 tetap IN PROGRESS / NOT ACCEPTED sampai Kotlin compile selesai dan gap runtime/E2E/persistence/provider tetap ditutup dengan bukti. Fase 1 tetap NOT STARTED.
## 65. Hasil final CI baseline main — 2026-12-08

Run `47957563895` selesai dengan conclusion **SUCCESS** pada commit `249da70c23a58d6528d88b9940d4d7cb9c164992`.

| Job/step | Hasil |
|---|---|
| Python compile (`compileall -q engine`) | PASS |
| Python unit tests (`unittest discover -s tests -v`) | PASS |
| Bridge JavaScript syntax (`node --check`) | PASS |
| Bridge auth tests (`node --test tests/test_bridge_auth.test.js`) | PASS |
| Android Kotlin compile (`:app:compileDebugKotlin`) | PASS |
| APK packaging | NOT RUN (disengaja) |

Ini menutup kebutuhan **rerun CI deterministik pada baseline main** yang sebelumnya belum tersedia. Namun ini bukan device/runtime/E2E test, tidak memvalidasi hasil FFmpeg/FFprobe nyata, dan tidak membuktikan provider live gratis tersedia. Tidak ada tes fault-injection project persistence atau render partial-output pada main dalam run ini.

Skor Fase 0 tetap IN PROGRESS / NOT ACCEPTED (retired numeric progress tracking)**: kategori test inventory sudah memiliki kredit 7/8 dan sisa bukti yang belum ada adalah coverage/fault-injection serta Android device/E2E; tidak ada dasar untuk menambah kredit lagi hanya dari pengulangan CI compile/unit test. Tidak ada perubahan kode produksi, PR merge, atau APK build. Fase 1 tetap NOT STARTED.

## 66. Validasi kandidat: kontrak persistensi CLI dan recovery status render — 2026-12-08

### AUD-117 — false-success mutator CLI
- Pada kandidat PR #3, `write_project_json()` kini melempar `OSError` jika `write_json_file()` gagal. Mutator project/script/scene/voice/audio/publish yang sebelumnya mengabaikan boolean tidak lagi dapat melanjutkan ke `UI_SYNC` atau mengembalikan hasil sukses setelah kegagalan simpan.
- `write_json_file()` kini memakai temporary file unik di direktori yang sama, flush + fsync, `os.replace()`, dan cleanup jika gagal. Ini mengurangi collision antar penulis dan menjaga file lama saat replace gagal.
- Regression test baru mensimulasikan replace failure dan memastikan metadata lama tetap utuh serta temporary file dibersihkan. Test mutator memastikan write failure dilempar dan `emit_ui_sync` tidak dipanggil.

### AUD-113 — status job setelah state store rusak
- Kandidat Bridge kini menyimpan error recovery saat file render-job JSON tidak dapat dibaca/format invalid atau ada entri rusak. Status endpoint tidak lagi melaporkan `idle` jika status sebelumnya tidak dapat dipastikan; ia mengembalikan error eksplisit. File korup tetap dipertahankan untuk recovery manual dan entri valid tetap dipulihkan.
- Dua regression test baru mencakup file JSON korup dan campuran entri valid/rusak.

### Bukti validasi kandidat dan batasannya
- Source/test head: `888e321ed9a910e4d99e07f753a871a3a6eca52f`, branch `phase-0/fix-project-json-fail-closed`, Draft PR #3.
- CI run `47961624632` dan duplicate `47961628308` SUCCESS: Python compile + 56 Python tests; Node syntax + 18 Node tests; Android `:app:compileDebugKotlin`. Tidak ada APK packaging.
- Head PR terbaru setelah sinkronisasi dokumen dengan main: `a8a6bc0063ae4b358c3d909265fd74be3a02ce66`. Perubahan relatif terhadap source/test head teruji hanya `PROJECT_MEMORY.md` dan `SESSION_HANDOFF.md`; kode produksi dan tes sama.
- Semua perbaikan di atas masih berada pada PR draft, belum masuk `main`; jangan menganggap AUD-117 atau AUD-113 telah diperbaiki pada baseline produk sebelum review/merge.
- Real Android FFmpeg/FFprobe, Android device/UI, full UI→Bridge→engine→output E2E, dan provider gratis live masih belum diverifikasi. Fase 0 tetap IN PROGRESS / NOT ACCEPTED; Fase 1 NOT STARTED; APK tidak dibangun.


## 67. Kontrak status runtime Android dan persistensi render job — 2026-12-08

### AUD-119 — false-positive Bridge health dan provider selection
- `StudioRepository.refreshRuntime()` sebelumnya menganggap Bridge siap jika respons health non-null, sekalipun payload menyatakan error. Kini readiness hanya true untuk `status == "ok"`; `serverRunning` juga harus sejalan dengan health yang valid dan UI memperoleh pesan error saat gagal.
- `setActiveModel()` sebelumnya memperbarui StateFlow dan ChatController tanpa memeriksa hasil HTTP. Kini perubahan state hanya diterapkan setelah `StudioApiResponse.isOk`; refresh tetap dijalankan untuk menyelaraskan katalog aktual.
- `testAndSaveProvider()` kini mensyaratkan HTTP success selain flag `ok` di body, sehingga body yang keliru tidak dapat mengalahkan status HTTP gagal.
- Regression tests source-contract ditambahkan untuk health check dan pemilihan model yang gagal.

### AUD-120 — kegagalan persistensi progres render
- Proxy job render sebelumnya mengabaikan nilai balik `persistRenderJobs()`; progres/status dalam memori dapat bergerak tanpa snapshot durable yang berhasil.
- Kini kegagalan snapshot dicatat per workspace dan status endpoint mengembalikan error eksplisit. Mutasi job tetap tercermin di memori; setiap snapshot atomik yang berhasil menulis seluruh job membersihkan error persistensi. Pipeline memeriksa error pada tahap akhir.
- Jika status akhir gagal dipersist setelah metadata proyek berhasil menyimpan referensi output, output final dipertahankan agar metadata tidak menunjuk ke file yang dihapus. Jika metadata belum committed, output tetap di-rollback seperti sebelumnya.
- Regression tests mencakup kegagalan rename pada state store, pemulihan persistensi pada retry, dan kegagalan persistensi status akhir setelah metadata output committed.

### Bukti CI kandidat
- Candidate source/test head saat penulisan: `24d5c501352f1415c76a208167dc6df2c1f881b2` (branch `phase-0/fix-project-json-fail-closed`, Draft PR #3).
- CI run `47963852895`: Python compile + 56 tests PASS; Node syntax + 20 tests PASS; Android Kotlin compile masih IN_PROGRESS pada checkpoint ini. Jangan menyatakan seluruh CI lulus sebelum job Kotlin selesai.
- CI sebelumnya `47963748859` menemukan syntax error pada regex assertion baru; regex diperbaiki pada commit `ed2bb2b1dd306e657c383b8fca1b3e421b5ebe9c` sebelum run terbaru.
- Perubahan masih di PR draft, belum digabung ke `main`. Perbaikan ini tidak menggantikan real Android FFmpeg/FFprobe, device UI, alur UI→Bridge→engine→output, dan provider AI gratis live.
- Fase 0 tetap IN PROGRESS / NOT ACCEPTED; Fase 1 NOT STARTED; APK tidak dibangun.


## 68. Rekonsiliasi kandidat PR #3 dan CI Android — 2026-12-08

- Revalidasi PR #3: masih OPEN dan DRAFT, belum merge. Branch kandidat `phase-0/fix-project-json-fail-closed` dibandingkan dengan `main` saat ini menunjukkan **46 ahead / 0 behind**; base/main SHA `1ba579a02ad683442176df652831f3cce68c464d`. Perubahan kandidat mencakup Bridge, Android StudioRepository, CLI, dan regression tests; bukan sekadar dokumentasi.
- CI run `47963861347` pada source/test SHA `24d5c501352f1415c76a208167dc6df2c1f881b2` berstatus **SUCCESS**. Job Python compile + 56 unit tests PASS; Node syntax/regression suite 20 tests PASS; Android `:app:compileDebugKotlin` PASS. APK packaging tidak dijalankan.
- PR head docs-sync yang tercantum pada metadata PR adalah `5e372fecaa100252a79dfff587f43ce214a075e6`; PR body menyatakan perubahan sejak source/test SHA teruji hanya `PROJECT_MEMORY.md` dan `SESSION_HANDOFF.md`. Dengan demikian CI berlaku untuk source/test tree yang sama, bukan bukti uji perangkat.
- CI ini memperkuat validasi kandidat AUD-113/AUD-117/AUD-119/AUD-120, tetapi kandidat masih draft dan belum masuk main. Tidak menutup real Android FFmpeg/FFprobe, device/UI, full UI→Bridge→AI→scene→render→Gallery→restart E2E, atau provider gratis live. Tidak ada dasar menaikkan skor.
- **Fase 0 tetap IN PROGRESS / NOT ACCEPTED (retired numeric progress tracking)**, IN PROGRESS; ini bobot deliverable audit, bukan skor kesiapan produk. Fase 1 NOT STARTED dan belum diotorisasi. Tidak ada merge atau APK build.


## 69. Test discovery correction — 2026-12-08

- Static inspection of candidate branch `phase-0/fix-project-json-fail-closed` found that `test_bridge_health_requires_explicit_success_status` and `test_failed_provider_selection_does_not_update_chat_or_model_state` were indented inside the `if __name__ == "__main__":` block after `unittest.main()`. Under CI's import-based `python -m unittest discover -s tests -v`, those two methods were not defined/discovered.
- Corrected `tests/test_android_runtime_security.py`: both tests are now methods of `AndroidRuntimeSurfaceTests`, and the `unittest.main()` guard is at EOF. Candidate commit: `ddd6cda274d4100738db1972869cbf5e1aa2da6c`.
- Expected discovery delta: +2 tests relative to the previously reported 56 Python tests, subject to CI confirmation. A workflow run for this exact commit was not returned by the GitHub Actions lookup at this checkpoint; do not claim these tests passed until a fresh run is visible and successful.
- PR #3 remains OPEN/DRAFT. Candidate currently compares 47 ahead / 2 behind main. Reverse comparison confirms the two main-only changes are `PROJECT_MEMORY.md` and `SESSION_HANDOFF.md` only; no main-only product source/test files. Reconcile documentation ancestry before any merge. Candidate implementation remains unmerged.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. This closes a test-discovery defect in the candidate test suite, not any physical-device or full-workflow acceptance gate. Real Android FFmpeg/FFprobe, device/UI, complete project→AI→scene→render→Gallery→restart E2E, and live free-provider checks remain open. Phase 1 NOT STARTED; no APK packaging.


## 70. CI partial result for test-discovery fix — 2026-12-08
- CI run `47966396467` (push, commit `ddd6cda274d4100738db1972869cbf5e1aa2da6c`) and PR run `47966405098` were created. Python syntax/unit-test job completed SUCCESS: **58 Python tests passed**; log confirms `Ran 58 tests`, `OK`. Node syntax/authentication checks and Node suite completed SUCCESS: **20/20 passed**.
- Android `:app:compileDebugKotlin` job was still IN_PROGRESS at this checkpoint in both runs. Therefore the overall workflow is NOT YET SUCCESS; do not claim Android compile passed for this commit until job completion.
- The two previously undiscovered tests are now included in the 58-test discovery run. No app runtime/device test, real FFmpeg/FFprobe integration, or complete workflow E2E was run.
- Candidate compare at this checkpoint: 47 ahead / 4 behind main. Reverse diff continues to show main-only changes are documentation-only (`PROJECT_MEMORY.md`, `SESSION_HANDOFF.md`); source/test diff is the 7-file candidate change set. Reconcile docs ancestry before merge.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; PR #3 stays OPEN/DRAFT/unmerged. Phase 1 NOT STARTED; no APK packaging.


## 71. Full CI success after test-discovery correction — 2026-12-08
- Push workflow run `47966396467` (run #214) completed **SUCCESS** on exact candidate commit `ddd6cda274d4100738db1972869cbf5e1aa2da6c`. Pull-request workflow run `47966405098` (run #215) also completed with both jobs SUCCESS.
- Python syntax/compile + **58/58 unit tests PASS**; log explicitly reports `Ran 58 tests` and `OK`. Node bridge syntax/authentication checks + **20/20 tests PASS**. Android `:app:compileDebugKotlin` PASS. APK packaging was not run.
- This confirms the two Android runtime/provider contract tests previously hidden from unittest discovery now execute and pass.
- Candidate vs main is 47 ahead / 6 behind at this checkpoint. Reverse comparison shows all six main-only commits touch only `PROJECT_MEMORY.md` and `SESSION_HANDOFF.md`; candidate source/test tree has no main-only changes. Documentation ancestry still needs reconciliation before any merge.
- CI does not validate physical Android device/UI, actual Android FFmpeg/FFprobe runtime, full project→AI→scene→render→Gallery→restart workflow, or live free-provider availability. Those Phase 0 gates remain open.
- PR #3 remains OPEN/DRAFT/unmerged. **Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED. No APK packaging.


## 72. Hardening validasi TTS Bridge dan CLI — 2026-12-08

- Bridge TTS kini menulis ke MP3 sementara, memvalidasi dengan FFprobe sebelum atomic rename/publish, dan mensyaratkan audio stream, codec MP3, durasi finite positif, sample rate valid, serta jumlah channel valid. File sementara/final dibersihkan saat gagal; instalasi edge-tts yang gagal mengembalikan HTTP 503.
- CLI TTS kini menghasilkan ke file sementara, memvalidasi metadata MP3 sebelum mengganti audio/vo.mp3, dan menghapus fallback durasi 10 detik yang sebelumnya menyamarkan kegagalan FFprobe. Kegagalan FFprobe, metadata malformed, audio stream hilang, codec/sample rate/channel invalid, atau durasi tidak valid menggagalkan generasi tanpa merusak VO lama.
- Regression tests Bridge: MP3 valid, file non-empty tanpa audio stream, dan FFprobe gagal. Regression tests CLI: valid + durasi aktual, FFprobe gagal dengan VO lama tetap utuh, tanpa audio stream, dan metadata JSON non-object.
- Candidate commits: Bridge 45f4c6904682847d3305ff985d5367db2acff076; Bridge tests 13c547ffbffa5de77b7280cbaa8ccfd712235ccb; CLI 136cab4458a40aceb00dabba88d0644c7d59130e; latest CLI tests d40ed1bbcd4d4422dd8bdb1366f978b227527f7e.
- CI run 47966937864 completed SUCCESS for Bridge TTS changes: Python 58 tests, Node 23 tests, Android Kotlin compile PASS. Latest CLI head run 47967153371: Python compile + 62 tests PASS; Node syntax/auth + 23/23 PASS; Android Kotlin compile still IN_PROGRESS at checkpoint.
- This addresses the P0-066 source-level false-success path and adds deterministic regression coverage. It does not prove live Edge TTS/provider network availability, physical Android runtime, or UI-to-TTS-to-render E2E.
- Candidate compare: 54 ahead / 8 behind main; reverse compare shows main-only commits touch only PROJECT_MEMORY.md and SESSION_HANDOFF.md. PR #3 remains OPEN/DRAFT/unmerged. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED; no APK.


## 73. Full CI success for TTS validation hardening — 2026-12-08
- Latest candidate head: d40ed1bbcd4d4422dd8bdb1366f978b227527f7e. Engine Tests run 47967153371 (run #225) completed SUCCESS.
- Python compile + **62/62 unit tests PASS**; Node Bridge syntax/authentication checks + **23/23 tests PASS**; Android :app:compileDebugKotlin PASS. The logs for the exact head confirm the test counts and successful jobs. No APK packaging.
- Bridge TTS validation candidate also passed run 47966937864 (Python 58, Node 23, Kotlin compile). Latest CLI candidate adds strict FFprobe JSON-shape validation and a regression test; latest head run #225 includes that test.
- P0-066 is addressed at source + deterministic CI-test level in PR #3 candidate: no success on non-empty but invalid MP3, no 10-second duration fallback on FFprobe failure, and existing VO preserved when validation fails.
- This still does not prove live Edge TTS network/service availability, physical Android device playback, UI integration, or full project→AI→TTS→render→Gallery→restart E2E.
- Candidate is 54 ahead / 10 behind main. Reverse comparison confirms all 10 main-only commits touch only PROJECT_MEMORY.md and SESSION_HANDOFF.md; no main-only source/test changes. PR #3 remains OPEN/DRAFT/unmerged.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED. APK packaging not run.


## 74. Remediasi AUD-103/AUD-104 pada kandidat PR #3 — 2026-12-08

- Candidate head: `2e165860eb6fb5fcdef2a0a6775d655369594bba`; branch `phase-0/fix-project-json-fail-closed`; PR #3 tetap OPEN/DRAFT/unmerged.
- AUD-103: `engine/media_fetcher.py::run_qa()` diubah menjadi satu pemanggilan FFprobe untuk membaca stream dan format. Non-zero exit, JSON malformed, struktur stream hilang, stream wajib hilang, dimensi tidak valid, dan durasi tidak valid tidak lagi dapat lolos sebagai PASS. Video membutuhkan video stream/dimensi/durasi; audio-only membutuhkan audio stream/durasi; image membutuhkan stream gambar/dimensi. Video tanpa audio tetap diizinkan.
- AUD-103 regression suite baru: enam tes deterministik pada `tests/test_media_fetcher_qa_fail_closed.py` untuk ffprobe non-zero, stream list hilang, duration-only tanpa video stream, audio-only valid, video valid tanpa audio, dan JSON malformed.
- AUD-104: unduhan yt-dlp kini memakai direktori staging unik per job, `--no-playlist`, dan tidak lagi mengambil file berdasarkan snapshot folder bersama atau mtime file lama. Job harus menghasilkan tepat satu file media non-empty dan lulus QA sebelum dipublikasikan. File dipublikasikan dengan nama unik; salinan workspace menggunakan temporary file dan atomic replace.
- AUD-104 regression suite baru: tiga tes deterministik pada `tests/test_media_fetcher_download_isolation.py` untuk output baru, exit sukses tanpa file dengan stale file tersedia, serta dua unduhan paralel yang harus menghasilkan artefak masing-masing.
- Bridge `downloadMedia()` kini menolak stdout non-JSON, response bukan object, status/file tidak valid, serta QA yang tidak lulus. Tiga Node tests ditambahkan pada `tests/test_bridge_workspace_persistence.test.js`.
- Commit source/test terkait: `16e94677` (QA), `be987eda` (QA tests), `e646b3c6` + `3b3a65ee` (isolated download), `d545faa1` (download tests), `42c4a1ad` (Bridge validation), `2e165860` (Node tests and fixture correction).
- **Verification boundary:** lookup workflow run untuk candidate head `2e165860` belum mengembalikan run. Source/tests sudah committed ke branch, tetapi perubahan AUD-103/AUD-104 ini BELUM dinyatakan CI PASS. Tidak ada real network download, real FFprobe binary, Android device, atau E2E yang dijalankan.
- Fase 0 tetap IN PROGRESS / NOT ACCEPTED; tidak ada kredit progres sebelum CI dan acceptance evidence tersedia. Fase 1 NOT STARTED. PR #3 tetap draft; tidak merge dan tidak build APK.


## 75. Penutupan false-success pada CLI QA — 2026-12-08

- Review lanjutan AUD-103 menemukan celah kedua: subcommand `media_fetcher.py qa` mencetak `passed: false` tetapi tidak mengembalikan exit code gagal. Pemanggil CLI yang hanya memeriksa exit code dapat menganggap QA berhasil.
- Perbaikan kandidat `bb28ef4f2fda8095af33adf04b671b574b1625cf`: QA CLI sekarang keluar 0 hanya jika `passed is True`; hasil invalid/unknown keluar 1.
- Dua tes tambahan pada `tests/test_media_fetcher_qa_fail_closed.py` memverifikasi exit code 1 untuk media ditolak dan 0 hanya untuk media lolos. Test inventory tambahan ini belum dijalankan pada CI.
- Candidate source/test head terbaru: `51ed5932ab82d6a0160974c2d57870b9fed43050`. Workflow lookup untuk SHA ini mengembalikan daftar kosong. Run #225 pada SHA sebelumnya `d40ed1bb..` memang SUCCESS, tetapi tidak mencakup perubahan AUD-103/AUD-104 ini.
- Semua perubahan media pada Section 74–75 masih **committed but not CI-verified**. Tidak ada klaim test PASS atau runtime/device validation. Fase 0 tetap IN PROGRESS / NOT ACCEPTED; PR #3 OPEN/DRAFT; Fase 1 NOT STARTED; APK tidak dibangun.


## 76. Hasil CI parsial remediasi media — 2026-12-08

- Run #246 push `47968816704` dan PR `47968824549` pada SHA `51ed5932..` menemukan kegagalan test harness QA: Python 73 tests berakhir 4 failures + 2 errors; Android Kotlin compile PASS; Node step dilewati karena Python job gagal.
- Candidate kemudian mengisolasi subprocess stub pada QA regression tests (commit `a757e53c1375ee78295e7a82352ecb511546b098`). Ini perubahan harness untuk membuat mock probe deterministik dan tidak memengaruhi subprocess global.
- Run #250 `47969193109` pada SHA `a757e53c..`: Python compile + **73 tests PASS**; Node syntax/auth + **26/26 tests PASS**. Job Android Kotlin compile masih IN_PROGRESS pada checkpoint ini; overall workflow belum boleh dinyatakan SUCCESS.
- Hasil ini memverifikasi test AUD-103/AUD-104 di Python/Node pada kandidat tersebut, termasuk concurrent download fixture dan Bridge response validation. Belum memverifikasi Android FFmpeg/FFprobe nyata, download jaringan, atau alur UI→hasil video.
- Candidate head `a757e53c..`; PR #3 OPEN/DRAFT/unmerged. Fase 0 tetap IN PROGRESS / NOT ACCEPTED sampai Kotlin job selesai dan device/E2E acceptance gates ditutup. Fase 1 NOT STARTED; no APK.


## 77. Remediasi AUD-105 — batas salin aset library — 2026-12-08

- Candidate Bridge commits `68d2aa82`, `4f024d48`, `88f38ecd` membatasi `copyLibraryAssetToWorkspace()` melalui canonical realpath containment untuk workspace root, target directory, library root, kategori, dan sumber file. Target absolute/NUL, traversal, workspace symlink escape, target symlink escape, kategori symlink escape, dan source symlink di luar kategori ditolak.
- File disalin ke temporary file unik dalam target directory lalu dipublikasikan dengan rename; file temporary dibersihkan saat error.
- Enam Node regression tests ditambahkan: traversal, target symlink, source symlink, workspace-root symlink, category-root symlink, dan valid copy.
- Candidate head `307c2d6c2c85beb0b1f6053a7740e535f6d07261`. CI run #262 `47969624201`: Python compile + **73 tests PASS**; Node syntax/auth + **32/32 tests PASS**. Android Kotlin compile masih IN_PROGRESS pada checkpoint ini.
- AUD-103/AUD-104 test coverage juga berada pada source/test tree yang sama. Tidak ada real Android device, real network download, FFmpeg runtime, atau full UI-to-video E2E yang dijalankan.
- Phase 0 tetap **retired audit scorecard**; PR #3 OPEN/DRAFT/unmerged. Fase 1 NOT STARTED dan APK tidak dibangun.


## 78. Remediasi AUD-106 — audio mastering workspace containment — 2026-12-08

- Candidate Bridge commit `727dcca0f5f08c41d9d151147ba93312e827edc1` mengubah `handleAudioMaster()` agar menolak absolute path dan NUL, memverifikasi canonical workspace root di bawah `WORKSPACES_DIR`, membatasi path input secara lexical dan realpath, menolak file/symlink yang keluar dari workspace, dan mengizinkan hanya ekstensi audio yang didukung.
- Input harus regular file. Output dibuat pada direktori input yang sudah diverifikasi di dalam workspace; jalur tidak lagi dapat menulis output mastering ke lokasi di luar workspace.
- Empat Node regression tests ditambahkan: relative traversal, absolute path, symlink escape, dan file audio valid yang berhasil dimaster ke lokasi workspace.
- CI run #268 `47969999102` pada candidate SHA `9d62689abc7e8f1878ea687106d45f26294d1b04`: Python compile + **73 tests PASS**; Node syntax/auth + **36/36 tests PASS**. Android Kotlin compile masih IN_PROGRESS pada checkpoint ini.
- Run #266 `47969916996` pada SHA sebelumnya gagal akibat race test harness: dua worker paralel memasang/menghapus patch global `run_qa` bersamaan, sehingga QA tests menerima mock yang salah dan satu worker menjalankan ffprobe nyata yang tidak tersedia. Commit `9d62689a` memindahkan patch QA ke scope tunggal di luar thread pool; run #268 membuktikan Python/Node suites kembali PASS.
- AUD-105 sudah mendapat CI penuh pada run #262 `47969624201`: Python 73, Node 32, Android Kotlin compile seluruhnya PASS. AUD-106 masih menunggu Kotlin run #268.
- Fase 0 tetap IN PROGRESS / NOT ACCEPTED. PR #3 OPEN/DRAFT/unmerged. Device Android nyata, FFmpeg/FFprobe runtime, full production E2E, Gallery/restart, dan live provider masih belum diverifikasi. Fase 1 NOT STARTED; APK tidak dibangun.


## 79. Full CI success — AUD-103/AUD-104/AUD-105/AUD-106 candidate — 2026-12-08

- Candidate SHA `9d62689abc7e8f1878ea687106d45f26294d1b04`; Engine Tests run #268 `47969999102` completed **SUCCESS**.
- Python compile + **73/73 unit tests PASS**.
- Node Bridge syntax/authentication + **36/36 tests PASS**.
- Android `:app:compileDebugKotlin` PASS. APK packaging was not run.
- This CI head contains media QA fail-closed (AUD-103), isolated download and artifact validation (AUD-104), canonical library/workspace copy containment (AUD-105), and audio mastering workspace containment (AUD-106).
- Run #266's red Python result was caused by the download-concurrency test patching a shared global QA function from two worker threads; this race was corrected by applying the mock once around the concurrent test. Run #268 verifies all Python/Node tests pass after the correction.
- Scope limit: this is CI evidence only. It does not prove real Android FFmpeg/FFprobe execution, network media download, full project→AI→scene→render→Gallery→restart E2E, or live free-provider availability.
- PR #3 remains OPEN/DRAFT/unmerged. Phase 0 remains IN PROGRESS / NOT ACCEPTED; no increase until device/E2E and remaining audit acceptance gates are evidenced. Phase 1 NOT STARTED; no APK.


## 80. Audit lanjutan integritas usage ledger — 2026-12-08

### AUD-121 — P1: kegagalan dan konkurensi penyimpanan usage ledger tidak dipropagasikan

Baseline: `main`, file `engine/usage_tracker.py` (blob `a12d435847506dab61f9b1fc2a733dbacdb0541e`). Source review dilakukan pada 2026-12-08; tidak ada runtime fault injection atau test execution pada sesi ini.

Bukti source:
- `save_ledger()` memakai satu nama temporary tetap (`usage_ledger.json.tmp`), tidak melakukan flush/fsync, lalu mengembalikan `False` pada semua exception tanpa menyampaikan detail kegagalan.
- `record_usage()`, `update_from_headers()`, `mark_retry_after()`, dan akhir `refresh_live_catalog_and_limits()` memanggil `save_ledger()` tetapi mengabaikan nilai boolean. Pemanggil tetap mengembalikan entry/status seolah mutasi tersimpan.
- Operasi read-modify-write tidak dilindungi lock/transaksi. Dua request paralel dapat membaca snapshot yang sama lalu saling menimpa; penggunaan temporary filename bersama juga membuka race pada write/replace.
- `load_ledger()` mengubah JSON yang gagal diparse menjadi object kosong/default. Pemanggil berikutnya dapat menulis ledger baru di atas file yang rusak, tanpa error pemulihan yang eksplisit dan berpotensi menghilangkan riwayat kuota lokal.

Dampak: penghitung request/token, batas live, dan retry-after dapat berbeda dari nilai durable. UI/router dapat membaca quota state yang stale atau kehilangan riwayat penggunaan; kegagalan disk dapat tampak seperti penyimpanan berhasil. Belum dibuktikan bahwa jalur ini selalu menyebabkan pemilihan provider berbayar/di luar kuota, sehingga dampak tersebut tidak diklaim.

Remediasi dan acceptance tests:
1. Bedakan file ledger benar-benar belum ada dari file existing yang malformed/non-object; jangan menimpa file rusak secara otomatis, simpan/pulihkan dengan error eksplisit.
2. Gunakan update atomik dengan temporary file unik pada direktori yang sama, flush + fsync, replace, dan cleanup; pertimbangkan fsync direktori untuk durability.
3. Serialisasi read-modify-write lintas thread/proses (lock yang sesuai untuk runtime Android) atau gunakan penyimpanan transaksional.
4. Propagasikan kegagalan save ke caller dan UI/router; jangan mengembalikan status seolah quota update durable.
5. Tambahkan tes paralel yang membuktikan total request/token tidak hilang, tes save failure yang mempertahankan file lama dan memberi error, malformed-ledger recovery, retry-after persistence, serta rollover harian/bulanan.

Status: **OPEN — source-level finding**. Belum ada perubahan production, tes, fault injection, atau provider live call. Fase 0 tetap IN PROGRESS / NOT ACCEPTED; Fase 1 NOT STARTED dan belum diotorisasi. PR #3 tidak mencakup file ini; jangan menganggap PR #3 menutup AUD-121.


## 81. Revalidasi finding chat/session yang sudah ada — 2026-12-08

Pemeriksaan ulang dilakukan terhadap code-bearing `main`; tidak membuat ID duplikat.

- **AUD-54 masih OPEN.** Pada `android/app/src/main/assets/studio-bridge.js` (main blob `6ff7fd27cef1996a8b4deb08276536047c804fff`), handler `DELETE /sessions/:id` masih menghapus file session dan mengosongkan active_session_id tanpa menghentikan proses di `activeChatProcs` atau menandai session sebagai deleted. Handler `proc.on('exit')` masih menambahkan hasil assistant dan memanggil `saveSession(session)`. Race penghapusan-transkrip masih mungkin terjadi. Bukti source-level; belum direproduksi dengan proses berjalan.
- **AUD-53 masih OPEN.** Pada `engine/operator.py` (main blob `d83ff989f826a1d57d614d35937ee6ffdf253d43`), `save_chat_history()` tetap menangkap semua exception, menghapus temp file bila ada, dan tidak mengembalikan status. Pemanggil agent tidak dapat membedakan history tersimpan atau gagal. Bukti source-level; belum ada storage fault injection.

Tidak ada source production change atau test run pada revalidasi ini. Prioritas berikutnya adalah tes deterministik race delete-vs-process-exit dan persistence failure; remediasi hanya setelah ruang lingkup fase/otorisasi mengizinkan perubahan production.


## 82. Audit integrasi lampiran multimodal — 2026-12-08

### AUD-122 — P1: lampiran dapat diterima UI tetapi diabaikan tanpa error pada jalur AI

Baseline source: `main`; `studio-bridge.js` blob `6ff7fd27cef1996a8b4deb08276536047c804fff`, `LinuxRuntimeManager.kt` blob `9dcbabb50d7cfcae47aa95c080bcaf7ee1822f9b`, `operator.py` blob `d83ff989f826a1d57d614d35937ee6ffdf253d43`, `llm_hub.py` blob (fetch 2026-12-08; see code path below). Source review only; no Android runtime/provider call executed.

Bukti alur:
1. Android `uploadHubAttachment()` membaca file lalu menolak hanya jika kosong atau >25 MiB. Bridge `POST /api/upload-attachment` juga menerima hingga 25 MiB.
2. Bridge meneruskan path sebagai `--file`; `operator.py` meneruskan daftar tersebut ke `run_agent_turn(attachments=..)`.
3. Direct provider memanggil `build_vision_content()` → `prepare_attachments()` → `encode_attachment()`. Fungsi tersebut mengembalikan `None` jika path tidak ada/exception, dan menolak file sumber > `MAX_IMAGE_BYTES = 6 MiB` sebelum pemrosesan resize. Akibatnya file 6–25 MiB diterima oleh upload, tetapi tidak disertakan ke payload visual.
4. Video memerlukan `make_contact_sheet()`. Jika FFmpeg tidak tersedia, fungsi mengembalikan item dengan base64 kosong dan `skipped: ffmpeg tidak tersedia`; `build_vision_content()` hanya mengirim item yang memiliki base64, sehingga request tetap berjalan sebagai teks biasa.
5. Bila tidak ada gambar yang berhasil disiapkan, OpenAI-compatible branch mengirim user_prompt saja; Gemini mengirim text part saja. Tidak ada error yang memaksa UI menyatakan lampiran gagal. Pemilihan CLI provider juga memanggil `run_cli_agent()` tanpa attachments; hasil CLI menandai `multimodal: False`.

Dampak: pengguna dapat melihat lampiran terunggah/terpilih dan mengirim chat, tetapi model mungkin tidak pernah menerima isi gambar/video. UI berisiko menampilkan jawaban seolah-olah analisis lampiran dilakukan. Jalur fallback ke provider CLI juga tidak mempertahankan lampiran multimodal. Ini merupakan kegagalan alur inti, bukan sekadar keterbatasan UI.

Remediasi/acceptance:
- Lakukan preflight seluruh attachment sebelum request: validasi file/path, MIME/ekstensi, ukuran, dan kemampuan provider; jangan diam-diam drop.
- Resize/kompres gambar sebelum menerapkan batas payload, atau selaraskan batas upload dengan batas multimodal yang benar-benar didukung.
- Untuk video tanpa FFmpeg, tampilkan error eksplisit atau gunakan jalur alternatif yang benar-benar dapat mengekstrak frame; jangan kirim prompt seolah sukses.
- Saat fallback ke CLI non-multimodal, tahan fallback untuk request yang memerlukan gambar atau minta persetujuan/nyatakan keterbatasan sebelum mengirim prompt tanpa lampiran.
- Tambahkan tes unit untuk >6 MiB dan <=25 MiB image, file rusak/unsupported, missing FFmpeg, video contact sheet, file hilang, provider CLI fallback, dan assertion bahwa payload benar-benar berisi image part atau request ditolak eksplisit.
- Android E2E: upload → preview → send → assert request payload contains image bytes/frames → restart session and verify attachment reference remains resolvable.

Status: **OPEN — source-level finding**. Belum ada patch production, test run, device E2E, atau provider live call. Fase 0 tetap IN PROGRESS / NOT ACCEPTED. PR #3 tidak mencakup remediasi AUD-122 dan tetap draft/unmerged.


## 83. Audit render lifecycle, recovery, dan validasi artefak — 2026-12-08

### AUD-123 — P1: render job tidak durable/recoverable dan output hanya divalidasi keberadaan/ukuran

Baseline: `android/app/src/main/assets/studio-bridge.js` pada `main`, blob `6ff7fd27cef1996a8b4deb08276536047c804fff`. Source review; tidak menjalankan FFmpeg/FFprobe pada perangkat.

Bukti:
- Status job disimpan hanya di `const renderJobs = new Map()` dalam memori proses Bridge. POST render mengisi Map; GET status hanya membaca Map. Tidak ditemukan penulisan job manifest/queue ke disk atau rekonstruksi status dari filesystem saat startup.
- Tidak ada endpoint cancellation render yang terlihat pada route workspace render/status. Proses FFmpeg berjalan melalui `execFileAsync`; handle proses tidak disimpan ke job untuk cancellation/recovery.
- `executeRenderPipeline()` membersihkan `.tmp_render` pada awal dan akhir pipeline. Setelah app/Bridge restart, status job hilang; pekerjaan yang sedang berlangsung tidak dapat di-resume dari checkpoint yang durable. Status GET kembali idle jika Map kosong.
- Output akhir dianggap valid jika path ada dan ukuran >0. Tidak ada pemanggilan FFprobe untuk memastikan stream video/audio, codec, resolusi, durasi positif, atau file dapat didekode sebelum `job.status='done'` dan `project.output_file` dipublikasikan.
- Saat FFmpeg gagal pada tahap final mux, catch menghapus `.tmp_render` tetapi tidak menghapus file final parsial yang mungkin sudah dibuat di `renders/`; gallery scanner mengindeks file media berdasarkan ekstensi sehingga artefak rusak berpotensi tampil sebagai hasil.

Dampak: status render dapat hilang setelah restart, pengguna tidak dapat membatalkan pekerjaan secara terkontrol, dan file kosong-nonzero/corrupt/wrong stream dapat dipublikasikan sebagai selesai. Ini langsung bertentangan dengan acceptance gate produksi video dan pemulihan setelah restart.

Remediasi/acceptance:
1. Persist job manifest (job id, workspace, status, progress, step, input snapshot/hash, output temp/final, timestamps, pid/process identity bila relevan, error) dengan atomic durable writes.
2. Saat startup, rekonsiliasi job: tandai interrupted secara eksplisit atau resume dari checkpoint aman; jangan laporkan idle bila ada job interrupted.
3. Simpan child process handle dan implementasikan cancel endpoint yang mengirim TERM lalu KILL dengan cleanup aman; cancellation tidak boleh menghapus artefak job lain.
4. Render ke nama staging `.part`, jalankan FFprobe pada staging (video stream wajib, resolusi sesuai preset, durasi >0, audio sesuai kontrak output), dan hanya atomic rename/publish setelah validasi lulus.
5. Hapus staging/partial output pada failure; jangan masukkan file gagal ke Gallery. Tambahkan crash/restart tests di tiap tahap, cancel tests, FFprobe negative fixtures, serta Android device E2E.

Status: **OPEN — source-level finding**. Tidak ada production patch, FFmpeg/FFprobe execution, cancellation test, atau restart E2E pada sesi ini. Fase 0 tetap IN PROGRESS / NOT ACCEPTED; PR #3 tidak menutup AUD-123.


## 84. Bukti silang Gallery untuk AUD-123 — 2026-12-08

Pemeriksaan `buildGalleryTree()` pada `studio-bridge.js` mengonfirmasi bahwa Gallery memindai file berdasarkan ekstensi dan klasifikasi folder, bukan status render atau hasil probe. Semua file video berekstensi `.mp4/.mov/.mkv` di bawah `renders/` dimasukkan ke daftar `finished` selama file terlihat sebagai file biasa; tidak ada pemeriksaan ukuran minimum, FFprobe, metadata job, atau status publikasi. Karena itu, partial/corrupt `final_*.mp4` yang tertinggal dari kegagalan mux berpotensi tampil sebagai hasil selesai. Ini bukti silang untuk AUD-123, bukan finding baru.

Gallery memang membangun ulang indeks dari filesystem pada setiap permintaan, sehingga file output yang sudah selesai dan tersimpan dapat ditemukan kembali setelah Bridge restart. Namun perilaku tersebut tidak memulihkan status/progress pekerjaan render yang sedang berjalan atau terputus; status job tetap hilang karena Map in-memory. Belum dilakukan device restart test.



## 85. Audit lifecycle penghapusan workspace saat render aktif — 2026-12-08

### AUD-124 — P1: workspace dapat dihapus ketika render masih berjalan tanpa membatalkan job

Baseline: `main`, `android/app/src/main/assets/studio-bridge.js`, blob dari pemeriksaan terkini. Source review only; belum ada uji race runtime.

Bukti:
1. Endpoint `DELETE /workspaces/:name` dan alias `DELETE /api/projects/:name` langsung memanggil `deleteWorkspace()` tanpa memeriksa `renderJobs` atau menghentikan proses render.
2. `deleteWorkspace()` menjalankan `fs.rmSync(wsPath, { recursive: true, force: true })` terhadap seluruh direktori workspace.
3. Render job disimpan di Map proses (`renderJobs`) dan `executeRenderPipeline()` menjalankan FFmpeg secara asynchronous menggunakan path workspace yang sama. Tidak ada process handle render yang disimpan untuk pembatalan.
4. Setelah penghapusan, entri job tidak langsung dihapus/ditandai cancelled. GET render status dapat tetap menampilkan job aktif meskipun workspace sudah tidak ada. Bila workspace dengan nama sama dibuat kembali sebelum proses lama berhenti, proses lama masih memegang nama/path yang sama dan berisiko menulis artefak ke workspace baru atau mengganggu file render baru.
5. Ini berbeda dari AUD-123: AUD-123 membahas durability/recovery/validasi job; AUD-124 adalah race antara operasi destructive workspace lifecycle dan render aktif.

Dampak:
- Penghapusan workspace dapat memutus render secara tidak terkontrol dan menghasilkan status job yang tidak konsisten.
- Pembuatan ulang workspace dengan nama yang sama dapat terkena side effect dari job lama.
- Pengguna tidak memperoleh kontrak aman bahwa penghapusan menunggu render selesai atau membatalkannya terlebih dahulu.

Reproduksi yang diperlukan:
- Mulai render dengan FFmpeg test double yang menahan proses.
- Kirim DELETE workspace ketika job berstatus running.
- Verifikasi kebijakan yang diharapkan: DELETE ditolak dengan konflik, atau job dibatalkan dan proses benar-benar berhenti sebelum direktori dihapus.
- Uji pembuatan ulang nama workspace segera setelah delete; pastikan proses/job lama tidak dapat menulis ke direktori baru.
- Uji kedua endpoint DELETE agar memiliki perilaku identik.

Acceptance/remediasi:
1. Definisikan kontrak eksplisit: larang penghapusan workspace saat render aktif (409) atau lakukan cancellation terkontrol dan tunggu exit sebelum menghapus.
2. Simpan handle proses render dan status cancellation yang durable/terobservasi; jangan menganggap perubahan status Map sebagai bukti proses sudah berhenti.
3. Ikat job pada identitas workspace/instance, bukan hanya nama direktori, agar workspace yang dibuat ulang tidak dapat dimasuki job lama.
4. Hapus direktori hanya setelah proses render dipastikan berhenti; lakukan cleanup staging dan validasi status.
5. Tambahkan deterministic race tests untuk dua endpoint delete, cancellation timeout, process exit, dan recreate-same-name.

Status: **OPEN — source-level finding**. Belum ada patch production, race test, atau uji perangkat. Tidak mengubah persentase Fase 0: **retired audit scorecard**. Fase 1 tetap NOT STARTED/unauthorized.

## 86. Audit keamanan ekstraksi arsip Android — 2026-12-08

### AUD-125 — P1: ZIP extraction tidak memvalidasi path entry dan dapat mengalami Zip Slip

Baseline: `main`, `android/app/src/main/java/com/contentstudio/app/runtime/BootstrapInstaller.kt` dan `LinuxRuntimeManager.kt`. Source review only; belum ada malicious-archive runtime reproduction.

Bukti:
1. `BootstrapInstaller.install()` membentuk `File(stagingPath, entry.name)` langsung dari nama ZIP entry, lalu membuat direktori/menulis file tanpa canonical-path containment check. Entry seperti `././..` dapat keluar dari `usr-staging`.
2. `LinuxRuntimeManager.extractStudioCore()` juga membentuk `File(dest, entry.name)` langsung dari entry arsip `studio-core.zip` tanpa memastikan hasil canonical path tetap di bawah `dest`.
3. Ekstraksi studio-core menangkap exception secara luas dan hanya menulis warning; setup utama dapat berlanjut walau core archive tidak lengkap.
4. `BootstrapInstaller` memproses `SYMLINKS.txt` dengan target dan link path yang berasal dari isi arsip. Tidak ada validasi bahwa link path tetap berada di staging atau target symlink memenuhi kebijakan yang aman. Kegagalan membuat symlink hanya dicatat sebagai warning, lalu instalasi dapat berlanjut.
5. `android/scripts/download-bootstrap.sh` mengambil arsip dari URL rilis/mirror tetapi tidak memverifikasi checksum/signature sebelum arsip menjadi aset APK. Ini memperbesar dampak jika sumber/artefak distribusi terkompromi; catat sebagai hardening supply-chain terkait, bukan bukti kompromi.

Dampak:
- Arsip yang dibuat khusus atau artefak unduhan yang terkompromi dapat menulis file di luar direktori ekstraksi selama proses setup.
- Setup berpotensi menampilkan kesiapan meski ekstraksi symlink/core tidak lengkap.

Acceptance/remediasi:
1. Validasi setiap ZIP entry sebelum membuat file: normalisasi separator, tolak absolute path, drive prefix, NUL, dan traversal; canonical/normalized destination wajib tetap berada di dalam staging/dest.
2. Validasi `SYMLINKS.txt` secara terpisah: link path harus berada di staging; target dibatasi pada root prefix yang diizinkan dan tidak boleh membuat escape chain.
3. Gagal-kan instalasi secara eksplisit jika symlink wajib gagal atau core archive wajib tidak berhasil diekstrak; jangan menelan kegagalan menjadi warning lalu menandai runtime siap.
4. Verifikasi integritas arsip bootstrap dan studio-core dengan checksum yang dipin di source/release manifest; hindari HTTP/insecure package trust sebagai asumsi keamanan.
5. Tambahkan unit tests malicious ZIP entries (./, absolute, backslash traversal, nested traversal), symlink escape, corrupted archive, and valid archive regression. Pastikan tidak ada file yang tercipta di luar temp root.

Status: **OPEN — source-level security finding**. Belum ada patch atau exploit reproduction.

## 87. Audit konkurensi startup Android Bridge — 2026-12-08

### AUD-126 — P1: proses Bridge dapat dibuat ganda oleh concurrent ensureServerRunning calls

Baseline: `main`, `android/app/src/main/java/com/contentstudio/app/runtime/LinuxRuntimeManager.kt`. Source review only; belum ada deterministic concurrent-start reproduction pada Android.

Bukti:
1. `ensureServerRunning()` melakukan health check, memanggil `shutdownServerCleanly()`, lalu `startBackgroundNodeServers()` tanpa mutex/serialized state yang mencakup keseluruhan transisi.
2. `startBackgroundNodeServers()` memeriksa `!isProcessAlive(bridgeProcess)` lalu membuat `ProcessBuilder` dan menetapkan `bridgeProcess` tanpa sinkronisasi. Dua caller dapat sama-sama melewati check sebelum salah satunya menyimpan process handle.
3. Jalur caller mencakup `MainActivity.onResume()` yang memulai thread `ensureServerRunning()`, watchdog proses yang memanggil `ensureServerRunning()`, dan HTTP recovery (`httpRequest`) yang juga dapat memanggilnya.
4. Dua proses Node dapat bersaing atas port 18950 dan resource runtime; satu proses mungkin gagal bind, watchdog bisa salah menilai proses, serta `bridgeProcess` hanya menunjuk salah satu handle. `shutdownServerCleanly()` dapat meninggalkan proses lain hidup karena hanya menghentikan handle yang tersimpan.

Dampak:
- Startup/recovery yang intermiten, proses orphan, konflik bind port, health check flapping, dan status UI yang tidak konsisten.
- Shutdown tidak menjamin semua instance Bridge berhenti jika race telah terjadi.

Acceptance/remediasi:
1. Serialisasi lifecycle start/stop/restart dengan Mutex/single-flight; health-check, stop lama, spawn, readiness, dan publish handle harus menjadi satu transisi atomik.
2. Jangan memanggil blocking `ensureServerRunning()` dari banyak thread tanpa koordinasi; sediakan API suspend/await atau satu lifecycle owner.
3. Kaitkan watchdog pada identitas Process instance/generation sehingga exit callback proses lama tidak memicu restart/menimpa status proses baru.
4. Shutdown harus menunggu exit dan menangani semua child process yang dimiliki; jangan menghapus handle sebelum termination diverifikasi.
5. Tambahkan deterministic tests untuk dua simultaneous starts, start-vs-stop, stale watchdog exit, port already bound, dan shutdown/restart. Acceptance: maksimal satu Bridge owner/process aktif dan health endpoint stabil.

Status: **OPEN — source-level concurrency finding**. Belum ada patch atau race reproduction.

### Catatan batas bukti dan progres
- AUD-125/AUD-126 berasal dari source review atas `main`; tidak mengubah production code.
- Fase 0 tetap IN PROGRESS / NOT ACCEPTED. Tidak menaikkan persentase dari penemuan temuan baru; remediasi, regression tests, Android real-device checks, dan end-to-end acceptance masih menjadi gate.
- Fase 1 tetap NOT STARTED/unauthorized. APK packaging tetap ditunda.
## 88. Audit cakupan pengujian Android Runtime — 2026-12-08

### AUD-127 — P1: lifecycle/runtime Android belum memiliki test source dan dependency test khusus

Baseline: `main`, `android/app/build.gradle.kts`, `android/` tree pada commit `fa4faf9211162ad65a4bb843615347c53776873d`.

Bukti:
1. `android/app/build.gradle.kts` mendeklarasikan `testInstrumentationRunner`, tetapi dependencies hanya berisi `implementation(..)`; tidak ada dependency JUnit, AndroidX test runner/rules, atau Compose UI test.
2. Tree repository Android tidak memuat `src/test/` atau `src/androidTest/` pada baseline yang diaudit.
3. Workflow `engine-tests.yml` menguji engine Python/Node; tidak membuktikan Kotlin Android runtime, bootstrap extraction, service lifecycle, Bridge process management, permissions, MediaStore/Gallery, atau process-death recovery.
4. Workflow `build-apk.yml` adalah packaging/build pipeline dan bukan pengganti automated runtime acceptance. Build yang berhasil tidak membuktikan perilaku runtime.

Dampak:
- Temuan AUD-125 dan AUD-126, serta startup/recovery, backup, foreground service, dan MediaStore behavior tidak memiliki regression guard Android yang dapat dijalankan di CI.
- Perubahan Kotlin berisiko lolos tanpa pengujian perilaku; source review saja tidak cukup untuk klaim siap pakai.

Acceptance/remediasi:
1. Tambahkan unit-test source dan dependency yang sesuai untuk path validation, ZIP extraction, bootstrap validation, token storage/URL validation, lifecycle state transitions, and concurrency coordinator.
2. Tambahkan instrumentation tests untuk app startup, permission denial/grant, foreground service start/stop, Bridge health/recovery, Gallery MediaStore publish, and process restart persistence.
3. Sediakan fake Process/Bridge/HTTP seam agar lifecycle race/fault tests deterministic tanpa bergantung pada perangkat untuk setiap skenario.
4. CI wajib menjalankan Android unit tests dan compile/test instrumentation artifacts; physical-device acceptance tetap gate terpisah.
5. Jangan hitung APK build success sebagai Android runtime test pass.

Status: **OPEN — test coverage/acceptance gap**. Belum ada Android test harness atau tests ditambahkan pada checkpoint ini.

## 89. Audit fallback kuota provider AI — 2026-12-08

### AUD-128 — P1: jalur fallback terakhir mengabaikan status kuota exhausted

Baseline: `main`, `engine/task_router.py`, source review. Belum ada test reproduksi atau perubahan produksi.

Bukti:
1. `select_best_route()` membangun `candidates` melalui prioritas dan fallback order dengan memanggil `_quota_ok(pid, usage_tracker)`.
2. Jika seluruh kandidat kosong, blok terakhir mengiterasi semua provider dan menambahkan route pertama yang valid hanya berdasarkan `if route:`; pemeriksaan `_quota_ok()` tidak dilakukan pada blok ini.
3. Dengan katalog provider yang terkonfigurasi dan memiliki model gratis valid, tetapi usage tracker menandai semua provider `exhausted`, jalur terakhir tetap dapat mengembalikan salah satu provider tersebut. Ini melewati keputusan kuota yang sudah diterapkan pada dua tahap sebelumnya.
4. `engine/llm_hub.py` kemudian menggunakan route yang dikembalikan untuk membangun daftar kandidat eksekusi. Pemeriksaan kuota di tahap eksekusi tidak konsisten untuk kandidat pertama karena status dapat diperiksa ulang hanya pada kondisi tertentu dan ketika masih ada kandidat berikutnya.

Dampak:
- Auto Router dapat mencoba provider yang sudah dinyatakan kehabisan kuota, menyebabkan request gagal/terbuang dan UX menyatakan fallback padahal tidak mematuhi status kuota.
- Status kuota exhausted tidak menjadi hard gate ketika semua provider telah exhausted.

Acceptance/remediasi:
1. Hapus fallback terakhir yang mengabaikan kuota atau wajib menerapkan `_quota_ok()` di sana; bila semua provider exhausted, kembalikan `no_provider_reason` yang eksplisit.
2. Pastikan pengecualian fail-open pada `_quota_ok()` saat usage tracker error ditinjau sebagai kebijakan terpisah; jangan campur kegagalan pembacaan kuota dengan status exhausted yang eksplisit.
3. Tambahkan regression test: semua provider exhausted menghasilkan provider kosong; satu provider available memilih provider itu; quota tracker exception mengikuti kebijakan fail-open/fail-closed yang diputuskan eksplisit.
4. Tambahkan integration test `run_agent_turn` untuk memastikan provider exhausted tidak dipanggil dan pesan kuota/fallback konsisten.

Status: **OPEN — source-level routing defect**. Belum dipatch atau direproduksi melalui test.

### Catatan batas bukti dan progres
- AUD-128 adalah temuan source-level di `main`; belum ada perubahan kode produksi atau regression test.
- Fase 0 tetap IN PROGRESS / NOT ACCEPTED. Fase 1 tetap NOT STARTED/unauthorized. Tidak ada APK build.


## 90. Audit penghapusan workspace saat sesi AI aktif — 2026-12-08

### AUD-129 — P1: penghapusan workspace menghapus file sesi tanpa menghentikan proses chat aktif

Baseline: `main`, `android/app/src/main/assets/studio-bridge.js`; source review only.

Bukti:
1. `deleteWorkspace()` menghapus direktori workspace, lalu mengiterasi `SESSIONS_DIR` dan menghapus file sesi JSON jika `sess.workspace === cleanName`.
2. Fungsi tersebut tidak memeriksa atau menghentikan child process pada `activeChatProcs` untuk session ID yang terkait workspace.
3. Jalur chat menjalankan child process dan menyimpan referensi pada `activeChatProcs.set(session.id, proc)`. Ketika child process mengirim hasil/error, handler menambahkan pesan ke objek sesi lalu memanggil `saveSession(session)`, yang menulis kembali file sesi ke `SESSIONS_DIR`.
4. Karena delete dan handler child-process berjalan asynchronous/event-driven, sesi yang file-nya sudah dihapus dapat dibuat kembali oleh `saveSession()` setelah penghapusan workspace selesai. Ini menghasilkan sesi yatim yang masih menunjuk workspace yang sudah tidak ada. Proses juga tetap mengonsumsi resource dan dapat mengirim event ke klien setelah proyek dihapus.
5. Endpoint DELETE workspace dan alias DELETE project sama-sama memanggil `deleteWorkspace()`; tidak ada guard/cancel untuk sesi aktif.

Dampak:
- Riwayat sesi dapat muncul kembali setelah pengguna menghapus workspace.
- Chat aktif dapat terus berjalan terhadap konteks/path workspace yang telah dihapus dan menghasilkan state yang tidak konsisten.
- UI dapat menerima event chat yang terlambat untuk workspace yang sudah tidak tersedia.

Acceptance/remediasi:
1. Buat operasi penghapusan terkoordinasi: tandai workspace sebagai deleting agar request baru ditolak, identifikasi sesi terkait, hentikan seluruh child process sesi dan tunggu exit/cleanup.
2. Setelah semua proses selesai, hapus sesi dan workspace; lindungi `saveSession()` agar tidak menulis sesi milik workspace deleting/deleted.
3. Gunakan identity/generation token atau status tombstone untuk mencegah callback child process lama menulis state setelah delete/recreate workspace bernama sama.
4. Hapus/validasi active_session_id jika mengarah ke sesi terkait dan pastikan state aktif tidak merujuk workspace yang dihapus.
5. Tambahkan deterministic Node regression tests: delete saat chat berjalan, late child close/error setelah delete, recreate workspace dengan nama sama, dan delete saat sesi tidak aktif. Acceptance: tidak ada proses chat aktif, file sesi yatim, atau callback yang mengubah state setelah delete selesai.

Status: **OPEN — source-level lifecycle/persistence race**. Belum ada reproduksi test atau patch.

### Catatan batas bukti dan progres
- AUD-129 adalah source-level finding di `main`; belum ada perubahan produksi.
- Fase 0 tetap IN PROGRESS / NOT ACCEPTED. Fase 1 tetap NOT STARTED/unauthorized. APK tetap ditunda.


### AUD-128 — tambahan bukti eksekusi kandidat

Pemeriksaan lanjutan pada `engine/llm_hub.py::run_agent_turn()` menemukan kondisi kedua: kandidat yang berstatus exhausted hanya dilewati bila `idx < len(candidates) - 1`. Jika provider exhausted berada di posisi terakhir, loop tetap memanggil provider tersebut. Jadi hardening perlu menolak kandidat exhausted tanpa bergantung pada posisi; bila semua kandidat exhausted, hasil harus berupa alasan kuota habis yang eksplisit. Ini tetap source-level finding, belum ada regression test.


## 91. Audit Gallery refresh dan konsistensi state — 2026-12-08

### AUD-130 — P1: kegagalan Bridge Gallery disamarkan sebagai Gallery kosong dan menimpa state terakhir

Baseline: `main`, `LinuxRuntimeManager.kt`, `StudioRepository.kt`, `GalleryScreen.kt`; source review only.

Bukti:
1. `LinuxRuntimeManager.fetchGalleryTree()` mengembalikan `GalleryTreeResult()` kosong ketika HTTP response bukan 200 atau ketika parsing/network melempar exception. Error tidak diteruskan ke caller.
2. `StudioRepository.refreshGallery()` selalu menetapkan hasil tersebut ke `_galleryTree.value`, sehingga kegagalan sementara Bridge/network menghapus daftar Gallery yang sebelumnya tampil di memori.
3. `GalleryScreen` memanggil refresh saat screen dibuka melalui `LaunchedEffect(Unit)` dan membungkusnya dengan `runCatching`, tetapi tidak memiliki state loading/error/retry yang membedakan kegagalan dari hasil kosong yang sah.
4. Data media sebenarnya dipindai dari direktori Bridge secara dinamis; tidak ditemukan mekanisme snapshot/cache persisten Gallery di Android. Persistensi file media berada di filesystem Bridge, bukan di state Gallery UI. Karena refresh error ditampilkan sebagai hasil kosong, pengguna tidak dapat membedakan media benar-benar tidak ada dengan Bridge yang gagal diakses.

Dampak:
- Gangguan Bridge sementara dapat terlihat seperti semua media hilang; state terakhir juga terhapus dari UI.
- Pengguna tidak mendapat tindakan retry/error yang jelas dan berisiko mengambil keputusan destruktif berdasarkan daftar kosong.
- Belum ada bukti bahwa file media terhapus oleh bug ini; masalah yang terkonfirmasi adalah kehilangan state tampilan dan kegagalan observabilitas.

Acceptance/remediasi:
1. Ubah fetch contract agar membedakan sukses-kosong dari kegagalan (Result/sealed state atau exception terstruktur); jangan mengembalikan empty tree untuk HTTP/network/parse failure.
2. Pertahankan snapshot terakhir saat refresh gagal dan tampilkan stale-data + error/retry indicator.
3. Tambahkan tes repository untuk HTTP non-200, timeout, JSON malformed, sukses tanpa media, dan sukses dengan media; assert error tidak menimpa cache terakhir.
4. Tambahkan UI test untuk loading, empty state valid, stale data/error, retry sukses, dan reopen Gallery setelah process restart.
5. Uji pada Android nyata bahwa file media masih tersedia setelah Bridge/app restart dan dapat dibuka/stream dari Gallery.

Status: **OPEN — source-level error-state/data-presentation defect**. Belum ada Android UI/device test.

### Rekonsiliasi batas bukti Gallery
- Source review mendukung bahwa Gallery dibangun ulang dari file Bridge saat refresh; bukan bukti persistence/restart di perangkat.
- Tidak ditemukan local durable Gallery index/cache Android dalam jalur yang diperiksa.
- Fase 0 tetap IN PROGRESS / NOT ACCEPTED; temuan ini tidak dihitung sebagai pekerjaan selesai.


## 92. Audit media path resolution dan session deletion — 2026-12-08

### AUD-131 — P1: Media resolver tidak mengunci canonical target terhadap symbolic-link traversal

Baseline: `main`, `android/app/src/main/assets/studio-bridge.js`, source review only.

Bukti:
1. `resolveSafeMediaPath(relPath)` menghapus leading slash, menolak string yang mengandung `.`, lalu membentuk kandidat dengan `path.resolve(base, decoded)` untuk `CONTENT_STUDIO_DIR` dan `HOME_DIR`.
2. Resolver hanya memastikan hasil resolusi leksikal berada di bawah `baseResolved`. Ia kemudian menggunakan `fs.existsSync(full)` dan `fs.statSync(full).isFile()`; kedua operasi mengikuti symbolic link.
3. Resolver tidak memanggil `fs.realpathSync` pada base dan target, tidak membandingkan canonical target terhadap canonical allowed root, serta tidak membuka file dengan mekanisme yang mencegah symlink race.
4. `handleMediaStream()` dan jalur thumbnail menggunakan resolver tersebut. Stream handler tidak membatasi ekstensi hanya pada tipe media Gallery sebelum membuka file.

Dampak dan batas bukti:
- Jika pihak yang dapat menulis konten di dalam root yang dipindai dapat menanam symlink ke file di luar root, request Bridge yang terautentikasi dapat berpotensi membaca target symlink tersebut melalui endpoint media.
- Ini adalah path containment flaw pada source. Belum ada proof-of-concept, pengujian Android, atau verifikasi eksploitabilitas pada konfigurasi runtime aktual. Tingkat risiko bergantung pada siapa yang dapat menulis symlink dan siapa yang dapat memanggil Bridge.

Remediasi/acceptance:
1. Resolve canonical base dan canonical target; wajib menolak target yang realpath-nya tidak berada di bawah salah satu canonical root yang diizinkan.
2. Tolak symlink pada setiap komponen path atau gunakan file-open strategy yang aman terhadap symlink/TOCTOU sesuai platform.
3. Terapkan allowlist tipe file untuk Gallery stream; endpoint teks/dokumen harus memiliki kontrak terpisah dan otorisasi yang sesuai.
4. Tambahkan tes symlink langsung, symlink bertingkat, symlink target file sensitif di luar root, dangling symlink, path traversal encoded, dan perubahan symlink saat request.
5. Pastikan thumbnail dan stream menerapkan policy resolver identik.

Status: **OPEN — source-level security finding; exploitability not reproduced**.

### AUD-129 addendum — DELETE individual session leaves active child process

Endpoint `DELETE /sessions/:id` (sekitar handler line 3723) hanya menghapus file sesi dan membersihkan `active_session_id`. Tidak ada lookup/termination pada `activeChatProcs`. Proses chat yang dibuat pada map tersebut tetap memiliki callback `exit` yang dapat memanggil `saveSession(session)`, sehingga sesi individual yang dihapus saat chat berjalan dapat ditulis kembali. Ini memperluas AUD-129 dari workspace deletion ke explicit session deletion; tidak dibuat ID temuan terpisah.

Acceptance tambahan: DELETE session harus menandai sesi deleting, menolak request baru, menghentikan dan menunggu child process terkait, lalu menghapus sesi; callback terlambat tidak boleh menulis ulang. Tambahkan deterministic Node regression test untuk delete session ketika child masih berjalan, callback exit terlambat, dan delete session idle.

Tidak ada production patch atau runtime reproduction pada checkpoint ini. Fase 0 tetap IN PROGRESS / NOT ACCEPTED.


## 93. Review kandidat remediasi AUD-129/AUD-131 — 2026-12-08

Baseline pembanding: `main@5eb3c75c0e42ec3d232be77fcf9c1acf5fa75951`; kandidat: `phase-0/accelerated-closeout-2026-12-08@de5abed88bc0fe9256f8d60f6b6653a8dd05a884` (PR #15, OPEN/DRAFT). Compare GitHub: 57 ahead / 0 behind. Exact-head Engine Tests run `48026100203` SUCCESS. Ini bukti CI kandidat, bukan bukti runtime Android.

### Review AUD-131 — canonical media path candidate masih memiliki race window

Kandidat memindahkan resolver ke `media-path.js` dan menambahkan `realpathSync`, containment canonical, serta penolakan symlink komponen. Tes Node mencakup file normal, encoded traversal, malformed encoding, symlink file/direktori, internal symlink, dan delete resolver.

Residual dari source review: validasi filesystem tetap berupa rangkaian `lstatSync` / `realpathSync` / `statSync` yang terpisah dari operasi konsumsi file. Stream/thumbnail membuka file setelah resolver mengembalikan path; deletion juga melakukan pemeriksaan lalu `unlinkSync` pada path yang sama. Jika aktor yang dapat memodifikasi direktori dapat mengganti komponen path di antara validasi dan open/unlink, masih ada TOCTOU window. Belum ada deterministic race test atau proof-of-concept. Karena itu AUD-131 belum dapat ditutup; perlu strategi open berbasis file descriptor/no-follow atau mekanisme ekuivalen yang aman untuk platform, serta uji race yang relevan. Risiko bergantung pada model akses tulis filesystem aktual.

### Review AUD-129 — tombstone mencegah resurrection, termination belum ditunggu

Kandidat membuat tombstone durable di `SESSIONS_DIR/.deleted`, memblokir `saveSession` setelah delete, menghentikan proses chat yang tercatat, dan menguji late-save serta reload modul untuk simulasi Bridge restart. Tes juga memverifikasi workspace/session file terhapus dan active state dikosongkan.

Residual: `terminateChatSession()` memanggil `killChatProc(proc)` lalu langsung return; `killChatProc` mengirim SIGTERM dan menjadwalkan SIGKILL setelah 1,5 detik, tetapi tidak meng-await event exit. `deleteWorkspace()` kemudian melanjutkan unlink/rm workspace tanpa menunggu child benar-benar berhenti. Tombstone melindungi file sesi dari penulisan ulang, tetapi belum membuktikan tidak ada proses lama yang masih menulis aset/workspace atau memakai resource setelah operasi delete selesai. Tes saat ini tidak membuat child process aktif dan tidak membuktikan termination completion. AUD-129 tetap OPEN sampai deletion lifecycle menunggu exit/timeout terukur dan dites dengan child process nyata/fake yang deterministic.

Status kandidat: **PARTIAL — CI green, source-level residuals remain**. Tidak ada perubahan production pada `main`; tidak ada Android physical-device, FFmpeg/FFprobe, Gallery/MediaStore, atau full production E2E test. Fase 0 tetap IN PROGRESS / NOT ACCEPTED; Fase 1 belum diotorisasi; APK ditunda.


## 94. Remediasi AUD-129 — tunggu exit child process sebelum penghapusan — 2026-12-08

Branch: `phase-0/fix-session-process-termination-wait`; PR #16 (DRAFT, base `phase-0/accelerated-closeout-2026-12-08`); head `2aada60a76d08a62a9e588be75732d7a34f9dd0a`.

Perubahan source:
1. `killChatProc` menjadi asynchronous: kirim SIGTERM, tunggu event `exit` sampai 1,5 detik, eskalasi SIGKILL, lalu tunggu maksimal 1,5 detik lagi. Jika proses tidak exit, helper melempar error.
2. `terminateChatSession` menulis tombstone terlebih dahulu, menunggu child process berhenti, dan mempertahankan map entry bila penghentian gagal. Handler DELETE session menunggu helper ini.
3. `deleteWorkspace` menjadi async dan menunggu penghentian setiap chat yang terhubung sebelum unlink session dan menghapus workspace.
4. Pendaftaran proses baru menggunakan `trackChatProcess`; sesi yang sudah memiliki tombstone tidak boleh memulai writer baru.
5. Ditambahkan regression test untuk membuktikan DELETE session tetap pending sampai event exit dan file workspace tetap ada sampai child exit.

Validasi exact head `2aada60a76d08a62a9e588be75732d7a34f9dd0a`: Python compileall PASS; 49 Python unit tests PASS; `node --check` Bridge PASS; 15/15 Node tests PASS (termasuk 2 test lifecycle baru). Run Engine Tests `48033305636`: job Python/JavaScript SUCCESS; job Android Kotlin compile masih berjalan pada checkpoint dokumentasi ini. CI penuh belum boleh dinyatakan PASS sebelum job Kotlin selesai.

Batas penerimaan: tes memakai EventEmitter/fake child process dan membuktikan kontrak menunggu event exit; belum membuktikan proses OS Android nyata atau process-group descendant berhenti. Perlu uji perangkat/OS nyata. AUD-129 masih PARTIAL, bukan CLOSED. PR #16 belum merge. Fase 0 tetap IN PROGRESS / NOT ACCEPTED sampai acceptance lengkap.


### AUD-129 follow-up — disconnect shutdown registry race

Review setelah CI menemukan satu lifecycle edge: handler request/response `close` sebelumnya menghapus `activeChatProcs` segera setelah mengirim sinyal kill, sehingga DELETE yang datang sebelum event `exit` dapat kehilangan referensi untuk menunggu child. Perbaikan tambahan pada commit `7160bbde712845d7905189d0596228c5b527b12f`: registry dipertahankan sampai event exit/cleanup; guard tombstone dipasang tepat sebelum spawn, dan pendaftaran child tetap sinkron pada event-loop turn yang sama.

Exact-head Engine Tests run `48033620376` sedang berjalan pada saat catatan ini dibuat; job Python/JavaScript SUCCESS, job Android Kotlin compile masih IN_PROGRESS. Full CI belum dinyatakan lulus untuk head ini. Sebelumnya exact-head `2aada60` run `48033305636` telah SUCCESS penuh, termasuk Kotlin compile; perubahan disconnect guard memerlukan CI baru. AUD-129 tetap PARTIAL sampai CI head terbaru dan pengujian Android/OS nyata selesai.


## 95. Remediasi AUD-131 — descriptor-pinned media access — 2026-12-08

Branch: `phase-0/fix-session-process-termination-wait`; PR #16 (DRAFT, dependent on PR #15); exact head `22b501669ab57f317e205a8aff061a5c44887511`.

Perubahan:
1. `openContainedMediaFile()` membuka file menggunakan `O_NOFOLLOW`, memeriksa descriptor melalui `fstat`, lalu memeriksa canonical target aktual melalui `/proc/self/fd/<fd>` terhadap canonical allowed roots. Stream menggunakan descriptor yang sudah dibuka, bukan membuka ulang pathname.
2. Thumbnail video meneruskan descriptor ke FFmpeg melalui child fd 3 (`/proc/self/fd/3`), sehingga path yang berubah setelah validasi tidak mengalihkan input FFmpeg.
3. `unlinkContainedMediaFile()` membuka root dan setiap parent directory secara bertingkat dengan `O_DIRECTORY | O_NOFOLLOW`; operasi unlink dilakukan relatif ke descriptor parent yang dipin, bukan pathname parent yang dapat diganti.
4. Regression tests menguji descriptor tetap membaca inode yang telah dibuka setelah pathname diganti, menolak symlink parent, menghapus file pada parent aman, dan race parent swap setelah descriptor dibuka.
5. Perbaikan tambahan: retry FFmpeg dilindungi agar event error/close ganda tidak menjalankan retry paralel.

Exact-head Engine Tests run `48035093774` SUCCESS: Python compile + 49 unit tests PASS; Node syntax/authentication + 20 Node tests PASS; Android Kotlin compile PASS (tanpa APK packaging). Ini membuktikan test harness Linux dan compile Kotlin, bukan perilaku procfs/O_NOFOLLOW di Android nyata.

Batas penerimaan: belum diuji pada Android/Termux runtime aktual; kompatibilitas `/proc/self/fd`, descriptor inheritance FFmpeg, dan filesystem behavior perlu device test. Stream masih perlu policy allowlist ekstensi yang disepakati berdasarkan konsumen API; tidak mengklaim audit media keseluruhan selesai. AUD-131 **PARTIAL**, PR #16 belum merge, Fase 0 tetap IN PROGRESS / NOT ACCEPTED.

## 96. Remediasi AUD-130 — Gallery stale state dan retry — 2026-12-08

Branch: `phase-0/fix-gallery-stale-state`; PR #17 DRAFT, base `phase-0/fix-session-process-termination-wait` (bergantung pada PR #16); latest head `3c384cd09ee9c9c3024b614ca2a7b47a8ba7896e`.

Rekonsiliasi source menemukan bahwa pada baseline terkini `fetchGalleryTree()` sudah melempar IOException pada HTTP/non-200/parse failure dan `StudioRepository.refreshGallery()` hanya mempublikasikan tree setelah fetch sukses. Dengan demikian snapshot terakhir sebenarnya tetap dipertahankan; celah tersisa di UI Gallery yang membungkus refresh dengan `runCatching` tanpa menampilkan error/retry, sehingga pengguna mengira Gallery kosong.

Perubahan PR #17:
1. Mengganti silent `runCatching` dengan state loading/error yang terlihat.
2. Menambahkan tindakan Coba lagi.
3. Mempertahankan daftar terakhir saat refresh gagal; error ditampilkan bersama stale data.
4. Empty state hanya muncul setelah refresh sukses/idle, bukan saat loading atau error tanpa data.

Exact-head PR #17 Engine Tests run `48035586203`: Python job SUCCESS; Android Kotlin compile masih berjalan pada checkpoint ini. Run sebelumnya `48035453232` juga Python SUCCESS dan Kotlin compile IN_PROGRESS. Belum menyatakan CI penuh PASS sampai job Kotlin pada exact head `3c384cd` selesai. Belum ada Compose UI test atau Android device/restart test; AUD-130 **PARTIAL**. Fase 0 tetap IN PROGRESS / NOT ACCEPTED.


## 97. AUD-130 exact-head CI completion — 2026-12-08

PR #17 head `3c384cd09ee9c9c3024b614ca2a7b47a8ba7896e`; Engine Tests push run `48035574504` and pull_request run `48035586203` completed SUCCESS. Python unit/syntax checks PASS; Bridge Node tests PASS; Android Kotlin compile PASS (no APK packaging). AUD-130 UI retry/stale-state patch passes compile/CI. It remains PARTIAL until Compose UI behavior and Gallery after Bridge/app restart are tested on Android device. PR #17 DRAFT, base PR #16 branch, not merged.

## 98. Remediasi AUD-125 — ZIP Slip bootstrap extraction — 2026-12-08

Branch `phase-0/fix-bootstrap-zip-slip`; PR #18 DRAFT, base PR #17 branch; exact head `9ef62ecd19f5ea61f52ef5cf9a485e790ae8b624`.

Perubahan: setiap ZIP entry divalidasi sebelum ditulis; menolak absolute/drive-prefixed paths, backslash, NUL, empty/dot/traversal segments; canonical target harus berada di dalam canonical extraction root; destination diperiksa kembali setelah pembuatan parent directory. Ditambahkan JUnit test untuk path normal, traversal, absolute/ambiguous paths, dan symlink parent escape. Workflow Engine Tests diperluas menjalankan ` :app:testDebugUnitTest` setelah compile.

Validasi exact-head run `48036202375` SUCCESS: Python job PASS, Android Kotlin compile PASS, Android JVM unit tests PASS (`BUILD SUCCESSFUL` pada `:app:testDebugUnitTest`). Percobaan awal gagal akibat escape karakter Kotlin yang salah; failure dicatat, diperbaiki, dan exact-head berikutnya lulus. AUD-125 source-level path traversal gate PARTIAL sampai ekstraksi pada perangkat dan ukuran/rasio dekompresi archive juga diuji. Verifikasi signature/integrity ZIP adalah acceptance terpisah. PR #18 belum merge.

## 99. Remediasi AUD-126 — serialisasi startup/shutdown Bridge — 2026-12-08

Branch `phase-0/fix-bridge-startup-race`; PR #19 DRAFT, base PR #18 branch; latest head `2ab027bd684e7865d64d344863d5b9fb2b172670`.

Perubahan source: satu lifecycle lock membungkus health-check → cleanup → spawn → readiness; shutdown memakai lock yang sama sehingga concurrent ensure tidak dapat spawn Bridge kedua. Shutdown kini menunggu exit secara bounded (250 ms graceful, lalu SIGKILL dan maksimal 1,5 s polling) dan mempertahankan process ownership/fail-closed jika proses lama belum berhenti. Polling exit dipakai agar kompatibel dengan minSdk 24 tanpa mengandalkan Process.waitFor(timeout) API yang berpotensi lebih baru.

Regression test JUnit membuktikan operasi lifecycle yang menggunakan lock sama terserialisasi. Exact-head run `48036595208`: Python PASS, Android Kotlin compile/unit test masih berjalan saat update. AUD-126 PARTIAL sampai exact-head CI dan stress/process-count verification Android nyata. PR #19 belum merge.

Fase 0 tetap IN PROGRESS / NOT ACCEPTED. PR #16/#17/#18/#19 adalah kandidat bertingkat dan belum ada yang digabung ke main; jangan menganggap code berada di main atau siap produksi.


## 100. AUD-126 exact-head CI completion and watchdog generation guard — 2026-12-08

PR #19 latest validated head `3efc938fd16ae1db3291e4515a690ae3cf342f78`; Engine Tests run `48036906662` SUCCESS. Python/Node checks PASS; Android Kotlin compile PASS; `:app:testDebugUnitTest` PASS (Gradle BUILD SUCCESSFUL). Changes serialize health-check/cleanup/spawn/readiness and shutdown under one lifecycle lock; shutdown waits boundedly for process exit and blocks new spawn if old process remains alive. A process generation + identity guard prevents stale watchdog exit callbacks or intentional shutdowns from restarting/overwriting a newer Bridge owner. Unit tests cover lock serialization and stale/intentional watchdog exit decisions.

AUD-126 is **PARTIAL**: deterministic JVM tests and CI pass, but concurrent calls/process count, port contention, start-vs-stop and stale watcher behavior have not been stress-tested on Android device/Termux runtime. PR #19 remains DRAFT/unmerged.

## 101. Remediasi AUD-122 — fail-closed multimodal attachment contract — 2026-12-08

Branch `phase-0/fix-multimodal-attachment-contract`; PR #20 DRAFT, base PR #19 branch; exact head `b5b0598cf426c43e377eef3c3ba327406eae39b2`.

Perubahan:
1. `encode_attachment()` tidak lagi mengembalikan `None` atau record kosong saat file hilang, kosong, format tidak didukung, file tidak dapat dibaca, FFmpeg/contact-sheet gagal, atau ukuran tetap di atas limit. Kondisi tersebut menghasilkan `HubError` eksplisit sehingga user tidak menerima jawaban seolah lampiran dianalisis.
2. Gambar di-resize sebelum batas payload 6 MiB diterapkan; batas upload 25 MiB diperiksa lagi di engine.
3. Video gagal secara eksplisit jika FFmpeg tidak tersedia/gagal membuat contact sheet.
4. Nama temporary resize/contact-sheet dibuat unik untuk menghindari collision dua lampiran dengan basename sama.
5. Kandidat provider CLI dilewati ketika ada attachment karena jalur CLI tidak menerima konten multimodal. Bila tidak ada provider yang dapat menganalisis, giliran AI berakhir dengan error eksplisit, bukan jawaban teks palsu.
6. Regression tests mencakup file hilang, format PDF yang belum didukung, FFmpeg tidak tersedia, resize sebelum limit, ukuran masih berlebih, kegagalan salah satu dari beberapa lampiran, dan CLI fallback tidak dipanggil.

Exact-head Engine Tests run `48037211867`: Python 56 tests PASS; Node 20 tests PASS; Android Kotlin compile masih berjalan pada checkpoint ini. Belum ada klaim provider live/Android upload E2E. AUD-122 **PARTIAL** sampai exact-head CI penuh, provider multimodal live, dan alur Android upload→AI→hasil diverifikasi. PR #20 belum merge.

Fase 0 tetap IN PROGRESS / NOT ACCEPTED; tidak dinaikkan dari test suite yang hanya mencakup subset temuan.


### AUD-122 exact-head CI completion

PR #20 exact head `b5b0598cf426c43e377eef3c3ba327406eae39b2`; Engine Tests push run `48037211867` and pull_request run `48037249394` completed SUCCESS. Python 56 tests PASS, Node 20 tests PASS, Android Kotlin compile PASS. This validates fail-closed attachment handling and regression coverage in CI only; live multimodal provider calls and Android upload→AI→result E2E remain outstanding. AUD-122 PARTIAL, PR #20 DRAFT/unmerged.

## 102. Remediasi AUD-124 — proteksi workspace selama render aktif — 2026-12-08

Branch `phase-0/fix-render-delete-race`; PR #21 DRAFT, base PR #20 branch; latest head `13f38915ed2ebecd5188cc1765a3fedfd6467854`.

Perubahan:
1. `deleteWorkspace()` menolak penghapusan dengan error code `RENDER_IN_PROGRESS` sebelum mengubah history, sesi, atau file jika render job workspace berstatus running. Kedua endpoint DELETE mengubah kondisi ini menjadi HTTP 409 Conflict.
2. Selama delete menunggu penghentian sesi chat, nama workspace dimasukkan ke `deletingWorkspaces`. Permintaan render baru, create workspace dengan nama sama, dan delete kedua ditolak sampai operasi delete selesai; `finally` membersihkan lock.
3. Endpoint render menolak render kedua pada workspace yang sama dengan HTTP 409.
4. Regression tests memeriksa active render, status done/error/absent, dan workspace yang sedang dalam proses delete.

Exact-head CI `13f3891` sedang berjalan pada checkpoint ini. Belum ada bukti runtime FFmpeg/Android race. AUD-124 PARTIAL sampai CI dan race tests dengan child FFmpeg nyata/fake yang dikendalikan selesai. AUD-123 render durability/cancellation/recovery tetap OPEN dan terpisah. PR #21 belum merge.

Fase 0 tetap IN PROGRESS / NOT ACCEPTED.


### AUD-124 exact-head CI completion — 2026-12-08

PR #21 exact head `8860f725bab5c367dab760912382c16c585403c4`; Engine Tests run `48038083517` SUCCESS. Python 56 tests PASS; Node 24 tests PASS; Android Kotlin compile PASS; Android JVM `:app:testDebugUnitTest` PASS. The additional lifecycle test holds a fake chat child process open during workspace deletion and verifies that render/create attempts are rejected while the deletion lock is held; after child exit and deletion completion, the lock is released. AUD-124 candidate CI gate is green. It remains PARTIAL until real FFmpeg process races, Android runtime and workspace recreate behavior are validated on device. PR #21 DRAFT/unmerged. AUD-123 render job durability/cancellation/output validation remains OPEN.


### AUD-123 — Render job durability, cancellation and validated publication (PR #22)

- Render jobs now have atomic JSON manifests with fsync/rename, a constrained field allowlist and restart recovery. A running job recovered after Bridge restart is marked `interrupted`, not silently shown as idle. Abandoned manifest temp files are cleaned.
- FFmpeg/FFprobe child processes are tracked; render cancellation is exposed through Bridge and Android UI. Process identity (PID + start-time) is persisted for guarded orphan cleanup. Final output is produced in a temporary location, checked with FFprobe for video/audio streams, positive dimensions and duration, and only then atomically published. Interrupted partial output is reconciled and prior output metadata restored.
- PR #22 exact head `0ab62fe`; Engine Tests run `48040972742` SUCCESS, including Python/Node, JS syntax/auth contract, Kotlin compile and Android JVM unit tests.
- AUD-123 remains PARTIAL: real Android FFmpeg/FFprobe behavior, process group cancellation under load, force-stop/restart recovery, MediaStore/Gallery publication and end-to-end output playback are not device-verified.

### AUD-128 — Quota ledger and provider routing fail-closed (PR #23)

- Corrupt/truncated ledger state is rejected rather than reset to zero; writes use unique temp files, fsync and atomic replace; persistence errors propagate.
- Provider quota status accepts only explicit healthy/warning states. Unknown/error/missing status and quota lookup exceptions fail closed, including the final fallback candidate. Retry-After HTTP-date and relative duration behavior have regression coverage.
- PR #23 exact head `ec1aaef`; Engine Tests run `48042092754` SUCCESS: 76 Python tests, 37 Node tests, JS syntax/auth contract, Kotlin compile and Android JVM unit tests.
- AUD-128 remains PARTIAL until live provider headers, real exhaustion/fallback, network failure and free-tier behavior are verified against supported provider environments. Unit tests establish deterministic policy only.

### AUD-131 — Close Gallery stream path-reopen TOCTOU (PR #24)

- Found that `handleMediaStream` obtained a validated pinned FD but passed both the path and FD to `createReadStream`, allowing the path to be reopened. Image thumbnail handling also closed its validated FD and reopened the path.
- Streaming now consumes the already-open descriptor only; image thumbnail streaming reuses the same descriptor. Byte-range parser corrected and regression test swaps the pathname to an outside symlink at stream creation, then asserts the response still contains bytes from the pinned trusted inode and outside file remains unchanged.
- PR #24 exact head `263a513`; Engine Tests run `48042494355`: 76 Python PASS, 37 Node PASS, JavaScript syntax PASS; Android Kotlin compile/JVM unit tests were IN_PROGRESS at this update.
- AUD-131 remains PARTIAL until the exact-head Android job completes, all media access/deletion call sites are re-reviewed, and Android runtime/MediaStore tests pass. Do not mark closed based only on this regression test.

Fase 0 remains **retired audit scorecard**. PR #22–#24 remain DRAFT/unmerged and stacked after #21. No APK packaging.


### AUD-131 exact-head CI completion — 2026-12-08

PR #24 exact head `263a5137245be83c50f6fb11991225116a06d024`; Engine Tests run `48042494355` SUCCESS. Python 76 PASS, Node 37 PASS (including deterministic pinned-FD/path-swap byte-range regression), Bridge JavaScript syntax/auth contract PASS, Android Kotlin compile PASS, Android JVM unit tests PASS. This confirms the code/test/compile gate for the stacked candidate. AUD-131 remains PARTIAL pending Android device/MediaStore runtime acceptance and final review of all media file access/deletion call sites. PR #24 remains DRAFT/unmerged.


### AUD-130 — Gallery scan fail-closed (PR #25)

- Bridge previously swallowed `readdirSync`/file stat failures in workspace and library scans, potentially returning a partial or empty tree with HTTP 200. That prevented Android from distinguishing a real empty Gallery from storage/permission failure.
- Gallery enumeration now tolerates only `ENOENT` for paths removed concurrently; permission/I/O/other scan errors propagate. Project metadata I/O errors also propagate (malformed JSON still falls back to the directory title). Gallery index catches scan errors and returns HTTP 503 `GALLERY_SCAN_FAILED`.
- Added deterministic tests for EACCES propagation, genuinely missing optional library paths, and HTTP 503 response.
- PR #25 exact head `908ac6c66da554a344e0a9df79283b90148ba796`; Engine Tests run `48043556688` SUCCESS: Python 76, Node 40, JS syntax/auth contract, Android Kotlin compile and Android JVM unit tests PASS.
- AUD-130 remains PARTIAL pending UI/Compose behavior, Android Gallery/MediaStore refresh after create/delete/render, offline/reconnect, and restart tests on physical devices. PR #25 DRAFT/unmerged.


### AUD-53 / AUD-54 — session history persistence and process lifecycle (PR #27 + #26)

- PR #27 replaces direct session JSON writes with unique exclusive temp files, file fsync and atomic rename; rechecks tombstones before publish; rejects unsafe IDs; and cleans temp files on failure. `appendSessionMessage()` rolls back in-memory state if persistence fails.
- Chat user messages are persisted before the AI process is spawned. If persistence fails, the endpoint returns HTTP 503 `SESSION_PERSIST_FAILED` and no AI stream is started. Assistant completion is emitted as `done` only after history is saved; a save failure emits an error and preserves generated text as explicitly unsaved. Session creation/health/chat route persistence failures are caught and returned.
- PR #27 exact head `969ad53545b13e91123c01c1a6bcb7b0b67f4999`; Engine Tests run `48045049383` SUCCESS: Python 76, Node 45, JS syntax/auth contract, Kotlin compile and Android JVM tests PASS. Node tests include rename failure preserving prior history, disk-full rollback and chat handler returning 503 without entering AI streaming.
- PR #26 exact head `72b3a4a41a5ccdf993b0c9a875238269cfff7889`; Engine Tests run `48044117689` SUCCESS: Python 76, Node 41, JS syntax/auth contract, Kotlin compile and JVM tests PASS. A real spawned descendant process receives SIGTERM through the detached process group on cancellation.
- AUD-53 and AUD-54 candidate code/test gates are substantially remediated but remain PARTIAL until Android storage failure UX, app process death/restart, and real Termux process-group behavior are verified on device. PRs #26/#27 DRAFT/unmerged.

### AUD-100 / AUD-116 — provider capability evidence and live free catalogue (PR #28)

- PR #28 changes are pending CI at this checkpoint. Gemini `generateContent` is no longer treated as proof of image/tool support; stale capability booleans are stripped for Gemini/Groq/Cerebras and old OpenRouter caches. OpenRouter modality and tools/reasoning flags are derived only from model API `architecture.modality` and `supported_parameters`; synthetic `openrouter/free` router is text-only/unknown-capability.
- Live OpenRouter catalogue refresh now uses the same predicate as provider verification: model ID must end in `:free` and both prompt and completion prices must be zero. Dynamic capability data is derived from the same evidence.
- PR #28 exact head `ea685701da46c1ab2c90e9a1cdcac8ef4a481f23`; Engine Tests run pending. This policy is deliberately conservative and may hide some capabilities until verified; no live provider call is claimed.


# Phase 0 integration addendum — 2026-12-08 (post PR #37)

## Integrated baseline
PR #30–#37 are merged to main. The cumulative source changes cover descriptor-pinned media access, lifecycle/session persistence, Gallery error/recovery, ZIP/path validation, render durability/cancellation/FFprobe QA, quota/provider evidence, project metadata fail-closed behavior, chat history atomic writes, bootstrap ZIP/SYMLINKS validation, renderer/media path confinement and download hardening, provider credential transport/config persistence, free-tier model selection and Android cleartext policy, and bootstrap symlink target confinement. Do not reopen their old remediation branches or reapply the same patches.

## Regression evidence
The post-merge Engine Tests run 48111163763 on main merge commit 07f8fc71a784058044f9cd818ef11f1e8db77848 completed SUCCESS: Python 148/148, Node 64/64, bootstrap downloader shell syntax, Android Kotlin compile, Android JVM unit tests, and Android instrumentation-source compile passed. No APK packaging occurred. Later main commits in this checkpoint only update repository documentation.

## PR and branch consolidation
- PR #30–#37 merged. No open PRs remain.
- PR #11 closed as superseded by the clean-mainline QA lane in PR #33.
- PR #1/#2 closed as quarantined; their diverged unique changes were not merged wholesale. Other historical PRs were closed as superseded after selected tested changes were integrated.
- Repository currently has 45 branch refs (main + docs roadmap + 43 other historical refs). Compared the 43 non-main/non-roadmap refs against main: most remediation/audit branches are diverged, some with 100–287 unique commits and 57–251 commits behind; a few are behind-only. None is a safe wholesale merge candidate.
- Remote refs have not been deleted. The available GitHub connector cannot delete branch refs; do not claim cleanup complete or invent deletion. README.md and docs/BRANCH-GUIDE.md identify main as the only product baseline and describe the retained refs as archived/quarantined.

## Phase 0 status — NOT ACCEPTED
The roadmap's retired historical audit metric is the weighted audit-document score, not application readiness. Automated CI and source fixes do not establish real-device acceptance. Still open:
1. Run PR #33's manual Firebase Test Lab physical ARM64 device lane, or documented local USB acceptance. Required repo secret FIREBASE_SERVICE_ACCOUNT_JSON and variable FIREBASE_PROJECT_ID must be configured by the owner; never send credentials in chat.
2. Install the actual bundled Termux ARM64 archive and validate its real SYMLINKS.txt manifest, path/link targets, package manager configuration, and runtime startup on device.
3. Verify loopback Bridge connectivity under Android's network security policy on device.
4. Run real FFmpeg encode and FFprobe stream inspection on device, preserving exit status, output size, codec, dimensions and duration.
5. Execute full UI-driven project → live AI/provider → scenes/assets → render → validated output → Gallery workflow, including failure cases and persistence.
6. Verify Gallery/MediaStore refresh, retry, delete, playback, and last-known-good behavior.
7. Force-stop/restart app and Bridge; verify sessions, metadata, render output and Gallery recovery.
8. Verify at least one genuinely zero-cost provider live, including actual response, prompt/completion pricing, quota and fallback behavior.
9. After device/provider runs, rerun regressions on the final main code SHA and attach all logs/results.

The physical-device workflow is already implemented and compiles in normal CI; it has not been dispatched. APK creation inside that explicitly dispatched test is only QA input, not release packaging. Phase 1 remains NOT STARTED and unauthorized.


## 103. Rekonsiliasi cakupan acceptance perangkat — 2026-12-09

### Baseline dan regresi terverifikasi
- GitHub branch `main` saat pemeriksaan: `18a4e8b375fc4c8ecd9807ec8739ad792e2027e1`.
- Perbandingan `07f8fc71a784058044f9cd818ef11f1e8db77848..18a4e8b375fc4c8ecd9807ec8739ad792e2027e1`: 13 commit di depan, 0 di belakang; seluruh perubahan hanya `PROJECT_MEMORY.md`, `README.md`, `SESSION_HANDOFF.md`, dan `docs/BRANCH-GUIDE.md`. Baseline kode tetap sama dengan SHA yang telah diuji.
- Engine Tests run `48111163763` diperiksa ulang: kedua job SUCCESS. Python syntax/unit tests; Node syntax/auth tests; bootstrap shell syntax; Kotlin compile, Android JVM tests, dan instrumentation-source compile semuanya lulus. Ini bukan hasil uji perangkat.
- Inventaris GitHub saat pemeriksaan: 46 branch refs, 0 PR terbuka, 0 issue terbuka. Branch `phase-0/device-acceptance-metadata-20261209` dibandingkan dengan main berstatus identical (0 ahead/0 behind, tanpa file berbeda); belum ada perubahan kode baru yang perlu diintegrasikan dari branch tersebut.

### Cakupan aktual instrumentation perangkat yang ada
Sumber yang diperiksa:
- `android/app/src/androidTest/java/com/contentstudio/app/runtime/DeviceAcceptanceTest.kt`
- `android/app/src/main/java/com/contentstudio/app/runtime/StudioRepository.kt`
- `android/app/src/main/java/com/contentstudio/app/runtime/StudioApiClient.kt`
- `android/app/src/main/java/com/contentstudio/app/ui/screens/gallery/GalleryScreen.kt`
- `android/app/src/main/assets/studio-bridge.js`

Temuan cakupan (bukan klaim runtime):
1. `test00_cleartextPolicyAllowsOnlyLocalBridgeLoopback` memeriksa kebijakan cleartext loopback dan penolakan host eksternal.
2. `test01_bootstrap_ffmpeg_render_and_publish_to_gallery` menunggu bootstrap/Bridge, menjalankan FFmpeg sintetis dan FFprobe, lalu membuat `project.json` dan file output langsung pada workspace. Ia memeriksa bahwa indeks Gallery Bridge mengembalikan file itu.
3. `test02_gallery_and_rendered_file_survive_app_process_restart` memeriksa PID proses aplikasi berubah dan file/indeks Gallery tetap tersedia. Tes ini tidak merekam atau membandingkan PID Bridge; karena itu belum membuktikan restart Bridge secara independen.
4. Jalur ini tidak mengirim prompt melalui UI/chat ke provider, tidak membuat scene/assets melalui alur produk, dan tidak memulai render lewat UI atau render-job API. File uji ditulis langsung ke workspace; ini adalah smoke test runtime/media, bukan E2E produksi.
5. Gallery Android yang diperiksa memuat data melalui `StudioRepository.refreshGallery()` → Bridge `/api/gallery/tree`, dengan indeks file workspace. Pada file Gallery/repository/API yang diperiksa tidak ditemukan pemanggilan Android `MediaStore` atau `ContentResolver`. Jika persyaratan produk juga mencakup tampil di Gallery sistem Android, itu masih harus ditentukan dan diuji terpisah; jangan menyamakan Gallery internal dengan MediaStore.
6. Tes belum memverifikasi pemutaran/range stream, penghapusan media dari UI, refresh/retry setelah kegagalan, atau pemulihan last-known-good melalui interaksi pengguna.

### Gerbang yang belum memiliki bukti
- Workflow `.github/workflows/android-device-acceptance.yml` bersifat manual. Ia membutuhkan secret `FIREBASE_SERVICE_ACCOUNT_JSON` dan variable `FIREBASE_PROJECT_ID`, atau perangkat ARM64 melalui USB.
- Tidak ada run Firebase/USB yang dapat diperiksa pada sesi ini. Koneksi GitHub yang tersedia tidak menyediakan operasi dispatch workflow; tidak ada klaim bahwa tes fisik telah dijalankan.
- Tidak ada respons provider live, bukti harga input/output nol untuk model yang benar-benar dipanggil, kuota aktual, atau fallback live.
- Belum ada log E2E UI → provider → project/scenes/assets → render final tervalidasi → Gallery → restart.

### Keputusan status
- Tidak ada source-code defect baru yang direproduksi dalam pemeriksaan ini; tidak ada source code produk yang diubah dan tidak ada tes baru yang dijalankan.
- Jangan menaikkan angka retired historical audit metric. Itu skor deliverable audit, bukan kesiapan produk; Phase 0 tetap IN PROGRESS / NOT ACCEPTED.
- Tindakan berikutnya adalah menjalankan workflow perangkat pada perangkat ARM64 yang terhubung dan berkonfigurasi, memperluas bukti menjadi UI/provider/render/stream/delete/restart yang sesungguhnya, lalu memperbaiki hanya kegagalan yang teramati. Setelah itu ulangi regresi pada SHA final. Phase 1 belum dimulai.


## 104. Status penerimaan dan penghentian scorecard numerik — 2026-12-09

Atas arahan pemilik proyek, seluruh scorecard numerik progres fase, kelengkapan audit, dan kesiapan produk dihentikan. Angka historis tidak lagi menjadi status proyek, tidak boleh dihitung ulang, dan tidak boleh dipakai untuk menyiratkan kesiapan fitur.

**Status resmi:** Fase 0 IN PROGRESS / NOT ACCEPTED. Fase 1 belum diotorisasi. APK release/packaging ditunda.

### Acceptance gate yang masih terbuka

1. Menjalankan bundled Termux ARM64 dan memvalidasi manifest `SYMLINKS.txt` pada perangkat Android nyata.
2. Membuktikan Linux runtime, Bridge, dan akses loopback berjalan di Android.
3. Menjalankan FFmpeg encode dan FFprobe inspect pada perangkat; simpan exit code, ukuran, codec/stream, dimensi, dan durasi.
4. Menjalankan alur UI lengkap: project → provider AI → scenes/assets → render → validasi output → Gallery.
5. Memverifikasi Gallery/MediaStore, refresh/retry, playback/stream, delete, dan last-known-good state.
6. Force-stop/restart aplikasi dan Bridge; verifikasi chat, metadata project, render job/output, dan Gallery pulih dengan benar.
7. Membuktikan provider zero-cost secara live, termasuk respons, harga input/output nol untuk model yang digunakan, kuota, dan fallback aman.
8. Menjalankan regresi pada baseline final setelah remediasi source selesai.

### Batas bukti

- Source review dan CI tidak membuktikan runtime Android, FFmpeg/FFprobe nyata, provider live, MediaStore, atau alur E2E.
- Workflow perangkat `.github/workflows/android-device-acceptance.yml` bersifat manual dan memerlukan secret `FIREBASE_SERVICE_ACCOUNT_JSON` serta variable `FIREBASE_PROJECT_ID`, atau perangkat ARM64 melalui USB.
- Tidak ada physical-device/provider-live acceptance yang boleh dinyatakan lulus tanpa log dan artefak eksekusi yang dapat diperiksa.

## 105. Revalidasi kontrak CLI–Bridge dan jalur penghapusan proyek — 2026-12-09

### Baseline dan sumber yang diperiksa
Revalidasi dilakukan terhadap product baseline `main@fc1086410c3988772889bb0c13eb042eac4e78c0`. File SHA:
- `engine/studio_cli.py`: `910f76ab62612e48559d58b3b6d863ba165b8f1f`
- `android/app/src/main/assets/studio-bridge.js`: `f8f9527383aedad5c63fc646b4552f6ba7ba2720`
- `android/app/src/main/assets/bridge-auth.js`: `903348f7425eba9a39fc5394f748fa98f762f446`
- `engine/operator.py`: diperiksa pada baseline main yang sama.

Compare sebelumnya menunjukkan source tree main tetap identik dengan code-bearing CI SHA `07f8fc71a784058044f9cd818ef11f1e8db77848`; perubahan sesudah SHA tersebut bersifat dokumentasi. Karena itu temuan ini berada pada kode yang telah ada saat CI tersebut lulus, tetapi tidak tercakup oleh suite yang tersedia.

### P0-062 — masih OPEN: render CLI tidak memanggil route Bridge yang benar dan melaporkan sukses palsu
Bukti pada baseline saat ini:
- `engine/studio_cli.py:691-710`: `cmd_render_start()` mengirim `POST /render/{project}` (baris 695).
- `studio-bridge.js:4189-4190`: route start render yang tersedia adalah `POST /workspaces/{name}/render`. Route status dan cancel berada pada `GET /workspaces/{name}/render/status` dan `POST /workspaces/{name}/render/cancel`.
- Bila call gagal/tidak menghasilkan respons, `cmd_render_start()` hanya mengubah `project.stage = "render"`, lalu mengembalikan `{"status":"ok", ..}` (baris 705-710). Tidak ada job ID atau bukti job telah dibuat.

Pada baseline historis saat Section 105 ditulis, P0-062 belum tertutup. Remediasi berikutnya sudah diintegrasikan melalui PR #38 dan dibuktikan pada Section 106; status saat ini **CLOSED — SOURCE FIX + REGRESSION CI PASS**. Kriteria penutupan tetap: endpoint harus sama dengan route canonical, kegagalan harus menghasilkan error eksplisit, dan tes kontrak memastikan job ID/status valid sampai terminal state.

### AUD-132 — P1: CLI Bridge client tidak mengirim Bearer token; kegagalan auth disamarkan dan fallback dapat melewati guard Bridge
Bukti lintas file:
1. `bridge-auth.js` mengambil token dari `CONTENT_STUDIO_BRIDGE_TOKEN` lalu langsung menghapus variabel tersebut dari `process.env`. Semua request ke Bridge kemudian diwajibkan lolos `isBridgeRequestAuthorized()`, yang hanya menerima header `Authorization: Bearer <token>` (kecuali query token khusus untuk GET stream/thumb).
2. `studio-bridge.js:3329-3335` membangun `studioPythonEnv()` dari `getAntigravityEnv(false)` dan hanya menambah `CONTENTSTUDIO_ROOT` serta `PYTHONPATH`; token yang sudah dihapus tidak dipasang kembali.
3. `engine/operator.py:621-632` menjalankan `studio_cli.py` sebagai tool `run_studio_cli` dengan salinan `os.environ`.
4. `engine/studio_cli.py:63-74` membentuk header hanya `Content-Type`; tidak ada `Authorization`. Semua exception, termasuk HTTP 401, timeout, dan JSON error, ditelan menjadi `None`.

Dampak terkonfirmasi dari alur source:
- Pemanggilan CLI ke route Bridge yang dilindungi token tidak dapat mengautentikasi pada jalur eksekusi agent yang terlihat pada source.
- `cmd_project_delete()` di `studio_cli.py:261-271` menganggap respons `None` bukan penolakan Bridge, lalu menjalankan `shutil.rmtree(ws_dir, ignore_errors=True)` dan mengembalikan status sukses. Ini melewati `deleteWorkspace()` Bridge (`studio-bridge.js:1680-1682`), yang memanggil `assertWorkspaceNotRendering()` sebelum menghapus; guard HTTP DELETE ada pada baris 4177-4185. Jadi kegagalan autentikasi/transport dapat mengubah operasi yang seharusnya ditolak menjadi penghapusan filesystem lokal.
- Temuan ini berbeda dari AUD-124: AUD-124 melindungi endpoint Bridge; AUD-132 adalah jalur CLI yang dapat menghindari endpoint/guard tersebut ketika responsnya `None`.

### Cakupan tes
Daftar `tests/` pada main mencakup test Bridge auth, render lifecycle/delete-race, render job store, dan render output confinement. Tidak ditemukan test khusus `studio_cli.call_bridge`, `cmd_project_delete`, atau kontrak route `cmd_render_start`. Test Bridge auth yang ada tidak membuktikan bahwa Master CLI mengirim Bearer token atau gagal secara fail-closed.

### Klasifikasi, kriteria penerimaan, dan batas bukti
- P0-062: **CLOSED di PR #38** — route render canonical dan job ID wajib diverifikasi; lihat Section 106.
- AUD-132: **CLOSED di PR #38** — delegated token melalui fd 3, error dipertahankan, delete fail-closed tanpa local fallback; lihat Section 106.
- Kriteria AUD-132:
  1. Tetapkan kontrak autentikasi internal yang aman untuk child CLI (token tidak boleh dikembalikan ke argv, log, atau source; gunakan mekanisme IPC/STDIN/env khusus dengan lifecycle dan akses terbatas).
  2. Jangan mengubah kegagalan HTTP/auth/timeout menjadi `None` yang ambigu; pertahankan kode/status error agar caller wajib fail-closed.
  3. Hapus fallback delete/render yang dapat melaporkan sukses tanpa konfirmasi Bridge. Penghapusan workspace harus melalui satu lifecycle/guard yang sama.
  4. Tambahkan tes: CLI mengirim autentikasi yang benar; 401/timeout menghasilkan error; delete saat render aktif tidak menghapus workspace; render CLI memakai route canonical dan hanya sukses bila job ID valid.
- Batas bukti pada saat snapshot historis Section 105: static source finding; request HTTP runtime belum dilakukan. Status tersebut **superseded** oleh PR #38 dan bukti exact-head/post-merge CI di Section 106. Penutupan hanya berlaku pada source + regression tests, bukan runtime Android.



## 106. Remediasi Master CLI ↔ Bridge untuk render dan penghapusan workspace — 2026-12-09

### Temuan yang ditangani
Berdasarkan P0-062 dan AUD-132 pada Section 105, PR #38 dibuat dari `main`, diuji, ditinjau, lalu di-merge.

### Perubahan yang masuk baseline
- `engine/studio_cli.py` sekarang mengambil token Bridge yang didelegasikan, menghapus token dari environment segera saat startup, dan mengirim `Authorization: Bearer` pada request Bridge.
- `engine/operator.py` membaca token satu kali dari inherited fd 3 lalu hanya meneruskannya kepada child Master CLI. Import `subprocess` yang hilang juga ditambahkan; sebelumnya `run_studio_cli` akan menghasilkan AttributeError ketika mencoba menjalankan `subprocess.run`.
- `studio-bridge.js` menyediakan fd 3 khusus untuk proses Agent Hub dan mengirim token melalui pipe tersebut, bukan argv atau stdin.
- Render CLI menggunakan route canonical `POST /workspaces/{name}/render`; hasil hanya sukses jika Bridge mengembalikan `status=ok` dan `job_id` non-kosong. Fallback yang hanya mengubah `project.stage` lalu mengklaim render berhasil dihapus.
- Penghapusan workspace sekarang mewajibkan respons Bridge yang mengonfirmasi nama workspace persis. Fallback `shutil.rmtree` lokal yang dapat melewati render/deletion guard dihapus.
- Error Bridge terstruktur untuk pembuatan Channel dan penerapan Template tidak lagi ditutupi oleh fallback lokal.

### Regression tests dan hasil
PR #38: https://github.com/vinzhy80/Ghjs/pull/38
- PR head `55241452445491763b14eaa36dc3a2e5317cc115`.
- Engine Tests run `48193331957`: **SUCCESS** pada exact PR head.
- Python deterministic tests: **162 passed**.
- Node tests: **65 passed, 0 failed**; bridge JavaScript syntax/auth contract lulus.
- Bootstrap shell syntax lulus.
- Android `:app:compileDebugKotlin`, `:app:testDebugUnitTest`, dan `:app:compileDebugAndroidTestKotlin` lulus.
- Main merge commit: `5645e6738033d477a4f34b0087f51b720ed32945`.
- Post-merge Engine Tests run `48193637696` pada exact main merge commit `5645e6738033d477a4f34b0087f51b720ed32945`: **SUCCESS**. Job Python dan Android selesai sukses; Python/Node/shell checks, Kotlin compile, Android JVM tests, dan instrumentation-source compile seluruhnya lulus.

### Batas bukti dan status
- P0-062 dan AUD-132: **SOURCE FIX + REGRESSION CI PASS** pada exact PR head dan exact post-merge main SHA. Keduanya dapat ditutup sebagai temuan source-level; batas runtime tetap dicatat: tidak ada request HTTP pada Android nyata, uji delete-vs-real-render race, atau full UI→render E2E dalam batch ini.
- Tidak ada uji perangkat Android nyata, full UI→provider→render E2E, provider zero-cost live, atau Gallery/restart E2E yang dijalankan pada batch ini.
- Tidak ada release APK yang dibangun.
- Phase 0 tetap **IN PROGRESS / NOT ACCEPTED**. Jangan mengubahnya menjadi selesai atau menaikkan readiness hanya berdasarkan batch ini.


- **Acceptance boundary:** penutupan source/code-test untuk P0-062/AUD-132 tidak sama dengan acceptance runtime Android. Phase 0 keseluruhan tetap IN PROGRESS / NOT ACCEPTED; perangkat fisik, provider live, dan E2E produk masih blocker.


## 107. Perbaikan alur lampiran chat dan retry — 2026-12-09

### Temuan source-level
Pada `ChatScreen.kt`, pemilih dokumen menggunakan `arrayOf("*/*")`, padahal endpoint Bridge `POST /api/upload-attachment` hanya menerima gambar/video tertentu dengan batas 25 MiB. Jika upload gagal, UI menggunakan fallback `copyUriToAttachmentCache()` atau bahkan nama file tampilan, lalu memasukkannya ke antrean `pendingAttachments`. Referensi cache privat Android/nama file bukan path yang disimpan Bridge pada workspace Termux; akibatnya pengguna dapat melihat chip lampiran padahal file tidak tersedia pada proses Agent/Bridge.

Temuan terkait pada `ChatController.retryLastFailed()`: prompt yang gagal disimpan, tetapi attachment path tidak disimpan untuk retry. Tombol retry mengirim ulang teks saja. Jika respons parsial sudah terbentuk sebelum error, retry juga sebelumnya tidak selalu menghapus seluruh turn gagal.

### Perbaikan masuk main
PR #39 di-merge melalui commit `966e5c53ae89485b41181cccefc255a1bcf24c87`.
- Pemilih chat kini hanya menawarkan MIME image/video yang sejalan dengan allowlist Bridge.
- UI hanya mengantrekan path non-empty yang benar-benar dikembalikan Bridge. Fallback ke cache privat/nama file dihapus.
- Kegagalan upload ditampilkan di dekat composer; tidak lagi disamarkan sebagai attachment berhasil.
- Batas 25 MiB dipusatkan di `HubAttachmentContract` dan dipakai uploader.
- `ChatController` menyimpan attachment paths per sesi untuk permintaan gagal; retry memulihkan payload yang sama, membersihkan turn user/assistant gagal beserta teks parsial, lalu mengirim ulang. State dibawa ketika local session ID dimigrasi dan dibersihkan saat sukses atau sesi dihapus.
- Tes JVM `HubAttachmentContractTest` memeriksa null/blank upload ditolak, hanya Bridge path diterima, tipe MIME, dan ukuran maksimum.

### Validasi
- PR #39 exact head: `8faaa068b41435902b8141f97556bc9f826a1190`.
- Engine Tests push run `48197374983`: **SUCCESS** pada exact PR head.
- Python: 162 tests passed.
- Node: 65 passed, 0 failed.
- Bootstrap shell syntax, Bridge JavaScript syntax/auth contract lulus.
- Android `:app:compileDebugKotlin`, `:app:testDebugUnitTest` (termasuk `HubAttachmentContractTest`), dan `:app:compileDebugAndroidTestKotlin` lulus.
- Main squash commit: `966e5c53ae89485b41181cccefc255a1bcf24c87`. Post-merge Engine Tests run `48197810976` sedang berjalan saat catatan ini dibuat.
- Tidak ada pengujian pada perangkat Android fisik, provider live, atau full UI E2E dalam batch ini. Tidak ada release APK.

### Status penerimaan
Perbaikan source dan regresi CI untuk alur upload/retry telah masuk baseline. Ini belum membuktikan upload melalui pemilih Android nyata dan provider membaca file tersebut sampai selesai. Product readiness tetap **NOT READY** karena tidak ada acceptance E2E/device/provider baru. Fase 0 tetap IN PROGRESS / NOT ACCEPTED.


## 108. Upload lampiran dibatasi sebelum penggunaan RAM dan request Bridge — 2026-12-09

### Temuan dan perubahan
Review lanjutan setelah Section 107 menemukan bahwa `LinuxRuntimeManager.uploadHubAttachment()` masih menggunakan `readBytes()` untuk seluruh file, baru kemudian memeriksa batas 25 MiB. File besar dengan demikian dapat menghabiskan RAM aplikasi sebelum ditolak.

PR #40 dibuat dan di-merge:
- File dari ContentResolver distaging ke unique temporary file di `cacheDir/attachment-upload` dengan buffer 8 KiB dan hard maximum `HubAttachmentContract.MAX_BYTES`.
- Bila input kosong atau melewati limit, staging mengembalikan null; tidak ada koneksi HTTP dibuat, tidak ada partial upload yang dikirim.
- Setelah staging sukses dan ukuran file sama dengan byte count, file di-stream ke Bridge memakai fixed content length.
- Koneksi HTTP dan file staging dibersihkan dalam `finally` untuk sukses/gagal/exception.
- Tes JVM baru membuktikan valid copy, empty rejection, oversize rejection, dan output partial tidak pernah melampaui batas.

### Bukti integrasi dan tes
- PR #40: https://github.com/vinzhy80/Ghjs/pull/40
- Exact PR head: `f79cf1f2800b349ac8e5294d56dacd6cdf3d4594`.
- Engine Tests push run `48198116275`: **SUCCESS** pada exact PR head.
- Python: 162 passed; Node: 65 passed, 0 failed; Bridge syntax/auth dan bootstrap shell syntax lulus.
- Android `:app:compileDebugKotlin`, `:app:testDebugUnitTest` (termasuk bounded-stream test baru), dan `:app:compileDebugAndroidTestKotlin` lulus.
- Squash merge SHA: `b1aa8395b4e33d660883e8a4924a009d05bb2a07`.
- Post-merge main run `48198512708` pada merge SHA sedang berjalan saat Section ini dicatat.

### Status dan batas penerimaan
Perbaikan pengendalian memori sumber-level dan regression CI PR lulus. Belum ada pengukuran heap/large-file upload pada perangkat Android nyata atau pengujian HTTP upload aktual terhadap Bridge Android. Tidak ada APK release yang dibangun. Product readiness tetap NOT READY; Fase 0 tetap IN PROGRESS / NOT ACCEPTED.


### Post-merge regression completion — PR #40
Engine Tests run `48198512708` pada exact main merge SHA `b1aa8395b4e33d660883e8a4924a009d05bb2a07` selesai **SUCCESS**. Job Python dan Android keduanya sukses; Python 162 tests, Node 65 tests, shell syntax, Kotlin compile, Android JVM tests dan instrumentation-source compile lulus. Tidak ada pengujian perangkat Android nyata atau heap profiling untuk upload file besar.


## 109. Chat SSE EOF tidak boleh menjadi keberhasilan palsu — 2026-12-09

### Temuan source-level
`LinuxRuntimeManager.sendChatStream()` sebelumnya memanggil `onDone("")` ketika reader mencapai EOF tetapi tidak pernah menerima event terminal `done` atau `error`. Pada `ChatController`, `onDone` menutup state streaming sebagai sukses dan menghapus retry metadata. Bila koneksi terputus sesudah sebagian delta diterima, UI dapat menyimpan potongan jawaban seolah permintaan AI selesai.

### Perbaikan masuk main
PR #41 di-merge ke `main` melalui `b6b0a65a1aa8675f06b9c57a9670585c86dfa521`.
- EOF tanpa terminal SSE eksplisit kini memanggil `onError` dengan pesan koneksi terputus yang dapat di-retry.
- Reader berhenti segera setelah event terminal pertama (`done` atau `error)); socket error terlambat tidak dapat mengirim callback kedua yang bertentangan.
- Kontrak terisolasi pada `ChatStreamTerminalContract` dan tes JVM `ChatStreamTerminalContractTest` memeriksa EOF terputus versus terminal eksplisit.

### Validasi
- PR #41 exact head: `28ab37e9e3a8da56e07a6575c04f2c751a907d28`.
- Engine Tests push run `48198999873`: **SUCCESS** pada exact PR head.
- Python: 162 passed; Node: 65 passed, 0 failed; bootstrap shell syntax dan Bridge syntax/auth contract lulus.
- Android `:app:compileDebugKotlin`, `:app:testDebugUnitTest` (termasuk `ChatStreamTerminalContractTest`), dan `:app:compileDebugAndroidTestKotlin` lulus.
- Post-merge main run `48199320915` pada exact merge SHA `b6b0a65a1aa8675f06b9c57a9670585c86dfa521`: **SUCCESS**; Python dan Android jobs lulus.

### Batas penerimaan
Perbaikan source dan tes kontrak CI tidak membuktikan pemutusan jaringan secara langsung pada perangkat Android atau full UI→provider E2E. Belum ada physical-device/provider-live acceptance. Product readiness tetap **NOT READY**; Fase 0 tetap IN PROGRESS / NOT ACCEPTED.


## 110. Workspace index fail-closed dan isolasi direktori upload internal — 2026-12-09

### Temuan source-level
- `StudioRepository.refreshWorkspaces()` sebelumnya tidak memvalidasi status HTTP/API Bridge; parser mengembalikan daftar cache jika array hilang, tanpa status error. `WorkspaceListScreen` dan `WorkspaceDetailsScreen` menelan exception, sehingga gangguan Bridge/network/schema dapat tampak sebagai daftar kosong atau data stale tanpa penjelasan.
- `studio-bridge.js:listWorkspaces()` dan `scanMediaFiles()` memperlakukan semua direktori di `workspaces/` sebagai workspace pengguna. Folder internal `workspaces/_attachments` dari upload chat bisa muncul sebagai proyek palsu dan sumber media. Gallery tree sudah mengecualikannya, tetapi dua indeks lain belum.

### Perbaikan masuk main
PR #42 di-merge ke `main` melalui `960faadf0f8e8b400eac218483876d99322c2ae8`.
- Respons workspace hanya diterima jika HTTP/API sukses dan array workspace valid. Array kosong yang benar tetap diterima sebagai daftar kosong.
- Refresh diserialisasi. Kegagalan mempertahankan last-known-good list dan dicatat di `WorkspaceRefreshState`; layar Workspace dan detail menampilkan error serta retry. Cancellation mengembalikan flag loading sebelum cancellation diteruskan.
- Adapter JSON Android dipisah dari validasi DTO Kotlin murni agar kontrak dapat dites pada JVM tanpa Android JSON stubs.
- Set `INTERNAL_WORKSPACE_DIRS` yang sama mengecualikan `_attachments` dari workspace list, media scan, dan Gallery tree.
- Tes JVM `WorkspaceResponseContractTest` memvalidasi empty success, populated metadata, HTTP 503, missing array, malformed row. Tes Node memastikan `_attachments` tidak menjadi workspace atau sumber media proyek.

### Validasi
- PR #42 exact head: `299fffb190d81b4026805f3985675a560ba22fc2`.
- Engine Tests push run `48200703975`: **SUCCESS** pada exact PR head.
- Python: 162 passed; Node: 66 passed, 0 failed; bootstrap shell dan Bridge JS syntax/auth lulus.
- Android `:app:compileDebugKotlin`, `:app:testDebugUnitTest`, dan `:app:compileDebugAndroidTestKotlin` lulus.
- Post-merge main run `48201058701` pada exact merge SHA `960faadf0f8e8b400eac218483876d99322c2ae8`: **SUCCESS**, kedua job lulus.

### Batas penerimaan
Tidak ada pengujian device Android nyata untuk putus-sambung Bridge atau upload chat sampai daftar workspace/media. Tidak ada full production E2E atau APK release. Product readiness tetap **NOT READY**; Fase 0 IN PROGRESS / NOT ACCEPTED.


## 111. Navigasi setelah pembuatan workspace memakai nama kanonis Bridge — 2026-12-09

### Temuan source-level
Bridge `createWorkspace()` membersihkan nama input (spasi/karakter non-identifier diganti underscore) lalu mengembalikan objek workspace dengan nama direktori aktual. Android `StudioRepository.createWorkspace()` sebelumnya mengabaikan objek ini dan mengatur `activeWorkspace` ke input mentah; `StudioCreateWorkspaceDialog` juga memanggil `onCreated(clean)`. Akibatnya input `my project` membuat direktori `my_project`, lalu UI menavigasi ke `my project` yang tidak ada.

### Perbaikan masuk main
PR #43 merged melalui `fe65713f94892b34022b6a609f4544d9e182440d`.
- `WorkspaceCreationContract` mewajibkan Bridge mengembalikan nama workspace kanonis non-empty pada respons sukses.
- `StudioRepository.createWorkspace()` memakai nama kanonis untuk active workspace dan gagal tertutup bila respons sukses tidak memiliki nama valid.
- Dialog menavigasi berdasarkan `workspace.name` hasil Bridge, bukan teks mentah pengguna.
- JVM `WorkspaceCreationContractTest` menguji normalisasi server, nama kosong, dan error Bridge.

### Validasi
- Exact PR head: `64f7c5639783d18894f09c8cd1b0132c7e855c26`.
- Engine Tests push run `48201373530`: **SUCCESS**.
- Python: 168 tests passed; Node: 66 passed, 0 failed; shell syntax dan Bridge syntax/auth lulus.
- Android `:app:compileDebugKotlin`, `:app:testDebugUnitTest` (termasuk WorkspaceCreationContractTest), dan `:app:compileDebugAndroidTestKotlin` lulus.
- Main merge SHA: `fe65713f94892b34022b6a609f4544d9e182440d`. Post-merge Engine Tests run `48201770843` sedang berjalan saat Section ini dicatat.

### Batas penerimaan
Tidak ada pengujian interaksi create/navigate pada perangkat Android nyata. Tidak ada full UI E2E atau APK release. Product readiness tetap **NOT READY**; Fase 0 IN PROGRESS / NOT ACCEPTED.


## 112. Pemulihan polling status render dan validasi identitas job — 2026-12-09

### Temuan source-level
- Initial lookup `getRenderStatus()` di Project Board hanya menangani `onSuccess`; kegagalan koneksi saat layar dibuka diabaikan sehingga render aktif tidak terdeteksi dan tidak ada retry.
- Loop polling aktif juga mengabaikan `Result.failure`; indikator progres dapat tertinggal tanpa penjelasan meskipun status Bridge tidak bisa dibaca.
- `httpRequest()` mengembalikan JSON body untuk HTTP non-2xx. `getRenderStatus()` sebelumnya hanya memeriksa keberadaan field `status`; envelope HTTP `{status:error,error:..}` dapat dikira sebagai status error job FFmpeg.
- State render Compose tidak dipisahkan per workspace; saat Board berpindah workspace, progres/output render sebelumnya dapat tertinggal pada proyek berikutnya.

### Perbaikan masuk main
PR #47 merged ke `main` melalui `cbde20c5d0dcf389fc934a84e31662f0bb309cd7`.
- Initial lookup diulang sampai status valid diketahui. Polling aktif berlanjut melewati kegagalan koneksi/transient; progres terakhir dipertahankan dan UI menampilkan peringatan serta auto-retry.
- Status asing tidak dianggap sebagai initial lookup selesai; `idle` saat UI masih menganggap render aktif ditampilkan sebagai anomali dan polling diteruskan.
- `RenderStatusResponseContract` membedakan envelope error Bridge tanpa job ID dari error render job nyata dengan ID. Semua status non-`idle` wajib mempunyai job identity.
- State progres, hasil, cancel, dan error di-key per `workspaceName` agar state proyek lama tidak bocor ke proyek yang baru dibuka.
- Tes JVM mencakup polling initial/active, warning koneksi, status unknown, HTTP error envelope vs job error nyata, dan missing job identity.

### Validasi
- PR #47 exact head: `6e821ce23fd69830f3b4da583dac3302870257a2`.
- Engine Tests push run `48203480613`: **SUCCESS** pada exact PR head.
- Python: 179 passed; Node: 66 passed, 0 failed; shell syntax dan Bridge syntax/auth lulus.
- Android `:app:compileDebugKotlin`, `:app:testDebugUnitTest`, dan `:app:compileDebugAndroidTestKotlin` lulus.
- Post-merge main run `48203900428` pada merge SHA `cbde20c5d0dcf389fc934a84e31662f0bb309cd7`: **SUCCESS**, kedua job lulus.

### Batas penerimaan
Belum ada simulasi putus-sambung Bridge pada Android nyata atau FFmpeg runtime E2E. Tes ini membuktikan kontrak/policy, compile, dan regresi otomatis, bukan bukti render device E2E. Product readiness tetap **NOT READY**; Fase 0 IN PROGRESS / NOT ACCEPTED.


## 113. Bukti harga OpenRouter hilang saat katalog disimpan — 2026-12-09

### Temuan source-level
Pada baseline `main@55cfb56c1c2abcfcc5ee4d10331bb18be576281d`, `verify_and_fetch_models()` memfilter katalog OpenRouter menggunakan harga prompt dan completion nol, tetapi record `verified_models` yang disimpan hanya membawa ID, label, capability evidence, dan flag `free`. Saat aplikasi memuat konfigurasi berikutnya, `provider_models()` hanya memeriksa akhiran `:free` dan tidak memeriksa kembali bukti harga. Model yang harga completion-nya berubah setelah verifikasi dapat tetap dianggap gratis oleh Auto Router; cache yang hanya memiliki suffix juga dapat lolos.

### Remediasi kandidat
PR #52 pada `fix/openrouter-cached-price-evidence-20261209`:
- Menyimpan harga prompt dan completion beserta provenance `openrouter_models_api`.
- Menolak model cache yang tidak memiliki kedua bukti harga, salah provenance, harga tidak nol, atau nilai boolean yang bukan bukti numerik.
- Tetap menyediakan opsi OpenRouter Free Router.
- Menambahkan tes untuk suffix-only cache, completion price non-zero, missing price, boolean false, dan penyimpanan bukti harga dari katalog resmi.

### Validasi dan batas
- PR #52: https://github.com/vinzhy80/Ghjs/pull/52
- Exact head terakhir saat catatan ini dibuat: `696d9481d7bbae3394e1ec34c674a1893233759b`.
- Python compile/unit tests pada exact head: **189 tests PASS** (push run `48207500351`).
- Android Kotlin/JVM/instrumentation-source job masih berjalan saat catatan ini dibuat; PR belum boleh digabung sebelum push dan pull-request checks exact-head seluruhnya sukses.
- Tidak ada live request provider atau penggunaan API key; tidak ada Android device/E2E test. Perubahan ini memperkuat bukti cache, tetapi tidak membuktikan bahwa harga provider tidak berubah setelah katalog diverifikasi. Live price/quota verification tetap hard gate.

- PR #52 exact head `696d9481d7bbae3394e1ec34c674a1893233759b`: push run `48207500351` **SUCCESS**, pull-request run `48207506569` **SUCCESS**. Python: 189 tests; Android Kotlin compile, JVM unit tests, dan instrumentation-source compile: PASS.
- PR #52 merged ke main sebagai `40dea2e7f19b2f03aa065ae4e19eee5bb9d27f0a`. Post-merge main CI belum tersedia pada saat pembaruan ini; verifikasi post-merge tetap wajib.
- Product readiness tetap **NOT READY**; Phase 0 IN PROGRESS / NOT ACCEPTED. Phase 1 tidak dimulai dan APK tidak dipaketkan.


## 114. Batas RPM provider tidak ditegakkan dan preflight kuota mengalami race — 2026-12-09

### Temuan source-level
Pada baseline `main@817c5681d90a33a7378932317e95274331aed139`:
- `engine/usage_tracker.py` sudah mendefinisikan `rpm` untuk provider (termasuk OpenRouter 20 RPM), tetapi `quota_status()` hanya mengevaluasi batas harian/bulanan, token, dan `retry_after_until`. Tidak ada rolling-window counter yang membaca field RPM.
- `engine/llm_hub.py::run_agent_turn()` memeriksa `quota_status()` sebelum request, tetapi baru menambah hitungan request setelah provider selesai/gagal. Beberapa worker paralel dapat membaca status yang sama lalu semuanya mengirim request sebelum penghitung diperbarui.
- Dokumentasi resmi OpenRouter menyatakan free variants dibatasi 20 request/menit dan 50 request/hari pada akun Free: https://openrouter.ai/collections/free-models/ dan https://openrouter.ai/pricing.

### Remediasi kandidat
PR #53 pada `fix/provider-rpm-quota-reservation-20261209`:
- Menyimpan riwayat timestamp request 60 detik secara terbatas dan memvalidasi bentuk ledger saat dibaca.
- Menghitung `requests_last_minute` dan menegakkan RPM saat menghitung status kuota.
- Menambahkan `reserve_request()` yang memeriksa ulang serta memesan satu request secara atomik di bawah lock ledger sebelum I/O provider.
- Mengubah LLM Hub agar request dicatat pada saat reservasi; hasil sukses/error hanya memperbarui token/error sehingga tidak menghitung request dua kali.
- Tes regresi mencakup batas 20 RPM, pemulihan setelah 60 detik, 32 reservasi paralel (tepat 20 diterima), no-double-count, ledger timestamp rusak, dan jalur fail-closed LLM Hub.

### Validasi dan batas
- PR #53: https://github.com/vinzhy80/Ghjs/pull/53
- Exact head saat catatan dibuat: `2d5634cd47db2b5034be015d25cfe6dc87f18118`.
- Python compile/unit tests pada exact head: **192 tests PASS** (push run `48208309043`).
- Pull-request Android Kotlin/JVM/instrumentation-source job masih berjalan saat catatan ini dibuat; PR belum boleh digabung sebelum push dan pull-request checks exact-head seluruhnya sukses.
- Tidak ada live provider API/key atau physical-device E2E. Batas RPM lokal mengikuti katalog yang tersedia dan header live bila dikirim provider; ini bukan bukti kuota provider tidak berubah.
- Product readiness tetap **NOT READY**; Phase 0 IN PROGRESS / NOT ACCEPTED. Phase 1 tidak dimulai dan APK tidak dipaketkan.

- PR #53 exact head `2d5634cd47db2b5034be015d25cfe6dc87f18118`: push run `48208309043` dan pull-request run `48208372289` **SUCCESS**; 192 Python tests serta Android Kotlin compile, JVM tests, dan instrumentation-source compile lulus.
- PR #53 merged ke main sebagai `c94836fdca3a76fdfa4bc06aa0bd4a3889584bfb`. Post-merge run `48208635033`: Python 192 tests PASS; Android job masih berjalan saat catatan ini diperbarui.

- PR #53 post-merge run `48208635033` pada exact merge SHA `c94836fdca3a76fdfa4bc06aa0bd4a3889584bfb` selesai **SUCCESS**; Python 192 tests, Android Kotlin compile, JVM tests, dan instrumentation-source compile lulus.
- Follow-up freshness untuk AUD-113/Section 113 masuk PR #54 dan telah merged ke main sebagai `50ff73483aa9d23c0aa2c4ec6f75646a00cffaeb`. Katalog OpenRouter kini menyimpan `verified_at`; cache harga ditolak bila timestamp hilang, boolean, masa depan, atau lebih tua dari 24 jam.
- PR #54 exact head `1381266ac1756cd2788ccc02ad33de83be484e06`: push run `48208496395` dan PR run `48208502817` **SUCCESS**; 190 Python tests serta Android Kotlin/JVM/instrumentation-source compile lulus.
- Post-merge main run `48208857838` pada exact SHA `50ff73483aa9d23c0aa2c4ec6f75646a00cffaeb`: Python 193 tests PASS; Android job masih berjalan saat catatan ini dibuat.


## 115. Auto Router menganggap Gemini Free Tier tanpa verifikasi tier billing project — 2026-12-09

### Temuan source-level dan dokumentasi provider
Pada baseline `main@50ff73483aa9d23c0aa2c4ec6f75646a00cffaeb`:
- `provider_config.provider_models("gemini")` menandai model dalam static Free Tier allowlist sebagai `free=True` setelah discovery melalui `GET /v1beta/models`.
- `GET /models` hanya membuktikan model discovery; ia tidak membuktikan bahwa project Google AI Studio berada pada Free usage tier. `task_router._route_for()` kemudian menerima `free=True` untuk Auto Router tanpa bukti tier project.
- Google membedakan harga Free Tier dan Paid Tier; tarif Paid Tier berlaku per model. Rate limits ditentukan per project dan bergantung pada usage tier. Dokumentasi: https://ai.google.dev/gemini-api/docs/pricing dan https://ai.google.dev/gemini-api/docs/rate-limits.
- Jawaban Google AI Developers support menyatakan model listing dapat berhasil tetapi generateContent dapat mengembalikan 403 karena Free Tier project tidak tersedia: https://discuss.ai.google.dev/t/title-gemini-api-returns-403-access-denied-while-playground-works/208805.

### Remediasi kandidat
PR #55 pada `fix/gemini-free-tier-unknown-auto-routing-20261209`:
- Pertahankan kompatibilitas model-level Gemini Free Tier untuk pemilihan manual.
- Tambahkan `auto_free=False` dan `billing_tier_status=unknown` karena status billing project tidak dapat dibuktikan dari model endpoint.
- Auto Router menghormati override `auto_free`; Gemini dikecualikan sampai status tier project bisa diverifikasi.
- Android Settings membedakan kompatibilitas model dengan verifikasi tier project dan memperingatkan bahwa pemilihan manual harus didahului pengecekan tier di AI Studio.
- Tes memastikan manual Gemini tetap tersedia tetapi Auto Router tidak memilihnya tanpa bukti tier.

### Validasi dan batas
- PR #55: https://github.com/vinzhy80/Ghjs/pull/55
- Exact head saat catatan dibuat: `0718252399a4b0213ebb080eb1fd060f06b138db`.
- Python compile/unit tests pada exact push head: **193 tests PASS** (run `48209228857`).
- Android Kotlin/JVM/instrumentation-source job masih berjalan; PR belum boleh digabung sebelum push dan pull-request checks exact-head seluruhnya sukses.
- Ini kebijakan konservatif: mencegah Gemini dipakai otomatis ketika tier project tidak diketahui, bukan verifikasi billing API. Pemilihan manual masih dapat dikenai biaya jika project berada pada Paid Tier. Tidak ada live request/key atau physical-device E2E.
- Product readiness tetap **NOT READY**; Phase 0 IN PROGRESS / NOT ACCEPTED. Phase 1 tidak dimulai dan APK tidak dipaketkan.

- PR #55 exact head `0718252399a4b0213ebb080eb1fd060f06b138db`: push run `48209228857` dan PR run `48209251205` **SUCCESS**; 193 Python tests serta Android Kotlin/JVM/instrumentation-source compile lulus.
- PR #55 merged ke main sebagai `787f45165072b100a4820459bbebc90ca2cc56cd`. Post-merge main run `48209552950`: Python 193 tests PASS; Android job masih berjalan saat catatan ini dibuat.
- PR #54 post-merge run `48208857838` pada exact merge SHA `50ff73483aa9d23c0aa2c4ec6f75646a00cffaeb` selesai **SUCCESS**; 193 Python tests dan seluruh Android jobs lulus.

- PR #55 post-merge Engine Tests run `48209552950` pada exact merge SHA `787f45165072b100a4820459bbebc90ca2cc56cd` selesai **SUCCESS**; Python 193 tests, Android Kotlin compile, JVM tests, dan instrumentation-source compile lulus.


## 116. Physical-device acceptance suite belum menguji render Bridge end-to-end atau Bridge restart — AUD-133 (P1 test gap)

### Temuan source-level
Pada baseline `main@787f45165072b100a4820459bbebc90ca2cc56cd`, `DeviceAcceptanceTest.test01` hanya membuat MP4 mandiri dengan FFmpeg lalu meletakkannya di folder `output/`. Tes tersebut tidak memanggil endpoint render Bridge yang dipakai aplikasi, tidak memeriksa codec audio/video dan durasi artefak final, serta tidak membuktikan job metadata/project output dipublikasikan oleh pipeline produksi. `test02` hanya membuktikan restart proses aplikasi Android; Bridge process tidak dihentikan dan dinyalakan ulang secara eksplisit. Karena workflow Firebase Test Lab manual, kompilasi instrumentation source di CI bukan bukti runtime fisik.

### Remediasi kandidat
PR #57 pada `test/android-device-render-bridge-restart-acceptance-20261209`:
- Membuat source clip lokal dengan Termux FFmpeg dan memeriksa metadata source melalui FFprobe.
- Memanggil authenticated `POST /workspaces/{name}/render`, mem-poll job sampai terminal, dan memeriksa job identity.
- Memvalidasi final FFprobe video/audio codec, 1280×720, durasi positif, ukuran file, serta lokasi publish `renders/`.
- Memeriksa hasil di Gallery.
- Mempertahankan hasil setelah Android app-process restart, lalu secara terpisah menghentikan Bridge process, memastikan health menjadi unavailable, menyalakannya kembali, dan memverifikasi Gallery/output pulih.

### Validasi dan batas
- PR #57: https://github.com/vinzhy80/Ghjs/pull/57
- Exact head saat catatan dibuat: `4190fb349a2a811e9698511ed595647e21620a2e`.
- Push dan pull-request CI sedang berjalan; hasil instrumentation-source compile belum boleh disebut lulus sampai exact-head jobs selesai.
- Bahkan setelah CI compile lulus, physical-device acceptance tetap **NOT RUN** sampai workflow `.github/workflows/android-device-acceptance.yml` benar-benar berjalan di Firebase Test Lab dan hasil video/log diperiksa. Workflow membutuhkan secret `FIREBASE_SERVICE_ACCOUNT_JSON` dan variable `FIREBASE_PROJECT_ID`; tidak ada klaim bahwa keduanya tersedia atau bahwa device run telah dilakukan.
- Workflow membuat debug APK hanya sebagai input instrumentation test, bukan release APK. Tidak ada APK dibangun oleh batch ini.
- Product readiness tetap **NOT READY**; Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 tidak dimulai.

## 116A. Remediasi write-back referensi visual asset router (AUD-112) — 2026-12-09

### Implementasi terintegrasi
- Bukti sebelum perbaikan diverifikasi pada `main@75382379e48e623cba2cf4075351cb6ce29f78fc`: `engine/assets/router.py::resolve_assets()` tidak memeriksa hasil `_write_back_visuals()`; helper menelan error baca/parse/tulis `project.json`, sehingga laporan dapat tetap `ok`.
- PR #56 merged ke `main` sebagai `ed68fe92126d8a227b636c1154c6b11b3612c006`: https://github.com/vinzhy80/Ghjs/pull/56.
- `_write_back_visuals()` kini mengembalikan status terstruktur (`updated`, `no_op`, `error`), memvalidasi skema dan indeks scene, menolak path aset di luar workspace, menulis melalui temp file satu direktori + fsync + atomic replace, membaca ulang dan memverifikasi referensi yang tersimpan, serta mencoba rollback bila verifikasi pascatulis gagal.
- `resolve_assets()` menyertakan status write-back pada report. Kegagalan write-back wajib mengubah status keseluruhan dari `ok` menjadi `partial`; sumber `plan.json` dan opsi `--no-write-back` tetap ditandai tidak memerlukan/tidak meminta write-back.

### Validasi otomatis
- Exact PR head `ece2fe9e10838397a87fc71ea3c7d2cb58ac7a59`.
- Push Engine Tests run `48210327047` dan PR run `48210332734` keduanya **SUCCESS**: 203 Python tests, Android Kotlin compile, JVM unit tests, dan instrumentation-source compile lulus.
- 10 tes regresi baru mencakup write-back sukses + read-back, JSON rusak, struktur `scenes` tidak valid, permission denied, atomic replace gagal, rollback ketika read-back gagal, path di luar workspace, indeks scene salah, sumber `plan.json`, dan write-back nonaktif.
- Post-merge Engine Tests run `48210659438` pada exact merge SHA `ed68fe92126d8a227b636c1154c6b11b3612c006` masih berjalan pada saat catatan ini ditulis. Perbarui status sesudah kedua job selesai.

### Batas penerimaan
- AUD-112 source remediation dan regression gate telah diintegrasikan; jangan membuat ulang branch atau PR untuk temuan yang sama.
- CI compile/unit tidak membuktikan file write-back pada Android nyata, interaksi UI→Bridge→asset router→render, FFmpeg/FFprobe perangkat, Gallery/MediaStore, atau pemulihan setelah restart. Hard gate tersebut masih harus dijalankan sebelum Fase 0 diterima.
- Tidak ada APK packaging. Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**; Fase 1 belum diotorisasi.
- Next: verifikasi post-merge run `48210659438`, kemudian tangani AUD-111 (kegagalan persistensi working memory masih diabaikan oleh `record_turn()` dan `refresh_working_memory()` pada baseline yang diperiksa).

- PR #57 exact head `4190fb349a2a811e9698511ed595647e21620a2e`: push run `48210506872` dan PR run `48210534900` **SUCCESS**; Android Kotlin/JVM/instrumentation-source compile lulus. PR merged ke main sebagai `b98aa05212533502b3cc266907c4767e083137f9`. Post-merge run `48210842203` queued saat update ini.
- PR #56 (remediasi AUD-112) merged sebagai `ed68fe92126d8a227b636c1154c6b11b3612c006`; exact-head push/PR runs `48210327047` / `48210332734` SUCCESS. Post-merge run `48210659438` masih berjalan saat update ini.
- Main kini memiliki 67 branch refs dan 0 open PR. Physical-device Firebase Test Lab workflow tetap **NOT RUN**; CI compile bukan bukti perangkat.

- PR #56 post-merge run `48210659438` pada exact merge SHA `ed68fe92126d8a227b636c1154c6b11b3612c006` selesai **SUCCESS**: 203 Python tests, Android Kotlin compile, JVM tests, instrumentation-source compile.
- PR #57 post-merge run `48210842203` pada exact merge SHA `b98aa05212533502b3cc266907c4767e083137f9` selesai **SUCCESS**: 203 Python tests, Android Kotlin compile, JVM tests, instrumentation-source compile.
- Hasil di atas hanya CI; Firebase Test Lab physical-device workflow tetap **NOT RUN**.



## 117. Remediasi AUD-111 — session memory persistence failure menjadi sinyal UI yang nyata

### Implementasi terintegrasi
- Baseline sebelum perbaikan: `save_state()` mengembalikan `False` saat atomic save gagal, tetapi context mutators mengabaikan hasil tersebut. Riwayat giliran, working memory, atau visual memory bisa hilang tanpa sinyal ke Agent Hub/UI.
- PR #58 merged ke `main` sebagai `7ae6e9f16f067a545bcff2327d3e43b213ce2631`: https://github.com/vinzhy80/Ghjs/pull/58.
- `engine/context_manager.py` memperkenalkan `ContextPersistenceError` dan pemeriksaan wajib setelah save untuk working memory, visual memory, serta record turn; kontrak lama `save_state() -> bool` dipertahankan.
- `engine/llm_hub.py` menangkap kegagalan pada sync working memory, user/assistant turn, dan completed steps. Jawaban provider yang berhasil tetap dikembalikan; metadata menyertakan `memory_persisted=false` dan `memory_warning`.
- Android membaca metadata dan menampilkan peringatan di bawah jawaban asisten.
- PR #59 berisi patch yang sama pada branch yang tertinggal dari main. Setelah diff dibandingkan, PR #59 ditutup tanpa merge pada 2026-12-09 agar tidak ada remediasi duplikat. Tidak ada perubahan unik PR #59 yang perlu diambil.

### Validasi otomatis
- Exact PR #58 head: `e5a7988909c0f0a3f109450898e4a55fea00bc8e`.
- Push run `48211579739` dan PR run `48211587824` keduanya **SUCCESS**: **212 Python tests PASS**, Android Kotlin compile, JVM unit tests, dan instrumentation-source compile PASS.
- Post-merge run `48211944566` pada exact main SHA `7ae6e9f16f067a545bcff2327d3e43b213ce2631`: Python job **SUCCESS**; Android compile/JVM/instrumentation-source masih **IN PROGRESS** ketika catatan ini diperbarui. Update status terminal setelah job selesai.

### Batas penerimaan
- AUD-111 source remediation dan exact-head regression gate telah terintegrasi; jangan membuat ulang audit atau PR untuk temuan yang sama.
- CI belum melakukan fault injection pada filesystem Android nyata; belum membuktikan kondisi ruang penyimpanan penuh, permission ditolak, atau filesystem rusak pada perangkat.
- Firebase Test Lab physical-device workflow tetap **NOT RUN**. PR #57 meningkatkan instrumentation source, tetapi compile CI bukan hasil uji perangkat.
- Live provider pricing/tier/billing/quota/fallback, FFmpeg/FFprobe pada perangkat, Gallery/MediaStore, restart/recovery, dan alur penuh UI → Bridge → asset generation → render → Gallery tetap hard acceptance gates.
- Tidak ada release APK packaging. Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**; Fase 1 belum diotorisasi.
- Next: selesaikan post-merge run `48211944566`; lanjutkan hanya pada blocker Fase 0 yang masih terbukti dan belum terintegrasi. Physical-device run membutuhkan workflow dispatch serta Firebase credentials yang diotorisasi.

- PR #58 post-merge Engine Tests run `48211944566` pada exact merge SHA `7ae6e9f16f067a545bcff2327d3e43b213ce2631` selesai **SUCCESS**; Python 212 tests dan Android Kotlin compile, JVM tests, instrumentation-source compile lulus.



## 118. Session state rusak diam-diam direset dan dapat tertimpa — AUD-134 (P1)

### Temuan source-level dan remediasi aktif
Pada baseline `main@7ae6e9f16f067a545bcff2327d3e43b213ce2631`, `load_state()` menangkap kegagalan read/parse dan menggantinya dengan state kosong. File rusak dapat terlihat seperti sesi baru, lalu ditimpa oleh mutasi berikutnya. Ini berbeda dari AUD-111: PR #58 memperbaiki kegagalan *write*, sedangkan AUD-134 menangani kegagalan *read/validation*.
- PR #60: https://github.com/vinzhy80/Ghjs/pull/60
- Exact current head: `c49a99caa78c6eabe8b86e4f4914ec7b1abe3899`.
- `load_state()` hanya membuat default jika file memang tidak ada. JSON malformed, invalid UTF-8, root bukan object, nested schema tidak sesuai, atau read permission/I/O error menghasilkan typed error dan mempertahankan byte asli.
- `save_state()` juga memvalidasi file existing sebelum atomic replace; direct low-level save tidak bisa menimpa file sesi yang rusak.
- Handoff dapat memakai context kosong yang tidak dipercaya agar chat tetap berjalan, sementara jalur sync/session write dari PR #58 menampilkan warning tanpa menghapus file rusak.
- Delapan tes regresi baru mencakup malformed JSON, root/nested schema, direct save, mutasi turn, safe handoff, sync warning path, dan read permission failure.

### Validasi dan batas
- Exact push run `48212740637` dan exact PR run `48212747847` pada head `c49a99caa78c6eabe8b86e4f4914ec7b1abe3899`: Python job **SUCCESS, 220 tests PASS**.
- Android Kotlin/JVM/instrumentation-source jobs pada kedua exact-head run **SUCCESS**. Post-merge run `48213106325` pada merge SHA `204b139f5c37002d70c2f93398de62c8d2cd0368` juga **SUCCESS**.
- Tidak ada physical-device storage fault injection. Firebase Test Lab physical-device workflow tetap **NOT RUN**; instrumentation compile bukan bukti runtime.
- Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**; Fase 1 belum diotorisasi. Tidak ada release APK packaging.
- Next: selesaikan exact-head Android CI PR #60; jika hijau, merge dan verifikasi post-merge. Setelah itu lanjutkan hard gate Firebase Test Lab serta provider-live/UI→render acceptance.

- PR #60 exact head `c49a99caa78c6eabe8b86e4f4914ec7b1abe3899`: push run `48212740637` dan PR run `48212747847` **SUCCESS**; **220 Python tests** dan seluruh Android Kotlin/JVM/instrumentation-source checks lulus.
- PR #60 merged ke main sebagai `204b139f5c37002d70c2f93398de62c8d2cd0368`. Post-merge run `48213106325` queued; belum ada klaim post-merge selesai.
- Branch kandidat lama PR #59 tetap duplikat yang ditutup; jangan cherry-pick ulang.

- PR #60 post-merge Engine Tests run `48213106325` pada exact merge SHA `204b139f5c37002d70c2f93398de62c8d2cd0368` selesai **SUCCESS**; 220 Python tests, Android Kotlin compile, JVM tests, instrumentation-source compile lulus.



## 119. OpenRouter Free Router tidak dapat dipakai untuk visual/tools dan hilang pada cache kosong — AUD-135

### Temuan
- Cache model individual OpenRouter yang kosong sebelumnya menyebabkan `provider_models()` mengembalikan daftar kosong sebelum menambahkan router gratis.
- Cached catalog dan hasil live verification sebelumnya memberi kapabilitas generik text-only pada `openrouter/free`, sehingga Auto Router menolak tugas visual dan pipeline/tools.

### Remediasi terintegrasi
- PR #61 merged ke `main` sebagai `f2801fb27b4c102705999cc691fb146f7d6f1b25`: https://github.com/vinzhy80/Ghjs/pull/61.
- `openrouter/free` kini tetap tersedia meskipun verified model cache kosong. Hasil live verification dan cached catalog menggunakan capability contract yang sama: image understanding dan tool calling tersedia; reasoning tidak diasumsikan.
- Model individual `:free` tetap harus memiliki bukti harga resmi prompt=0 dan completion=0 yang segar. Auto Router tidak boleh menyertakan paid model dalam fallback.

### Validasi
- Exact PR head `e968936acff28845c13069f2d96a03a5ec4ecac1`.
- Push run `48213545502` dan PR run `48213617203` **SUCCESS**: **221 Python tests PASS**, Android Kotlin compile, JVM unit tests, dan instrumentation-source compile PASS.
- Post-merge run `48214043248` pada exact merge SHA `f2801fb27b4c102705999cc691fb146f7d6f1b25` **SUCCESS**: 221 Python tests dan seluruh Android Kotlin/JVM/instrumentation-source checks lulus.
- Unit/regression tests tidak membuktikan billing aktual. Live request, zero-dollar invoice/usage evidence, rate limit, quota, dan fallback provider masih acceptance gate.

### Fase dan batas
- PR #61 hanya menutup source-level routing/capability defect.
- Firebase Test Lab, FFmpeg/FFprobe runtime Android, Gallery/MediaStore, restart/recovery, dan full UI→Bridge→asset→render→Gallery masih belum diuji di perangkat fisik.
- Fase 0 **IN PROGRESS / NOT ACCEPTED**; Fase 1 belum diotorisasi; tidak ada release APK packaging.

## 120. Gallery refresh state konsolidasi — PR #62

### Temuan
- `GalleryScreen` memiliki state loading/error/retry lokal yang tumpang tindih dengan `StudioRepository.galleryRefreshState`. Kondisi ganda berisiko membuat status layar tidak konsisten dengan last-known-good tree dan error repository.

### Remediasi terintegrasi
- PR #62 menghapus state lokal yang duplikat; repository menjadi sumber tunggal untuk loading/error/hasLoaded dan retry tetap memanggil `refreshGallery()`.
- Merge main: `81827f77e2937bbbf0dc05b07f0e78f6e02e210f`; exact PR head `d80dd769524ca7e43d3d24b9ffac89dec4a420ba`.

### Validasi dan batas
- Push run `48215173139`, PR run `48215216971`, dan post-merge Engine Tests `48215618177`: **SUCCESS** (Python tests dan Android Kotlin/JVM/instrumentation-source checks).
- Ini perbaikan source/UI-state. Belum membuktikan Gallery runtime pada Android nyata, MediaStore/System Gallery, pemutaran, atau alur UI produksi.

## 121. Auto Router harus fail-closed jika quota evidence tidak tersedia — PR #63

### Temuan
- `engine/task_router.py::_quota_ok()` sebelumnya mengembalikan `True` saat `usage_tracker is None`. Caller yang tidak memasok quota summary dapat membuat Auto Router memilih provider tanpa bukti bahwa kuota tersedia.

### Remediasi terintegrasi
- Tracker yang hilang sekarang menghasilkan `False`; status quota tidak dikenal dan kegagalan lookup tetap ditolak. Pesan no-route menjelaskan bahwa katalog/status kuota perlu diperbarui.
- Regression: tes memastikan `_quota_ok(provider, None)` false dan `select_best_route()` tidak mengembalikan provider bila tracker hilang. Tes OpenRouter visual/tools kini memberikan quota evidence eksplisit.
- Verifikasi call sites: `engine/llm_hub.py` meneruskan `ut.summary()` pada route utama dan fallback; CLI `engine/task_router.py` mengambil `usage_tracker.summary()`. Perubahan melindungi caller yang tidak lengkap tanpa memblokir caller produksi yang telah memasok tracker.
- Merge main: `7f0df192887c07e2d91c0b7e5ac0a8c7630bdfb6`; exact PR head `826c765d9781f9eda8e1fb1c2e7327dc154c64fd`.

### Validasi dan batas
- Push run `48215832572`, PR run `48215879711`, dan post-merge Engine Tests `48216179956`: **SUCCESS** (Python syntax/unit tests serta Android Kotlin/JVM/instrumentation-source checks).
- Regression CI tidak membuktikan provider live, harga aktual, billing nol, kuota akun, rate-limit, atau fallback provider nyata. Acceptance provider-live tetap terbuka.

### Status fase setelah Sections 120–121
- Dua defect source-level telah terintegrasi dan CI exact-head serta post-merge lulus.
- Product readiness terakhir yang dinilai NOT READY; Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**. Skor kelengkapan audit retired audit scorecard tetap metrik terpisah.
- Firebase physical-device workflow belum dijalankan. Suite instrumentation yang ada mencakup bootstrap/Bridge health, FFmpeg/FFprobe, direct Bridge render, Bridge Gallery tree, dan restart app/Bridge; belum membuktikan user-driven UI/provider workflow atau Android MediaStore/System Gallery.
- Tidak ada APK release packaging; Fase 1 belum diotorisasi.
## 122. Media download public-target and bounded-write hardening — PR #64

### Temuan
- `engine/media_fetcher.py::download()` meneruskan URL mentah kepada yt-dlp tanpa memeriksa skema, embedded credentials, host lokal/private, atau DNS result sebelum menjalankan subprocess.
- `engine/assets/stock_worker.py::_download()` memakai `urllib.request.urlopen` langsung, membaca seluruh respons ke memori tanpa batas, serta menulis langsung ke path tujuan. Redirect tidak memakai transport pinned; kegagalan berpotensi meninggalkan file parsial/menimpa aset lama.
- `engine.fetch._resolve_public_http_target()` menerima explicit port `0` secara keliru karena memakai fallback `parsed.port or default`.

### Remediasi terintegrasi
- PR #64 membatasi URL awal yt-dlp ke HTTP(S), tanpa userinfo, whitespace/control chars, URL terlalu panjang, local/reserved hostname, DNS failure, dan seluruh jawaban DNS harus public. Validasi memakai helper bersama `_resolve_public_http_target`.
- Port parsing di `engine.fetch` kini membedakan `None` dari nilai 0.
- Stock Worker menggunakan `_safe_urlopen` dengan IP pinning, pemeriksaan redirect serta tanpa ambient proxy. File di-stream per chunk dengan cap 512 MiB, Content-Length guard, minimum payload, temp file satu direktori, fsync, dan atomic replace.
- Tes baru: URL scheme/host/credentials/DNS/port rejection; penggunaan pinned transport; stream size cap; fail closed; no partial publication; existing asset preserved on error.

### Validasi
- Merge: `0b8f84715490dab5b4f830b522ed3832c7fe4421`; exact PR head `03113debd4f73a618a2577796e2aa97995bfafef`.
- Push run `48217726699` dan PR run `48217775430`: **SUCCESS 2/2**. Python syntax/unit suite: **237 tests passed**. Android Kotlin/JVM/instrumentation-source compile: **SUCCESS**, tanpa APK packaging.
- Post-merge run `48218108242`: Python job SUCCESS; Android job IN_PROGRESS saat ditulis.

### Residual dan batas acceptance
- URL guard yt-dlp hanya menilai URL input. Extractor, redirects, manifests, media playlists, dan segments masih bisa diambil menggunakan transport internal yt-dlp yang tidak dipaksa melewati IP-pinned proxy. Ini tetap residual egress/SSRF boundary; status belum CLOSED.
- Stock Worker `_safe_urlopen` tidak sama dengan process-level yt-dlp isolation.
- Tidak ada physical-device validation, MediaStore/System Gallery UI, user-driven full E2E, atau live provider billing/quota acceptance dari PR ini.
- Product readiness tetap NOT READY. Fase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 belum diotorisasi; tidak ada APK release packaging.

## 123. Workspace basename normalization permits parent-path alias — AUD-136 (P1)

### Temuan source-level

Pada baseline `main@8c896d934bc07e22ebeeed1d87d997c1db31d215`, beberapa helper membangun path workspace dengan `os.path.join(get_workspaces_dir(), os.path.basename(project))`. Ini bukan canonical containment validation:

- `engine/reference_dna.py::project_dir()` dan `save_reference_dna()` mengubah input `.` menjadi child path `workspaces/.`; target `reference_dna.json` akhirnya berada di direktori ContentStudio parent.
- `engine/assets/router.py::project_dir()`, `resolve_assets()`, `engine/assets/local_worker.py::project_dir()`, dan `engine/assets/stock_worker.py::used_assets_path()` memiliki pola normalisasi serupa.
- Sejumlah command project pada `engine/studio_cli.py` memakai basename sehingga `./demo` dapat berubah menjadi `demo` dan diam-diam mengoperasikan workspace lain. Risiko mencakup pembacaan, penulisan, dan pemetaan aset lintas batas proyek.
- Ini adalah kesimpulan source-level dari path construction. Tidak dilakukan runtime PoC pada perangkat Android nyata untuk finding ini.

### Remediasi terintegrasi

- PR #65 merged ke `main` sebagai `5201824f1f1714c4c579b0005ef73ed2c60d72fb`: https://github.com/vinzhy80/Ghjs/pull/65.
- Modul baru `engine/workspace_paths.py` menyediakan `validate_workspace_name()` dan `get_workspace_path()`. Nama wajib berupa satu komponen path; blank, `.`, `.`, separator, control character, root symlink, dan workspace-child symlink ditolak; canonical parent harus tepat sama dengan workspaces root.
- `studio_cli.get_workspace_dir()`, project-facing CLI commands, Reference DNA, asset router, local worker, dan stock usage ledger menggunakan helper yang sama.
- `cmd_save_reference_dna` dan `cmd_resolve_assets` mengembalikan error terstruktur pada workspace name invalid; tidak melakukan fallback ke basename alias.
- Regression tests pada `tests/test_workspace_paths.py` mencakup path valid, traversal, malformed names, symlink root/child, pencegahan write ke parent, serta pemanggilan Reference DNA/router/local/stock/CLI. Mock lama pada `tests/test_project_metadata_persistence.py` diperbarui agar mem-patch sumber root bersama yang baru.

### Validasi

- Exact PR head: `3a8ae73087e31ee5a8485bbedebf3b5a592d91b5`.
- Push run `48219001386` dan PR run `48219040743`: **SUCCESS 2/2**. Python **244 tests PASS**, Node **78 tests PASS**, Android Kotlin/JVM/instrumentation-source compile **PASS**.
- Post-merge Engine Tests run `48219303256` pada exact merge SHA `5201824f1f1714c4c579b0005ef73ed2c60d72fb`: **SUCCESS 2/2**.
- Tidak ada APK packaging.

### Batas dan status

- Temuan source-level AUD-136 telah diperbaiki, exact-head regression gate lulus, dan post-merge CI lulus.
- Belum dilakukan filesystem symlink/permission fault injection pada Android ARM64 nyata. CI tidak membuktikan perilaku storage perangkat.
- Acceptance Fase 0 tetap tertahan oleh physical-device runtime/FFmpeg/FFprobe, user-driven UI → AI/assets → render → Gallery/MediaStore → playback/delete/restart, serta provider-live zero-cost/billing/quota/fallback.
- Product readiness tetap **NOT READY**; audit deliverable **retired audit scorecard** metrik terpisah. Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**; Fase 1 belum diotorisasi.


### Follow-up — PR #67 shared name contract
- PR #67 juga menyelaraskan engine/media_fetcher.py::_resolve_download_project_dir() ke validate_workspace_name() yang sama; input dengan backslash tunggal atau nested backslash alias ditolak konsisten dengan AUD-136.
- Exact push/PR checks 48222186218 / 48222355070 dan post-merge run 48222656348 SUCCESS 2/2; Python 253, Node 78, Android Kotlin/JVM/instrumentation-source compile PASS.

## 124. Internal yt-dlp egress belum dibatasi pada public-address policy — AUD-137 (P1), PR #66

### Temuan dan risiko
- PR #64 memvalidasi URL awal yt-dlp, tetapi request extractor/redirect/manifest/segment masih memakai request stack yt-dlp. Ini belum menegakkan pemeriksaan public IP pada setiap tujuan jaringan.
- Downloader eksternal dapat memproses protokol selain HTTP(S); mengandalkan pemeriksaan URL awal saja tidak cukup untuk mencegah jalur format tertentu keluar lewat protokol non-HTTP.

### Remediasi terintegrasi
- Tambah `engine/egress_proxy.py`: server proxy lokal sementara hanya bind `127.0.0.1`; setiap HTTP absolute-form request dan HTTPS CONNECT diurai, target dinormalisasi, semua hasil DNS harus publik sesuai shared policy, lalu socket dibuat ke IP yang sudah dipin. Redirect memicu request tujuan baru dan validasi ulang. HTTPS diteruskan sebagai tunnel TLS tanpa interception.
- HTTP hanya port 80; HTTPS CONNECT hanya port 443, mencegah penggunaan proxy sebagai generic TCP CONNECT relay.
- `media_fetcher.py` menjalankan yt-dlp dengan `--ignore-config` + `--proxy`, mengatur `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` (upper/lower), mengosongkan `NO_PROXY`, memaksa native HLS, dan membatasi format ke protocol HTTP/HTTPS, HTTP DASH segments, dan native HLS. Jalur FFmpeg section-download tetap menerima proxy configuration.

### Validasi
- PR #66 exact head `98b850f2060fd164631ec1b4fd32cba985a32eef`; merge `6cffdacba4b0f28a115d05d66f4be85cde7f98d8`.
- Push run `48220729663`, PR run `48220737224`, post-merge run `48221065806`: **SUCCESS 2/2**.
- Python suite **253 tests passed**; Android Kotlin/JVM/instrumentation-source compile **PASS** tanpa APK packaging.
- Tes baru mencakup HTTP forwarding ke validated/pinned IP, HTTPS CONNECT tunnel, private/link-local rejection, redirect target revalidation, nonstandard-port refusal, proxy environment di child process, dan protocol allowlist.

### Batas yang tetap terbuka
- Proxy ini memaksa HTTP(S) pada downloader paths yang dikonfigurasi, tetapi bukan kernel/OS-level firewall, network namespace, atau seccomp sandbox. Direct socket path tak terduga dari kode masa depan tidak dibuktikan mustahil.
- Belum ada physical Android runtime, actual video download, production user UI→provider→render→Gallery E2E, Android MediaStore/System Gallery, atau live provider billing/zero-cost/quota acceptance.
- Product readiness tetap NOT READY; Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 tidak diotorisasi.

## 125. Project media download melaporkan NameError setelah file tersimpan — AUD-138 (P2)

### Temuan source-level
Pada `engine/media_fetcher.py::download()`, setelah file hasil yt-dlp lolos QA dan berhasil disalin ke `workspaces/<project>/assets` atau `audio`, log sukses lama merujuk identifier `project_name`. Identifier tersebut bukan parameter atau variabel lokal fungsi `download()`; nilai project dari CLI tersedia sebagai `opts.project`. Pada jalur dengan `--project`, fungsi dapat menulis file tetapi melempar `NameError` sebelum mengembalikan JSON sukses, sehingga UI/CLI menerima false failure meski file sudah tersimpan.

### Remediasi terintegrasi
- PR #66 merged ke `main` sebagai `6cffdacba4b0f28a115d05d66f4be85cde7f98d8`: https://github.com/vinzhy80/Ghjs/pull/66.
- Log sukses memakai `opts.project`.
- Regression di `tests/test_media_fetcher_download_isolation.py` menjalankan fake yt-dlp dengan `--project demo`, memastikan output tersimpan pada `workspaces/demo/assets`, bytes sesuai, dan JSON memuat `status=ok`, `project=demo`, serta `projectFile`.

### Validasi
- Exact PR head `98b850f2060fd164631ec1b4fd32cba985a32eef`; push run `48220729663` dan PR run `48220737224` **SUCCESS 2/2**.
- Python **253 tests PASS**, Node **78 tests PASS**, Android Kotlin/JVM/instrumentation-source compile **PASS**.
- Post-merge run `48221065806` pada exact main SHA `6cffdacba4b0f28a115d05d66f4be85cde7f98d8` **SUCCESS 2/2**.

### Batas dan status
- Fake-downloader regression membuktikan command contract, file copy dan JSON result secara deterministic; belum membuktikan network/media provider live, output video sungguhan, Android storage, Gallery/MediaStore atau UI E2E.
- AUD-138 source defect dan regression gate ditutup. Fase 0 tetap IN PROGRESS / NOT ACCEPTED karena hard gates lain belum lulus.
- Product readiness tetap **NOT READY**; audit deliverable **retired audit scorecard** terpisah. Fase 1 belum diotorisasi; tidak ada APK packaging.


## 126. Requested media project workspace missing is silently treated as download success — AUD-140 (P2)

### Temuan source-level
Pada baseline main sebelum PR #68, media_fetcher.download() hanya melakukan project copy bila _resolve_download_project_dir(opts.project) mengembalikan Path. Jika root workspaces atau project yang diminta tidak ada, helper mengembalikan None; unduhan tetap masuk shared Library, lalu command mengembalikan JSON status=ok dengan projectFile=null. Jika workspace hilang saat unduhan berjalan, hasil yang sama bisa terjadi. Dengan demikian tujuan project yang diminta tidak pernah menerima file, tetapi UI/CLI mendapat sinyal sukses.

### Remediasi terintegrasi — PR #68
- PR #68 merged ke main sebagai dcfa6c3828fbca1a4cc01dc4238a13082266ac96: https://github.com/vinzhy80/Ghjs/pull/68.
- Jika --project diberikan, workspace diperiksa sebelum cache/yt-dlp setup dan sebelum network download. Root atau project yang hilang menyebabkan ValueError yang jelas; tidak ada unduhan dimulai.
- Workspace diperiksa ulang setelah download dan sebelum copy. Jika project dihapus selama pekerjaan, fungsi mengembalikan RuntimeError eksplisit dan tidak mengirim JSON sukses; file hasil download yang sudah ada di Library dipertahankan.
- Jalur project valid tetap melakukan temporary copy, verifikasi ukuran, atomic replace, lalu projectFile success.

### Validasi
- Exact PR head f55a9136af0991354a00af93f4f4f8f677e9be36.
- Push run 48223048775 dan PR run 48223105905: SUCCESS 2/2.
- Post-merge Engine Tests run 48223405187 pada exact main SHA dcfa6c3828fbca1a4cc01dc4238a13082266ac96: SUCCESS 2/2.
- Python 255 tests PASS, Node 78 tests PASS, Android Kotlin compile, JVM tests dan instrumentation-source compile PASS.

### Batas dan status
- Regression membuktikan deterministic CLI contract saat workspace missing/deleted; belum dilakukan live media provider download pada Android nyata atau UI-driven end-to-end acceptance.
- AUD-140 source fix dan regression gate terintegrasi. Phase 0 tetap IN PROGRESS / NOT ACCEPTED sampai hard gates perangkat/provider/E2E lulus.
- Product readiness NOT READY; audit scorecard retired terpisah; Phase 1 belum diotorisasi; tidak ada APK packaging.


## 127. Legacy router gagal menyusun pesan saat semua provider habis — AUD-141 (P2)

### Temuan source-level
Pada baseline `main@5021582745a4dac7bf87c99843d7ce49b2558f12`, `engine/router.py::route_call()` menggunakan identifier `diff` dan `earliest_str` pada jalur akhir setelah seluruh kandidat provider selesai dicoba. Keduanya tidak pernah didefinisikan. Saat seluruh key sudah cooldown, atau seluruh request provider gagal lalu membuat cooldown, jalur yang seharusnya mengembalikan pesan retry justru melempar `NameError`. Pengguna kehilangan alasan kegagalan dan waktu retry yang seharusnya ditampilkan.

### Remediasi terintegrasi — PR #69
- PR #69 merged ke `main` sebagai `394138ee6ac07cedb685ca5e22519c6584d9c6c7`: https://github.com/vinzhy80/Ghjs/pull/69.
- Menghapus snapshot cooldown awal yang tidak digunakan. Setelah kandidat habis, router membaca ulang status provider dari state terbaru, menghitung deadline cooldown terdekat, dan melaporkan retry delay yang dibatasi secara aman.
- Bila tidak ada deadline cooldown yang dapat dibuktikan, router mengembalikan error eksplisit bahwa seluruh percobaan gagal/tidak tersedia, bukan menyatakan semua provider cooldown.
- Kontrak `RuntimeError` untuk caller terstruktur dan exit code 42 untuk CLI tetap dipertahankan.

### Regression dan validasi exact-head
- Exact PR head: `eb44ece1e95cfc03de3bc5b471cbe53ba4df7786`.
- Dua tes regresi pada `tests/test_legacy_router_free_policy.py`: seluruh key telah cooldown sebelum pemanggilan; provider gagal pada pemanggilan saat ini dan membuat cooldown baru.
- Push Engine Tests run `48244746283`: **SUCCESS** — Python **257 tests PASS**, Node **78/78 PASS**, Android Kotlin/JVM/instrumentation-source compile **PASS**.
- Pull-request Engine Tests run `48244752494`: **SUCCESS** — Python **257 tests PASS**, Android Kotlin/JVM/instrumentation-source compile **PASS**.
- Merge commit: `394138ee6ac07cedb685ca5e22519c6584d9c6c7`. Post-merge Engine Tests run `48245109402` sedang berjalan pada saat catatan ini ditulis; jangan menandainya selesai sebelum kedua job success.

### Batas dan status fase
- AUD-141 ditutup pada level source + regression/exact-head CI. Tidak ada live provider request, pemeriksaan billing/kuota akun nyata, atau pengujian perangkat Android dalam PR ini.
- Phase 0 tetap **IN PROGRESS / NOT ACCEPTED**. Product readiness **NOT READY**; audit deliverable **retired audit scorecard** tetap metrik terpisah. Phase 1 belum diotorisasi. Tidak ada release APK packaging.


## 128. Legacy router mengabaikan kerusakan dan kegagalan simpan ledger cooldown — AUD-142 (P1)

### Temuan source-level
Pada baseline `main@5f7652f4feebe04968c0bd7c7b86f22195df2c41`, `engine/router.py::load_state()` mengembalikan state kosong jika file `quota_state.json` yang sudah ada gagal dibaca/di-parse atau root bukan object. Akibatnya cooldown dan `last_call_ts` yang sebelumnya tersimpan dapat hilang diam-diam; router melanjutkan seolah-olah tidak ada rate-limit/cooldown sebelumnya. `save_state()` juga menelan semua exception saat write/replace. Caller `enforce_pacing()` dan `mark_key_cooldown()` lalu melanjutkan seolah-olah state benar-benar tersimpan. `engine/director.py` mengimpor dan memanggil `route_call()` untuk repair JSON dan request planning, jadi ini bukan hanya helper yang tidak digunakan.

### Remediasi terintegrasi — PR #70
- PR #70 merged ke `main` sebagai `8ea642c17c4174978c689812e7c352302844d072`: https://github.com/vinzhy80/Ghjs/pull/70.
- Empty default hanya dibuat ketika ledger memang belum ada. File existing yang corrupt, tidak terbaca, atau memiliki provider/key schema invalid kini menghasilkan error fail-closed dan byte sumber dipertahankan.
- State fields yang dikonsumsi router divalidasi: provider records, key map/records, `last_call_ts`, dan `cooldown_until`; nilai timestamp harus numerik dan finite.
- Writer memakai temporary file unik di direktori yang sama, flush + fsync, lalu atomic replace. Temporary file dibersihkan pada kegagalan; write/replace failure menghasilkan RuntimeError sehingga caller menghentikan request.

### Regression dan validasi exact-head
- Exact PR head: `8f5a408f3dc47dabe51bdc80d67ff86b7ca7b23a`.
- Enam regresi baru mencakup missing ledger default, corrupt ledger preservation, nested schema rejection, successful atomic save/no temp leftovers, failed atomic replace with last-good bytes preserved, dan pacing write failure abort-before-provider-call.
- Push Engine Tests run `48245664568`: **SUCCESS** — Python **263 tests PASS**, Node **78/78 PASS**, Android Kotlin/JVM/instrumentation-source compile **PASS**.
- Pull-request Engine Tests run `48245697255`: **SUCCESS** — Python **263 tests PASS**, Android Kotlin/JVM/instrumentation-source compile **PASS**.
- Merge SHA: `8ea642c17c4174978c689812e7c352302844d072`. Post-merge Engine Tests run `48246046019` pada exact merge SHA **SUCCESS 2/2**: Python **263 tests PASS**, Node **78/78 PASS**, Android Kotlin compile, JVM unit tests, dan instrumentation-source compile **PASS**.

### Batas dan status fase
- AUD-142 ditutup pada level source + regression/exact-head CI. Belum ada Android storage fault injection atau pengujian concurrent legacy-router processes; legacy state update concurrency belum dinyatakan tertutup oleh PR ini.
- Tidak ada live provider/billing/quota request, physical-device test, full UI production E2E, atau APK packaging dari PR ini.
- Phase 0 tetap **IN PROGRESS / NOT ACCEPTED**. Product readiness **NOT READY**; audit deliverable **retired audit scorecard** metrik terpisah. Phase 1 tidak diotorisasi.


## 129. Legacy router pacing dan cooldown read-modify-write tidak diserialisasi — AUD-143 (P1)

### Temuan source-level
Pada baseline sebelum PR #71, `engine/router.py::enforce_pacing()` membaca `last_call_ts`, menghitung jeda, menunggu, lalu menulis timestamp tanpa lock bersama. Dua thread/proses dapat membaca timestamp identik, keduanya menghitung wait nol, dan mengirim request ke provider yang sama tanpa jarak minimum yang dikonfigurasi. Pola `load_state() → mutate → save_state()` pada `mark_key_cooldown()` juga memungkinkan dua kegagalan provider pada key berbeda saling menimpa saat menulis ledger, meski penulisan file masing-masing atomic. Atomic replace saja tidak mengamankan read-modify-write concurrency.

### Remediasi terintegrasi — PR #71
- PR #71 merged ke `main` sebagai `58f4082626cb07e460e0b7796c21ab4937331aa9`: https://github.com/vinzhy80/Ghjs/pull/71.
- Menambahkan lock file adjacent yang stabil dengan process-local `threading.RLock` dan POSIX `fcntl.flock`; symlink lock ditolak dan lock path harus regular file. Jika cross-process locking tidak tersedia, jalur ini fail-closed.
- `enforce_pacing()` kini mereservasi slot start berikutnya saat berada di dalam lock dan menyimpan timestamp reservasi sebelum melepas lock. Waktu tunggu dilakukan di luar lock agar provider lain tidak ikut tertahan.
- `mark_key_cooldown()` kini menyerialisasi seluruh read-modify-write di bawah lock yang sama agar cooldown key berbeda tidak saling hilang.

### Regression dan validasi exact-head
- Exact PR head: `6b0c40511b9d2d9434b77357629889cf2dbdaa5b`.
- Dua regresi baru: concurrent same-provider pacing calls mereservasi slot berbeda; child process tidak dapat masuk critical section saat parent masih memegang state lock.
- Push Engine Tests run `48246921058`: **SUCCESS** — Python **265 tests PASS**, Node **78/78 PASS**, Android Kotlin/JVM/instrumentation-source compile **PASS**.
- Pull-request Engine Tests run `48247037533`: **SUCCESS** — Python **265 tests PASS**, Android Kotlin/JVM/instrumentation-source compile **PASS**.
- Post-merge Engine Tests run `48247365047` pada exact merge SHA `58f4082626cb07e460e0b7796c21ab4937331aa9`: **SUCCESS 2/2** — Python **265 tests PASS**, Node **78/78 PASS**, Android Kotlin compile, JVM unit tests, instrumentation-source compile **PASS**.

### Batas dan status fase
- AUD-143 ditutup pada level source + regression/exact-head/post-merge CI. Tes proses menggunakan POSIX fork di CI; belum ada stress test multi-worker pada Android nyata atau bukti provider-live/rate-limit dari layanan eksternal.
- Slot pacing dijadwalkan dalam urutan reservasi, tetapi tidak ada klaim jaminan real-time scheduler terhadap penghentian thread arbitrer setelah reservasi. Physical-device, UI-to-provider E2E, Gallery/MediaStore, dan billing/quota acceptance tetap terbuka.
- Phase 0 tetap **IN PROGRESS / NOT ACCEPTED**. Product readiness **NOT READY**; audit deliverable **retired audit scorecard** tetap metrik terpisah. Phase 1 tidak diotorisasi; tidak ada APK packaging.


## 130. Crash recovery activity dijadwalkan ke main looper yang sedang macet — AUD-144 (P2)

### Temuan source-level
Pada `ContentStudioApp.installCrashHandler()`, default uncaught-exception handler mem-post peluncuran `CrashActivity` ke main looper, lalu memanggil `Thread.sleep(600)` dan mematikan proses. Bila exception terjadi pada main thread (jalur crash UI yang paling umum), main looper yang sama sedang menjalankan uncaught-exception handler dan tidak dapat mengeksekusi callback yang baru di-post. Handler kemudian mematikan proses sebelum activity dapat dimulai. `CrashActivity` juga sebelumnya berjalan dalam proses aplikasi yang sama, sehingga layar diagnosa bergantung pada proses yang baru saja gagal.

### Remediasi — PR #72
- PR #72 merged ke `main` sebagai `503e40fd308f4730082e83ff92713624356de010`: https://github.com/vinzhy80/Ghjs/pull/72.
- `CrashActivity` dipindahkan ke proses terisolasi `:crash`. Handler utama memanggil `startActivity()` langsung dari exception handler (dengan NEW_TASK), bukan mem-post ke main looper yang sedang tertahan; sleep 600 ms dihapus.
- `ContentStudioApp` menginisialisasi settings, notification channel, dan crash handler hanya pada proses utama. Proses `:crash` tidak memasang handler yang akan membuka CrashActivity lagi jika layar recovery itu sendiri crash.
- `CrashActivity` tidak lagi menginisialisasi StudioSettings lintas proses; log dibaca dari file aplikasi yang sama.

### Regression dan validasi exact-head
- Exact PR head: `324dab34ec8ae6f3fa5fe28a56f2a75ee53727b0`.
- Tiga unit test memverifikasi main process mendapat crash handler, proses `:crash` tidak memasang recursive handler, dan process name unknown/unrelated tidak dianggap main.
- Push Engine Tests run `48248136949`: **SUCCESS** — Python **265 tests PASS**, Node **78/78 PASS**, Android Kotlin/JVM/instrumentation-source compile **PASS**.
- Pull-request Engine Tests run `48248182995`: **SUCCESS** — Python **265 tests PASS**, Node **78/78 PASS**, Android Kotlin/JVM/instrumentation-source compile **PASS**.
- Post-merge Engine Tests run `48248616653` pada exact merge SHA `503e40fd308f4730082e83ff92713624356de010`: **SUCCESS 2/2** — Python **265 tests PASS**, Node **78/78 PASS**, Android Kotlin compile, JVM unit tests, instrumentation-source compile **PASS**.

### Batas dan status fase
- AUD-144 memperbaiki jalur peluncuran layar diagnostik, bukan akar exception yang menyebabkan aplikasi crash. Belum ada crash injection pada perangkat Android nyata atau bukti bahwa seluruh crash/background-launch scenario akan selalu menampilkan layar; pembatasan background activity launch OS tetap relevan.
- Belum ada physical-device acceptance, full UI→provider→asset→render→Gallery/MediaStore E2E, atau provider-live billing/quota/fallback dari PR ini. Tidak ada APK packaging.
- Phase 0 tetap **IN PROGRESS / NOT ACCEPTED**. Product readiness **NOT READY**; audit deliverable **retired audit scorecard** tetap metrik terpisah. Phase 1 tidak diotorisasi.


### Historical checkpoint after PR #72 — 2026-12-09

- Baseline dokumentasi main: `d1933bfcb5189f432c2efd1d91cb132cef2c5662`; source merge PR #72: `503e40fd308f4730082e83ff92713624356de010`.
- PR #69–#72 telah di-merge. Post-merge Engine Tests run `48248616653` lulus: Python 265, Node 78, Android Kotlin compile, JVM tests, instrumentation-source compile.
- Hasil CI tersebut tidak menutup acceptance perangkat nyata, FFmpeg/FFprobe Android, UI E2E, MediaStore, restart, atau provider-live.
- Fase 0 tetap IN PROGRESS / NOT ACCEPTED. Seluruh scorecard numerik dihentikan. Fase 1 belum diotorisasi; APK ditunda.


## 131. Bridge startup meneruskan proses setelah asset gagal disalin — AUD-145 (P1)

### Temuan source-level
Pada `LinuxRuntimeManager.copyAssetToHome()`, file script Bridge disalin langsung dengan `FileOutputStream(destFile)`, yang men-truncate file tujuan sebelum salinan selesai. Storage penuh, input stream gagal, atau proses terhenti dapat meninggalkan script Bridge parsial dan menghapus salinan last-good. Selain itu, `startBackgroundNodeServers()` menangkap kegagalan sinkronisasi enam asset wajib hanya sebagai peringatan lalu tetap menjalankan Node. Dengan campuran versi/script parsial, Bridge dapat gagal boot atau runtime tampak melanjutkan startup tanpa seluruh aset yang diperlukan. Kegagalan `ProcessBuilder.start()` juga sebelumnya dapat keluar sebagai exception tak tertangani dari pemanggil lifecycle.

### Remediasi — PR #73
- PR #73 merged ke `main` sebagai `23d04adda2c199a7bb1a619013b92312bc1fc150`: https://github.com/vinzhy80/Ghjs/pull/73.
- Helper `AtomicAssetCopier` menulis ke temporary file unik di direktori yang sama, flush + fsync, menolak asset kosong, lalu rename ke tujuan. Gagal membaca/menulis/rename tidak mengubah file last-good; temporary file dibersihkan.
- Enam asset Bridge wajib disinkronkan sebelum Node dapat dijalankan. Error sinkronisasi mengembalikan false dan membuat setup menampilkan kegagalan, bukan menurunkan status menjadi warning dan meneruskan startup.
- Kegagalan `ProcessBuilder.start()` kini ditangani sebagai runtime start failure: status server false, error dicatat, dan caller menerima false tanpa exception bocor.

### Regression dan validasi exact-head
- Exact PR head: `ff2ee4cb30554a5c8924292500e58a0e9b9b4738`.
- Empat JVM regression tests: atomic replacement success/cleanup; rename failure mempertahankan last-good; empty asset ditolak; input-stream failure mempertahankan last-good dan membersihkan temp.
- Exact push Engine Tests run `48249852102`: **SUCCESS** — Python **265/265**, Node **78/78**, Android Kotlin/JVM/instrumentation-source compile **PASS**.
- Exact PR Engine Tests run `48249858769`: **SUCCESS** — Python **265/265**, Node **78/78**, Android Kotlin/JVM/instrumentation-source compile **PASS**.
- Merge SHA: `23d04adda2c199a7bb1a619013b92312bc1fc150`. Post-merge Engine Tests run `48250243890` pada exact merge SHA selesai **SUCCESS** — Python 265, Node 78, Kotlin compile, JVM unit tests, instrumentation-source compile.

### Batas dan status fase
- AUD-145 memperbaiki publikasi asset dan source-level startup failure. Belum dilakukan fault injection ruang penyimpanan penuh/permission/filesystem pada Android ARM64 nyata, Bridge restart runtime pada perangkat, atau user-driven E2E.
- Tidak ada physical-device acceptance, live provider/billing/quota/fallback, atau APK packaging dari PR ini.
- Phase 0 tetap **IN PROGRESS / NOT ACCEPTED**. Acceptance perangkat nyata, alur UI penuh, Gallery/MediaStore, dan provider-live belum terbukti. Phase 1 tidak diotorisasi.


## 132. Verifikasi post-merge AUD-145 / PR #73 — 2026-12-09

- Exact PR head `ff2ee4cb30554a5c8924292500e58a0e9b9b4738`; exact-head push/PR Engine Tests `48249852102` dan `48249858769`: SUCCESS.
- Merge SHA `23d04adda2c199a7bb1a619013b92312bc1fc150`; post-merge run `48250243890`: SUCCESS pada merge SHA yang sama.
- Kedua job lulus: Python 265 tests, Node 78 tests, Android Kotlin compile, JVM unit tests, instrumentation-source compile.
- AUD-145 ditutup pada level source + regression CI. Fault injection storage dan Bridge restart pada Android ARM64 nyata belum dilakukan.
- Phase 0 IN PROGRESS / NOT ACCEPTED. Device/runtime, full UI production E2E, Gallery/MediaStore, restart recovery, dan zero-cost provider live tetap acceptance gate terbuka. Phase 1 tidak diotorisasi; APK ditunda.


## 133. PR #74–#78 and acceptance execution evidence — 2026-12-09

### Merged source remediation
- PR #74: setup retry and Bridge lifecycle guard; exact-head CI `48251106101` SUCCESS.
- PR #75: Gallery open/playback, confirmed deletion, MediaStore video export, and expanded Android physical acceptance tests. Exact-head push/PR CI `48252560385` / `48252573781` and post-merge main CI `48252921241` SUCCESS.
- PR #76: OpenRouter live free-model acceptance harness, including price catalog, live response, actual generation cost, quota, and model fallback candidates. Post-merge CI `48252096539` SUCCESS.
- PR #77: Termux bootstrap health validation for executable core tools, apt configuration, dpkg state, and private-prefix symlink resolution. Post-merge CI `48252275866` SUCCESS.
- PR #78: authoritative OpenRouter generation ID for billing evidence. Exact-head CI `48252799124` / `48252812741` and post-merge main CI `48253150073` SUCCESS.
- Product-source baseline latest merge: `0cdf14e6f444caaba49cd32bf9d40b256b89222b`.

### Physical/provider workflow attempts
- Android physical acceptance run `48252981548` failed at preflight because secret `FIREBASE_SERVICE_ACCOUNT_JSON` and variable `FIREBASE_PROJECT_ID` are absent. No device was provisioned; no ARM64, FFmpeg/FFprobe, Gallery, MediaStore, or restart test executed.
- OpenRouter live acceptance run `48253172692` failed at preflight because secret `OPENROUTER_API_KEY` is absent. No provider request, generation billing, quota, or fallback result exists.
- These are missing credential configuration, not passing or failing runtime test cases. Do not claim acceptance until the workflows run successfully and their artifacts are inspected.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; release APK deferred. Numeric progress/readiness scorecards remain retired.


## 134. PR #79 and live zero-cost provider evidence — 2026-12-09

### Source and CI
- PR #79 merged to main as `467f3c9815f35fff9bedee5ae496a5a2739d9961`.
- Fixes the Android Test Lab workflow's missing push-event input defaults (`akita` / Android 35), rejects empty targets, adds a regression test, and ensures Engine Tests run when workflow definitions change.
- Exact PR CI `48309921686` SUCCESS; post-merge main CI `48310311319` SUCCESS.

### Physical-device acceptance
- Android acceptance run `48252981548`, attempt 2, now reads Firebase credentials and project ID successfully. Android SDK install, Termux ARM64 bootstrap download + SHA-256 verification, app and instrumentation debug APK builds, Google Cloud auth, and gcloud setup all pass.
- Firebase Test Lab then returns HTTP 403 `Not authorized for project` while accessing the environment catalog. No physical device was allocated and no instrumentation test started; therefore no device-side FFmpeg/FFprobe, Gallery/MediaStore, UI flow, or restart acceptance is claimed.
- External blocker: grant the workflow service-account principal the required Test Lab permissions on a dedicated QA project and enable the Testing API. With Firebase's default results bucket via gcloud, Google documents `roles/editor` on that dedicated project; with a user-owned results bucket, Firebase Test Lab Admin plus Firebase Analytics Viewer is the narrower documented role pair. Do not grant Editor to production.

### Live free-provider acceptance
- Live run `48310129918` SUCCESS on an actual OpenRouter request.
- Provider selected `liquid/lfm-3-1.7b:free` from an advertised three-model fallback chain; all candidates had zero prompt/completion catalog prices.
- Actual response `usage.cost = 0`; report `generation_cost_usd = "0"`; 128 total tokens; non-empty answer. The API key remained on the free tier and usage/limit remained unchanged before/after. No paid model was selected or attempted.
- PR #80 contains the verifier correction and regression tests: zero paid-spend remaining no longer blocks a real :free request; direct actual `usage.cost` is preferred and generation stats are queried only if missing; returned model must be in the verified :free candidate list; HTTP 402/nonzero cost/paid model are hard failures. Exact-head CI is running; do not consider merge complete until the newest head passes.

### Current phase decision
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Live free-provider evidence is now available, but physical-device acceptance and full user-driven app flow remain blocked/unverified.
- Phase 1 remains unauthorized. Release APK packaging remains deferred. Numeric progress and readiness scorecards remain retired.


## 135. PR #80 merged; zero-cost provider verified; device IAM remains open

- PR #80 merged to main as `817cedf6f639f2dc43595d7e958c54191a9584d6`.
- Exact-head CI run `48310683364` and post-merge main CI run `48311122681` both completed SUCCESS: Python syntax/unit tests, Kotlin compile, Android JVM unit tests, and instrumentation-source compile. No APK packaging.
- Provider live acceptance run `48310129918` passed with selected model `liquid/lfm-3-1.7b:free`, actual response `usage.cost=0`, nonempty response, 128 tokens, and unchanged zero usage/quota on the free tier. The verifier now fails closed unless the selected model is one of the verified zero-price `:free` candidates; HTTP 402 and nonzero actual cost remain failures. No paid fallback is possible.
- PR #79 merged as `467f3c9815f35fff9bedee5ae496a5a2739d9961`; Test Lab push-triggered device defaults are nonempty and regression-tested. Exact-head and post-merge CI succeeded.
- Android physical Test Lab attempt `48252981548`, attempt 2, passed credential/target validation, SDK setup, bootstrap ARM64 download+hash verification, QA app and instrumentation APK build, Google auth, and gcloud setup. It failed before device allocation with HTTP 403 `Not authorized for project` on project `constu-b3b10`. No real-device instrumentation was run.
- Owner-side IAM/API work remains required: enable Testing API and authorize the CI service-account principal on the dedicated QA project. Firebase default results bucket via gcloud requires Editor scoped only to that isolated QA project; a user-owned results bucket supports narrower Firebase Test Lab Admin + Firebase Analytics Viewer roles. Never grant Editor on production.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Physical-device FFmpeg/FFprobe, full UI-driven AI→assets→render→Gallery/MediaStore flow, playback/delete/retry, and restart/recovery remain unverified. Phase 1 unauthorized; release APK deferred.

 
## 136. AUD-146 — Bootstrap symlink manifest path rejects safe `./` prefix (2026-12-09)

### Temuan terkonfirmasi pada perangkat fisik
- Firebase Test Lab Android Physical Device Acceptance run `48313945785`, attempt 3, menjalankan matrix `7099146439733329341` pada `akita-35-en-portrait`.
- JUnit `test_result_1.xml`: `test00_cleartextPolicyAllowsOnlyLocalBridgeLoopback` PASS; `test01_bootstrap_real_render_ffprobe_and_publish_to_gallery`, `test02_gallery_and_rendered_file_survive_app_process_restart`, dan `test03_bridge_process_restart_recovers_persisted_gallery_output` FAIL dengan pesan identik: `Segmen traversal ditolak dalam arsip bootstrap: ./etc/apt/trusted.gpg.d/thunder-coding.gpg`.
- Inspeksi asset bootstrap yang benar-benar dikemas dalam APK membuktikan `SYMLINKS.txt` berisi link path relatif dengan prefix `./`, termasuk `./etc/apt/trusted.gpg.d/thunder-coding.gpg`. Kegagalan terjadi pada `resolveSymlinkPath()` yang memakai `resolveArchiveEntryPath()`; bukan karena file ZIP utama memiliki path traversal.
- Ini satu akar masalah yang menggagalkan tiga test bergantung-bootstrap. FFmpeg/FFprobe, Bridge render, Gallery, MediaStore, dan restart belum dieksekusi sehingga status fungsionalnya belum dapat dinilai dari run tersebut.

### Remediasi dan regresi
- PR #81 pada branch `fix/bootstrap-zip-dot-paths-20261209`: mengizinkan segmen current-directory `.` yang aman, sambil tetap menolak setiap segmen parent `..`, path absolut/drive, backslash, NUL, dan canonical path yang keluar dari staging root. Canonical containment tetap menjadi batas akhir.
- Menambahkan regresi untuk path manifest Termux yang persis, segmen `.` di tengah path, path direktori, serta traversal yang diawali `./`.
- Exact-head Engine Tests run `48319834486` pada commit `fc2000d23386715b85b052288a077cafba505ef6`: SUCCESS — Python/unit, Node syntax/auth contract, Android Kotlin compile, JVM unit tests, dan instrumentation-source compile. Tidak ada release APK packaging.
- Physical-device retest pada branch QA terpisah: run `48320408445`, commit `3e007563ec5f618d4fff0a5d44a51128e02f2cc1`; saat checkpoint ini dicatat, build QA debug/test APK sedang berlangsung dan hasil perangkat belum tersedia.

### Status dan batas penerimaan
- Remediasi source dan regression CI untuk AUD-146 lulus pada exact head PR #81; integrasi ke main dan validasi perangkat masih menunggu.
- Tidak ada klaim bahwa FFmpeg/FFprobe, Bridge render, Gallery/MediaStore, playback/delete, atau restart sudah lulus.
- Phase 0 tetap **IN PROGRESS / NOT ACCEPTED**. Phase 1 tetap belum diotorisasi; APK rilis tetap ditunda.


## 137. Android Gallery Bridge response contract mismatch — AUD-147 (P1)

### Bukti pada perangkat nyata
- Firebase Test Lab run `48392269988` menjalankan acceptance pada perangkat ARM64 Android 35. Bootstrap/runtime, Node/Python, FFmpeg/FFprobe, dan Bridge render berjalan sampai refresh Gallery.
- JUnit menunjukkan `test01_bootstrap_real_render_ffprobe_and_publish_to_gallery` gagal pada refresh Gallery dengan pesan `Struktur respons Gallery dari Bridge tidak valid`. `test02` dan `test03` kemudian gagal secara berantai karena test pertama belum menulis bukti render yang diperlukan untuk uji restart.
- Kontrak aktual Bridge `/api/gallery/tree` mengirim properti `general` sebagai array. Parser Android lama hanya menerima object yang berisi `items` array. Kegagalan bukan berasal dari FFmpeg/FFprobe; output render sudah mencapai tahap Gallery refresh.

### Remediasi — PR #82
- Parser Android kini menerima format array Bridge saat ini dan format object-envelope legacy tanpa mengosongkan atau menolak Gallery. Mapping dipusatkan di `GalleryGeneralResponseContract`.
- Regression JVM tests mencakup current array payload, legacy object payload, empty array, dan metadata opsional tidak valid.
- Exact source head `688915b21b03b999c40869d12cca189e50008b26`: Engine Tests `48397177261` dan `48397187997` SUCCESS; Python 276/276, Node/auth contract 78/78, Android Kotlin production compile, JVM unit tests, dan instrumentation-source compile SUCCESS.

### Batas penerimaan
- Retest sesudah Gallery fix belum memperoleh perangkat: Firebase Test Lab runs `48394353849` dan `48395932272` ditolak sebelum allocation dengan `TEST_QUOTA_EXCEEDED`. Keduanya bukan test runtime gagal; tidak ada JUnit/device execution.
- AUD-147 berstatus source + deterministic CI validated, belum physical-device re-accepted. Phase 0 tetap IN PROGRESS / NOT ACCEPTED.

## 138. PIP vendored CA symlink tertinggal pada prefix Termux lama — AUD-148 (P2)

### Temuan source dan runtime
- Pengujian/log perangkat menunjukkan PIP tidak dapat membuka CA bundle vendored `pip._vendor.certifi` ketika memproses HTTPS. Inspeksi paket Termux menunjukkan `cacert.pem` dapat berupa symlink absolut ke CA bundle di prefix Termux asli.
- Paket APT diekstrak dan disalin ke private prefix Content Studio. Tanpa relokasi, absolute symlink tetap menunjuk ke `/data/data/com.termux/files/usr`, bukan prefix privat aplikasi; file CA tidak dapat dibaca sehingga operasi PIP seperti instalasi `edge-tts` tidak dapat mengandalkan TLS CA store yang benar.

### Remediasi — PR #82
- Ditambahkan helper relokasi symlink terbatas: hanya target yang sama dengan atau berada di bawah Termux prefix asal dipetakan ke app-private prefix; target di luar prefix dibiarkan; target dengan segmen `..` ditolak.
- Helper yang sama digunakan setelah ekstraksi paket Node/Python/PIP dan FFmpeg/FFprobe. Kegagalan relokasi/ekstraksi menghentikan setup secara eksplisit; tidak lagi hanya dicatat lalu melanjutkan dengan runtime parsial.
- JVM regression tests mencakup pemetaan target, preservation link di luar prefix, penolakan traversal, dan urutan relokasi sebelum verifikasi executable. Physical instrumentation menambahkan verifikasi `pip._vendor.certifi.where()` dapat dimuat oleh OpenSSL `SSLContext`.
- Exact source head `688915b21b03b999c40869d12cca189e50008b26`: Engine Tests runs `48397177261` dan `48397187997` SUCCESS, termasuk JVM unit tests dan instrumentation-source compile.

### Batas penerimaan
- Relokasi symlink dan PIP TLS check belum berjalan ulang pada perangkat fisik setelah perbaikan. Firebase retest `48394353849` dan `48395932272` terhalang `TEST_QUOTA_EXCEEDED` sebelum test dimulai.
- AUD-148 berstatus source + deterministic CI validated, menunggu bukti perangkat. Jangan menyatakan PIP/edge-tts HTTPS sudah berhasil di Android sebelum assertion instrumentation memiliki hasil JUnit PASS.

## 139. Status acceptance gabungan PR #82 — 10 December 2026

- PR #82 menggabungkan remediasi AUD-146 (safe `./` manifest path), AUD-147 (Gallery response shape), dan AUD-148 (private-prefix package symlink/CA path) dalam satu branch. PR #81 ditutup sebagai superseded setelah source/test uniknya dimasukkan ke PR #82.
- Exact product-source commit `688915b21b03b999c40869d12cca189e50008b26` memiliki dua Engine Tests run SUCCESS: Python 276/276, Node/auth contract 78/78, Android Kotlin compile, JVM unit tests, instrumentation-source compile.
- QA branch head `1d5b7c3fa16f76264c27254c76260a670a68a27b` telah menghasilkan debug/instrumentation APK, tetapi retest Test Lab tidak menjalankan device test karena `TEST_QUOTA_EXCEEDED`.
- Tidak ada klaim acceptance Gallery/MediaStore/playback/delete/restart atau PIP TLS pasca-fix. Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**; Fase 1 unauthorized; release APK ditunda.


## 140. Integrasi PR #82/#83 dan sisa acceptance — 2026-12-10

### Perubahan produk yang sudah masuk baseline

- PR #82 merged pada `60deb6f9ede7f873eec10eb5934cebe5a483548e`: safe `./` di symlink manifest Termux; relokasi absolute symlink paket APT dari prefix Termux asal ke prefix privat aplikasi; fail-closed saat ekstraksi/instalasi paket dan setup; serta parser Android untuk bentuk respons Gallery saat ini (array) dan envelope legacy.
- Post-merge Engine Tests PR #82 run `48438322817` selesai SUCCESS. Job Python/Node dan job Android Kotlin production compile, JVM unit tests, serta instrumentation-source compile semuanya lulus.
- PR #83 merged pada `cf49ce60088f1a51779977d253939fca0102af23`: render state transition kini menulis candidate snapshot secara durable sebelum memublikasikan state baru ke memori. Jika manifest tidak dapat ditulis, kegagalan akhir tetap terlihat pada Bridge aktif dengan penanda `persistence_error`; pada restart, job yang gagal dipersist sebagai interrupted tetap dimasukkan ke state hasil recovery, bukan disamarkan sebagai `idle`.
- Tiga regression tests baru menginjeksikan `ENOSPC`: transisi state yang gagal tidak mengubah state durable/in-memory; terminal failure tetap terlihat pada proses aktif; dan restart recovery mempertahankan status interrupted saat write gagal serta dapat retry ketika storage pulih.
- Exact PR #83 head `716173fb479b601a97da6dbbcd951defb3dc2332`: push run `48439033387` dan PR run `48439390932` keduanya SUCCESS, mencakup Python/Node, Kotlin compile, JVM unit tests, serta instrumentation-source compile.
- Post-merge Engine Tests PR #83 run `48439674485` pada merge SHA `cf49ce60088f1a51779977d253939fca0102af23`: Python/Node SUCCESS; job Android compile masih IN PROGRESS saat checkpoint ini dicatat. Status lengkap pascamerge wajib diperbarui setelah job tersebut selesai.
- PR #82 dan #83 sudah merge; pencarian PR terbuka menunjukkan tidak ada PR produk yang masih menunggu integrasi. Tidak ada release APK packaging.

### Rekonsiliasi branch historis

- Kandidat `phase-0/final-residual-fixes-20261208` dibandingkan langsung terhadap main terbaru. ChatController main memiliki penyimpanan attachment gagal untuk retry dan mempertahankan pesan sebelumnya saat retry, sedangkan kandidat lama tidak memiliki perubahan tersebut; kandidat ditolak sebagai sumber cherry-pick/merge wholesale karena berisiko mengembalikan perilaku yang lebih lama.
- Tes `tests/test_chat_history_persistence.py` pada kandidat dan main memiliki blob yang sama. Implementasi atomic `save_chat_history()` juga ada pada main; tidak perlu mengambil ulang patch lama.
- Branch `phase-0/remediate-aud-123-validation` tidak diperlukan untuk merge ulang: final FFprobe validation, video/audio stream presence, duration, pending-output transaction, rollback, dan partial-output cleanup sudah berada pada pipeline main. Tes kandidatnya bergantung pada nama/fungsi dari implementasi lama dan tidak sesuai sebagai regression test bagi source main saat ini.
- Branch lama tetap arsip; tidak ada branch dihapus. Perbandingan graph ahead/behind tidak diperlakukan sebagai ukuran patch unik setelah squash merge.

### Acceptance yang masih terbuka

- Perangkat Android fisik belum di-accept ulang setelah fix PR #82. Retest terakhir yang diketahui berhenti sebelum alokasi perangkat akibat `TEST_QUOTA_EXCEEDED`; tidak ada hasil JUnit pasca-fix untuk Bootstrap PIP CA, Gallery/MediaStore, playback/delete, atau restart.
- Suite instrumentasi saat ini membuat fixture QA/project secara langsung dan menjalankan Bootstrap/runtime → FFmpeg/FFprobe → Bridge render → Gallery/MediaStore → playback/delete → app/Bridge restart. Ini bukan pengujian user-driven lengkap dari Chat UI → provider AI live → script/scenes → source/generate assets → TTS/audio → render → Gallery.
- Satu request OpenRouter zero-cost run `48310129918` tetap menjadi bukti provider smoke test: actual usage cost `0`, respons tidak kosong, dan kuota free tidak berubah. Ini tidak membuktikan full app flow atau semua kondisi provider/region/quota/fallback.
- Akses Android Test Lab masih dibatasi hasil kuota yang tercatat; jangan mengulang run beruntun selama quota habis. Perangkat ARM64 melalui USB dapat menjadi jalur QA alternatif, tetapi belum ada bukti eksekusi dari jalur itu pada checkpoint ini.
- Status Fase 0: **IN PROGRESS / NOT ACCEPTED**. Fase 1 belum diotorisasi. APK rilis tetap ditunda. Tidak ada skor/persentase kemajuan.

### Gerbang kerja berikutnya

1. Tutup verifikasi post-merge run `48439674485` pada exact main source SHA.
2. Jalankan ulang physical-device acceptance hanya saat Test Lab quota tersedia atau perangkat ARM64 nyata tersedia; simpan dan periksa JUnit/logcat, bukan hanya status workflow.
3. Tambahkan acceptance untuk interaksi Chat UI yang sesungguhnya dan rantai user flow lengkap hingga output tersimpan; gunakan provider gratis yang benar-benar diverifikasi, tanpa fallback berbayar.
4. Perbaiki seluruh kegagalan baru berdasarkan bukti runtime, lalu ulangi regresi pada baseline gabungan.
5. Tinjau matriks semua acceptance criteria Fase 0 satu per satu sebelum mengusulkan penutupan fase.


## 141. AUD-149 — channel, pattern, dan cross-session memory dapat melaporkan sukses tanpa persistensi durable — 10 December 2026

### Temuan dan dampak
- Jalur fallback Master CLI untuk Channel DNA serta mutasi global/project Memory dapat mengabaikan hasil boolean penulisan JSON atau memperlakukan data JSON corrupt sebagai data kosong. Dalam kondisi storage penuh, permission gagal, symlink, atau file rusak, operasi berisiko terlihat berhasil padahal nilai baru tidak tersimpan atau data lama hilang.
- Mutasi Bridge untuk channel, Living Patterns, serta global/project Memory juga perlu memastikan pembacaan dan penulisan gagal secara eksplisit. UI tidak boleh menerima status sukses atau UI sync jika penyimpanan gagal.
- Path Memory global harus konsisten antara Bridge dan Master CLI; sumber kebenaran yang dipakai adalah `ContentStudio/.cache/user_preferences.json`.

### Remediasi terintegrasi — PR #84
- PR #84 merged ke `main` sebagai `3eb51fc600014ccd663871d01c16d4b82d943f29`.
- Bridge memakai pembaca JSON ketat yang membuka file dengan `O_NOFOLLOW`, memeriksa file reguler melalui `fstat`, membedakan file yang benar-benar tidak ada dari korupsi/IO error, dan menolak root/entry yang tidak sesuai skema.
- Bridge memublikasikan file melalui temporary file unik di direktori yang sama, flush/fsync, lalu atomic rename. Kegagalan penulisan mengembalikan error HTTP eksplisit dan tidak mengubah file last-good.
- Channel DNA, Living Patterns, dan global/project Memory memakai helper persistence yang sama. GET tidak mengubah data rusak menjadi daftar kosong. POST/DELETE/PATCH tidak mengembalikan status sukses atau memancarkan UI sync palsu ketika penulisan gagal.
- Master CLI menambahkan strict no-follow JSON reader, list-schema validation, dan wrapper penulisan yang melempar error jika fungsi atomic write gagal. Fallback channel dan operasi Memory hanya mengeluarkan UI sync setelah hasil penyimpanan terkonfirmasi.
- Global Memory CLI dan Bridge kini memakai lokasi file yang sama: `ContentStudio/.cache/user_preferences.json`.

### Regresi dan validasi
- Regression suite Bridge menguji missing/corrupt/symlinked catalog, gagal atomic rename pada channel/pattern/global/project Memory, serta preservasi byte dari data last-good.
- Regression Python menguji strict read, malformed list entry, symlink rejection, fallback Channel create, Memory mutation, kegagalan write, dan larangan UI sync palsu.
- Exact PR #84 head `6875bbf871cc58a70d1bb717a0a313c88f540ce9`: push run `48441781072` dan PR run `48441790946` keduanya SUCCESS. Python **285/285**, Node/Bridge **89/89**, Android Kotlin production compile, JVM unit tests, dan instrumentation-source compile lulus.
- Post-merge Engine Tests run `48442216146` pada exact merge SHA `3eb51fc600014ccd663871d01c16d4b82d943f29`: **SUCCESS**. Python **285/285**, Node **89/89**, Android production Kotlin compile, JVM unit tests, dan instrumentation-source compile semuanya lulus.

### Batas penerimaan dan status fase
- AUD-149 ditutup pada level source + deterministic regression + exact post-merge CI. Belum ada fault injection storage pada Android perangkat fisik khusus untuk Channel/Pattern/Memory; tidak mengklaim penerimaan storage Android nyata.
- PR #82–#84 telah terintegrasi ke baseline; pencarian PR terbuka terakhir menunjukkan tidak ada PR produk yang menunggu integrasi. Branch historis tetap arsip sampai delta unik direkonsiliasi; tidak ada branch yang dihapus.
- Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**. Acceptance ARM64 pasca-PR #82, full Chat UI → provider AI → script/scenes/assets → TTS → render → Gallery, Gallery/MediaStore/playback/delete, dan app/Bridge restart pasca-fix belum memiliki bukti penerimaan terbaru.
- Fase 1 belum diotorisasi. APK release tetap ditunda. Progress/readiness scorecard numerik tidak digunakan.



## 142. AUD-150 — user-driven Home → Chat UI path belum memiliki instrumentation acceptance — 10 December 2026

### Gap
- Instrumentasi sebelumnya menjalankan endpoint Bridge/engine secara langsung dan tidak membuktikan prompt yang diketik pada Beranda benar-benar melewati navigasi Chat UI, ChatController, Bridge, engine/provider, streaming balik, serta penyimpanan riwayat sesi.
- Provider live zero-cost smoke test sebelumnya hanya membuktikan satu transaksi provider; tidak membuktikan jalur UI pengguna.

### Remediasi terintegrasi — PR #85
- PR #85 merged ke `main` sebagai `fdf42fd38b2fdc7a0d4de143983613d34c476726`; PR #86 test-isolation follow-up merged sebagai `7ddcc126ecb65c751bbf6c8d7d08733cab521426`.
- Menambahkan Compose UI test tags untuk composer Beranda dan Chat serta dependensi UI instrumentation.
- Menambahkan `ChatUiLocalProviderAcceptanceTest` yang meluncurkan MainActivity, menunggu runtime Bridge, mengonfigurasi custom OpenAI-compatible provider sementara ke server SSE loopback `127.0.0.1`, menonaktifkan auto fallback, mengirim prompt lewat composer Home, dan memverifikasi respons streaming pada Chat UI.
- Test memverifikasi request menggunakan model QA yang dikonfigurasi dan prompt yang dikirim, lalu memuat ulang sesi dari Bridge dan memverifikasi konten pesan user serta assistant benar-benar tersimpan.
- Server QA hanya loopback; menggunakan dummy credential lokal, tanpa provider eksternal, tanpa API key riil, dan tanpa biaya provider.
- Konfigurasi provider asli disalin untuk pemulihan setelah test. PR #86 memfinalkan isolasi: workspace dan sesi aktif sebelumnya dicapture/dipulihkan, test memastikan sesi QA berbeda dari sesi pengguna, dan cleanup menghapus hanya sesi QA.

### Regresi dan validasi
- Exact PR #85 head `07b6525b1b14df8088a86a959a39c32582dea0b7`; Engine Tests PR run `48446744629`: SUCCESS. Python/unit, Android Kotlin production compile, JVM unit tests, dan instrumentation-source compile lulus.
- PR #85 post-merge run `48447135519` pada merge SHA `fdf42fd38b2fdc7a0d4de143983613d34c476726`: SUCCESS untuk Python/unit, Android production Kotlin compile, JVM tests, dan instrumentation-source compile.
- PR #86 exact head `91ba98e0d8c80cef4f5596ae4ffa4d0baac8f5ed`; exact-head PR run `48447268158` dan post-merge run `48447928987`: SUCCESS untuk Python/unit, Android Kotlin production compile, JVM tests, dan instrumentation-source compile. Push run `48447246978` gagal pada dependency resolution karena Maven Central HTTP 429, bukan karena source compile.
- Tidak ada klaim test instrumentation benar-benar dijalankan pada perangkat fisik. Engine Tests hanya mengompilasi sumber instrumentation, tidak mengeksekusi test di Android.
- Workflow fisik `.github/workflows/android-device-acceptance.yml` menjalankan seluruh instrumentation suite pada ARM64 via Firebase Test Lab. Penerimaan aktual untuk test baru masih menunggu eksekusi pada perangkat; quota Test Lab sebelumnya pernah menolak alokasi dengan `TEST_QUOTA_EXCEEDED`.

### Status
- AUD-150 source/instrumentation implementation terintegrasi; deterministic test compile telah lulus pada exact PR head.
- Physical-device execution dan bukti hasil JUnit/logcat tetap OPEN.
- Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**; full script/scenes/assets/TTS/render/Gallery workflow juga tetap OPEN. Fase 1 belum diotorisasi dan release APK tetap ditunda.



## 143. AUD-151 — belum ada perangkat acceptance untuk neural TTS yang benar-benar dimux ke video — 10 December 2026

### Gap
- Render fixture yang sudah ada memakai klip visual lokal dan tidak menguji hasil neural TTS aktual sebagai input audio project.
- Keberadaan stream audio pada MP4 saja tidak cukup membuktikan TTS terdengar; render bisa tetap memiliki silent audio stream.

### Remediasi — PR #87
- PR #87 merged ke `main` sebagai `654b7eda6fba0c82d6c428f8dc7dc414f53b4ec7`.
- Menambahkan `test04_free_neural_tts_is_muxed_into_real_render_and_gallery` sebagai tes terpisah agar kegagalan layanan TTS tidak merusak fixture bukti restart dari tes sebelumnya.
- Test membuat workspace QA terisolasi, memanggil route TTS yang sama dengan Voice Studio menggunakan suara Edge Brian tanpa API key, dan memverifikasi MP3 dengan FFprobe.
- Test membuat visual klip lokal deterministik, memasang file TTS pada `project.audio.vo_file`, lalu menjalankan render Bridge/FFmpeg sebenarnya.
- Hasil video diperiksa dengan metadata FFprobe dan FFmpeg `volumedetect`; mean volume harus terukur dan bukan `-inf`, sehingga silent track tidak lolos sebagai voiceover.
- Gallery harus mengindeks output video; workspace QA dihapus setelah test.

### Validasi dan batas
- Exact PR #87 head `a355959a43ffd9dd99bd5ff8d28f70d3e77ae231`; Engine Tests PR run `48448948955`: SUCCESS. Python/unit, Kotlin production compile, JVM tests, dan instrumentation-source compile lulus.
- Post-merge Engine Tests run `48449296374` pada merge SHA `654b7eda6fba0c82d6c428f8dc7dc414f53b4ec7`: SUCCESS untuk Python/unit, Android production Kotlin compile, JVM tests, dan instrumentation-source compile.
- Test belum dieksekusi pada Android fisik. Engine Tests hanya compile instrumentation source.
- Implementasi saat ini menginstal paket `edge-tts` secara otomatis melalui pip jika belum tersedia, lalu memanggil layanan neural TTS eksternal. Ini tidak membutuhkan API key/provider berbayar, tetapi memerlukan internet, bukan offline, dan ketersediaan layanan pihak ketiga dapat berubah.
- Live Edge TTS request dan hasil muxed non-silent masih menunggu Firebase Test Lab ARM64/local-device execution.

### Status
- AUD-151 instrumentation implementation merged; deterministic source compile lulus pada exact PR head.
- Physical-device execution dan bukti JUnit/logcat masih OPEN.
- Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**. Live provider AI, Chat UI physical execution, full script/scenes/assets/TTS/render/Gallery, dan restart acceptance tetap harus dibuktikan di perangkat.



## 144. AUD-152 — pemasangan Edge TTS tidak reproducible dan hasil instalasi tidak diperiksa — 10 December 2026

### Temuan
- Bridge sebelumnya menerima versi `edge-tts` apa pun selama `import edge_tts` berhasil.
- Auto-install menggunakan `pip install edge-tts` tanpa versi pin, sehingga instalasi baru dapat berubah mengikuti rilis PyPI terbaru.
- `handleTts` mengabaikan boolean hasil `ensureEdgeTts()` dan tetap mencoba spawn modul meskipun instalasi gagal.

### Remediasi — PR #88
- PR #88 merged ke `main` sebagai `7e30be117aa277507a2a000bdf20fdb959d42351`.
- Runtime dependency dipin ke `edge-tts==7.4.2`; versi terpasang diverifikasi melalui `importlib.metadata.version`, bukan hanya import module.
- Instalasi tetap mendukung dua mode pip Termux: dengan dan tanpa `--break-system-packages`, tetapi keduanya memasang versi yang sama.
- Jika versi tidak dapat dipasang/diverifikasi, endpoint TTS berhenti lebih awal dan mengembalikan HTTP 503 dengan pesan yang jelas; proses `edge_tts` tidak dijalankan.
- PyPI mencatat release 7.4.2 pada 30 Nov 2026, wheel universal Python dengan provenance, dan requirement Python >=3.9: https://pypi.org/project/edge-tts/7.4.2/

### Validasi
- Exact-head push runs `48449912214` dan `48449894983`: SUCCESS. Python **285/285**, Node/Bridge **91/91**, Android Kotlin production compile, JVM unit tests, dan instrumentation-source compile lulus.
- Post-merge Engine Tests run `48450347383` pada merge SHA `7e30be117aa277507a2a000bdf20fdb959d42351`: SUCCESS untuk Python/unit, Node/Bridge 91/91, Android production Kotlin compile, JVM tests, dan instrumentation-source compile.
- Validasi source/CI tidak membuktikan layanan Edge TTS dapat dijangkau atau suara berhasil dihasilkan pada Android fisik; itu tetap diuji oleh AUD-151 di perangkat.

### Status
- AUD-152 source remediation dan deterministic contract tests merged; exact-head CI lulus.
- Runtime TTS execution tetap membutuhkan internet untuk mengakses layanan online Microsoft Edge TTS; tidak ada API key berbayar, tetapi ini bukan offline TTS.
- Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**; physical-device TTS/FFmpeg/Gallery, live AI provider, full script/scenes/assets, dan restart acceptance masih OPEN.



## 145. AUD-153 — Chat UI belum membuktikan eksekusi tool Master CLI untuk membuat proyek dan scenes — 10 December 2026

### Gap
- Tes Chat UI sebelumnya hanya memverifikasi request ke provider lokal, jawaban streaming, dan persistensi sesi. Itu belum membuktikan bahwa AI dapat menggunakan tool Master CLI untuk menjalankan tindakan produksi.
- Tool schema `run_studio_cli` sudah tersedia pada agent, tetapi belum ada instrumentation yang memverifikasi tool call benar-benar dieksekusi dan artefak proyek berubah sesuai hasilnya.

### Remediasi — PR #89
- PR #89 merged ke `main` sebagai `35804bc4236236661de77fddc7106bd82edc3aab`.
- Local OpenAI-compatible SSE server kini mengirim tiga function calls dalam satu streamed assistant turn:
  1. `project create --name <isolated QA workspace> --ratio 9:16`
  2. `script set --project <workspace> --text <three-beat script>`
  3. `script split-scenes --project <workspace>`
- Test memverifikasi request pertama memuat tool schema `run_studio_cli`, request kedua memuat tiga tool-result messages, dan hasil split mengembalikan `scenes_count=3`.
- Test memeriksa workspace nyata, `scripts/main.txt`, metadata aspect ratio/stage, dan tiga scene narration cocok dengan paragraf naskah.
- Final assistant response dan riwayat sesi Bridge tetap diverifikasi. Workspace/sesi QA dibersihkan; sesi dan workspace pengguna sebelumnya dipulihkan.
- Semua tool calls diarahkan ke runtime lokal melalui loopback provider mock; tidak ada API/provider eksternal atau biaya.

### Validasi dan batas
- Exact PR #89 head `148eb298da684d51b5e94664db9730ee5e13fa22`; PR run `48451206333` dan push run `48451147979`: SUCCESS. Python **285/285**, Node/Bridge **91/91**, Android Kotlin production compile, JVM tests, dan instrumentation-source compile lulus.
- Post-merge run `48451567941` pada merge SHA `35804bc4236236661de77fddc7106bd82edc3aab`: SUCCESS untuk Python/unit, Node/Bridge 91/91, Android production Kotlin compile, JVM tests, dan instrumentation-source compile.
- Engine Tests hanya compile instrumentation; test tool round-trip belum dieksekusi di perangkat Android fisik.
- Test membuktikan pembuatan project/script/scenes melalui Master CLI. Belum membuktikan pencarian/pengunduhan aset stok, penugasan visual, atau keseluruhan pipeline UI hingga video.

### Status
- AUD-153 instrumentation implementation merged; exact-head CI lulus.
- Physical-device execution dan JUnit/logcat tetap OPEN.
- Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**; asset acquisition, live free AI provider, TTS/render/Gallery di satu alur pengguna, dan restart acceptance masih harus dibuktikan.

