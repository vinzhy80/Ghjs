# Content Studio — Product Audit & Readiness Roadmap

**Repository:** `vinzhy80/Ghjs`  
**Branch:** `codex/stabilization-audit`  
**Audit baseline:** 2026-12-06  
**Status:** Static source audit in progress — **NOT READY FOR RELEASE**

> This document is a working audit and phased remediation plan. A source-code review is not proof of runtime correctness. Every phase must be closed with reproducible tests; Android device validation is still required. APK generation is deliberately excluded from the early phases.

## 1. Product architecture found in the repository

The current product is not a web/PWA frontend. It is an Android application built with Kotlin/Jetpack Compose, backed by a local Node.js HTTP bridge and a Python production/AI engine running inside a private Linux/Termux-style runtime.

Main execution path:

`Compose UI → LinuxRuntimeManager / StudioRepository → local Node bridge → Python operator / Studio CLI → AI providers and media workers → project files / render output`

The architecture is viable in principle, but the boundaries are not consistently enforced and readiness checks do not yet prove that the complete engine is healthy.

## 2. Feature inventory — source-level status

| Area | What exists in source | Current assessment |
|---|---|---|
| Home and navigation | Home, workspace list, project board, chat, voiceover, gallery, settings, extensions | Implemented UI; end-to-end behavior still needs device verification |
| AI chat | ChatController, SSE bridge, Python operator, LLM Hub, provider/model settings, sessions | Main path is connected in code; reliability, persistence, provider failover and interruption recovery are not yet proven end-to-end |
| AI routing | New `llm_hub.py` / `task_router.py`, plus older `router.py` | Two routing systems coexist; model catalogs and policy can drift |
| Workspace/project management | Workspace CRUD, project JSON, scripts, scenes, templates/patterns, channels | Backend commands and bridge routes exist; consistency and failure reporting need tests |
| Workspace guide | UI saves SharedPreferences and `guide.json` | **Not connected to the agent context:** the engine does not read `guide.json`; legacy context loader still looks for `niche.md`, `style.md`, and `laws.md` |
| Reference DNA | `reference_dna.py`, project contract, topic history, DNA extractor skill | Implemented in parts; skill commands contain incompatible arguments and must be reconciled |
| Asset acquisition | Clip, stock, generated image, graphic, local asset workers; hybrid router and QA gate | Implemented in parts; outbound network controls and QA write-back have defects |
| Voiceover/audio | Edge TTS, voice generation, mastering, BGM handling, audio inspection | Code exists; setup can continue when Edge TTS installation fails, so the UI may be available while voiceover is not |
| Video render | FFmpeg build pipeline, preflight validation, segmented rendering, output validation | Code exists; render-job state is held in memory and does not provide durable queue/recovery semantics |
| Gallery/library | Workspace media listing, import/export, media library | UI and bridge paths exist; deletion, URI access, and persistence need end-to-end checks |
| Publish | Publish Kit metadata (title, description, tags) | **Metadata only.** No complete official TikTok/Instagram/YouTube/Facebook publishing workflow was found |
| Extensions | Skills/MCP listing, media-provider key configuration, yt-dlp update | Current screen is primarily a listing/configuration surface; full install/connect/manage lifecycle is not exposed |
| Memory/session | JSON-backed chat sessions, working memory, project/global notes | Implemented in code; corruption recovery, concurrent writes and restart behavior need tests |
| Android runtime | Bootstrap installer, foreground service, local Node/Python processes | Implemented; archive integrity, readiness checks, background-job lifecycle and device compatibility need remediation |

“Implemented in code” does not mean “verified working”. Features without a complete UI → API → engine → result → persistence test remain unverified.

## 3. Confirmed findings requiring remediation

### P0/P1 — security and data integrity

1. **Agent filesystem sandbox — partially mitigated, not closed.** `engine/safe_fs.py` now confines agent paths to approved roots, rejects symlink components and sensitive paths, and provides atomic text writes. `engine/operator.py` applies the policy to list/read/write/delete and render-plan validation; recursive directory deletion by the agent is disabled. Remaining risk: path validation and filesystem operations are not an OS-level sandbox and still have a time-of-check/time-of-use race window. Runtime isolation and broader caller review remain required.
2. **Skill archive handling — materially hardened, source trust still open.** `engine/skills.py` now validates every ZIP member, rejects traversal/absolute/backslash paths, symlinks, special files and duplicates, and enforces entry-count, expanded-size and compression-ratio limits. Remote skill downloads require public HTTPS and are size-bounded; ZIP downloads stream to disk. There is still no trusted publisher/signature gate, and installation lifecycle/rollback needs further review.
3. **Android bootstrap archive handling — mitigation implemented, CI verification pending.** `BootstrapInstaller.kt` now confines ZIP entries, rejects duplicate/traversal paths, bounds entry count and expanded size, validates symlink locations/targets, rejects symlink collisions and avoids following symlinks during recursive deletion. `isBootstrapInstalled` no longer treats a symlinked prefix or non-file shell target as a valid install. JVM policy tests were added; the latest Android test workflow has not yet completed.
4. **The local proxy permits arbitrary destinations.** `proxy.js` accepts HTTP requests and CONNECT tunnels without rejecting loopback, private, link-local, or metadata-service destinations. Authentication does not replace destination validation.
5. **Network hardening — substantial Python coverage, yt-dlp and full-repository audit remain open.** The shared transport validates public DNS targets, pins resolved addresses, checks redirects and strips sensitive headers across origins. Skill, MCP, image-generation, clip-thumbnail, stock-media, lyrics/transcription and Android bridge requests have been moved to constrained transports with response-size limits. `yt-dlp` still uses its own network stack: initial URL preflight does not validate every redirect/CDN host, so SSRF protection is not complete. The proxy and all remaining Android/network call sites still require independent verification.
6. **Package transport — insecure configuration removed in source, Android CI pending.** Bootstrap configuration now preserves HTTPS, rejects active HTTP apt sources, sets insecure/downgrade repository options to false and requires HTTPS peer/host verification. Linux runtime package commands no longer pass `--allow-insecure-repositories` or `--allow-unauthenticated`, and fail rather than silently continuing when package retrieval/extraction fails.
7. **Shared-storage FileProvider scope remains too broad.** `file_paths.xml` exposes the entire external-storage root. Usage must be mapped and URI grants restricted to the exact export/import directories required.
8. **Asset router can write rejected assets back into a project.** `engine/assets/router.py::_write_back_visuals` selects every result with a `file` field, rather than only QA-approved `resolved`/valid `skipped` results. A failed asset can therefore become a scene visual.
9. **Render output and job state are not durable enough.** The bridge keeps render jobs in an in-memory Map. A bridge/runtime restart loses job state and cannot reliably resume or report the previous job.

### P1 — correctness and false-success behavior

10. **Runtime readiness is a false-positive risk.** `StudioRepository.refreshRuntime()` can treat any non-null health response as bridge-ready even when its status is not `ok`. A healthy HTTP bridge is also not proof that Python modules, AI access, TTS, FFmpeg/FFprobe, workspace storage, and render dependencies are ready.
11. **Model selection can lie to the UI.** `StudioRepository.setActiveModel()` updates local state without consistently requiring a successful backend save. The selected model can appear active while persistence failed.
12. **Quota checks fail open on uncertainty.** `task_router.py` treats quota-check exceptions as available. Provider state must distinguish “known available”, “known exhausted”, and “unknown”; an unknown result must not be presented as confirmed capacity.
13. **Workspace guide is not injected into AI context.** Android writes `guide.json`, but the Python context loader does not consume it. The agent instead reads legacy `niche.md`, `style.md`, and `laws.md`, conflicting with the current AGENTS policy.
14. **Two AI routers coexist.** The legacy `engine/router.py` has hard-coded model IDs and task chains; the newer Hub uses dynamic provider configuration. The legacy `director.py` also hard-locks output to 1080p/9:16, conflicting with the multi-ratio contract.
15. **DNA extractor instructions call invalid CLI arguments.** Its contact-sheet commands use unsupported `inspect.py --interval`; its preflight command omits the required plan-file positional argument for `build.py --validate`. The skill cannot execute as written.
16. **Agent instructions conflict.** `AGENTS.md` contains “zero-form/direct execution” and a later approval protocol, and asks the agent to emit live “thinking” text. Replace this with one authoritative execution policy and concise user-safe status events; do not expose private chain-of-thought.
17. **Setup can report ready with optional core features unavailable.** Edge TTS installation failure is logged but does not block readiness. Feature health must be explicit and visible rather than silently treated as ready.
18. **The foreground-service lifecycle stops the runtime when the task is removed from Recents.** This can terminate active work when the app is swiped away. Background execution policy must be deliberate and tested, with durable jobs and explicit user stop controls.

### P2 — documentation, maintenance and test coverage

19. `README.md` contains only a title; there is no reliable user/developer setup, troubleshooting, feature matrix or support boundary.
20. Python runtime dependencies are installed dynamically and are not described by a complete pinned dependency manifest/lock. Bootstrap and runtime downloads need version and checksum verification.
21. The Python validation workflow still does not run `tests/studio-bridge.test.js`. An Android JVM unit-test workflow has now been added for bootstrap path/symlink and apt-source policy; its latest run is pending. There are still no complete tests covering Compose repository state, Kotlin API behavior, the full install process or end-to-end user workflows.
22. Python CI now compiles the engine and passes 95 tests on commit `c0d9495`; this is useful regression evidence, not proof of end-to-end product readiness. Later Android changes require their own passing Android CI run.

## 4. Phased remediation plan

Phases are ordered by dependency. A phase cannot be marked complete because code merely compiles; its exit criteria must pass.

### Phase 0 — finish the audit and freeze product contracts

**Work**
- Complete route-to-screen-to-engine mapping for every screen, button, command, worker and persisted artifact.
- Mark each feature as: working and tested, implemented but unverified, UI-only, disconnected, broken, or intentionally unsupported.
- Define canonical data contracts for workspace, project, scene, asset, reference DNA, chat session, provider configuration, render job and publish kit.
- Resolve conflicting instructions in AGENTS and separate supported product behavior from legacy commands.

**Exit gate**
- Every visible control has a documented destination and expected result.
- Every API route has a request/response contract and error behavior.
- No unknown feature is represented as complete.

### Phase 1 — close critical security and filesystem risks

**Work**
- Sandbox all agent filesystem tools using canonical real paths and allowlisted roots; reject symlink escapes and path traversal.
- Require explicit approval for destructive actions and protect configuration, secrets, application code and system paths.
- Replace unsafe ZIP extraction with per-entry path validation, symlink rejection, size/file-count limits and archive integrity checks.
- Restrict proxy egress to public destinations and approved ports; validate DNS and every redirect.
- Route every Python outbound request through the shared transport or a constrained downloader. Address yt-dlp's independent redirect/CDN network stack rather than relying on initial URL preflight.
- Restore HTTPS and package-signature enforcement; pin bootstrap artifacts and verify SHA-256.
- Narrow FileProvider paths and remove secrets from process arguments/logs.

**Exit gate**
- Tests prove traversal, symlink, private-IP, redirect, proxy CONNECT, archive-bomb, ZIP-slip, secret-leak and destructive-tool attacks are rejected.
- No unreviewed direct network path remains.

### Phase 2 — make Android runtime and installation deterministic

**Work**
- Make bootstrap install transactional: verify architecture, archive hash, extraction result, required binaries and rollback behavior.
- Add pinned Python/runtime dependency manifests and deterministic installation.
- Verify Node, Python, FFmpeg, FFprobe, TTS, writable storage, engine imports and provider subsystem independently.
- Replace one boolean “ready” with explicit capability states: runtime, chat, provider, media search/download, image generation, TTS, audio processing and render.
- Make errors actionable; never mark a capability ready after a failed check.
- Define foreground/background behavior. Active jobs must either continue under an approved foreground service or stop with a durable, recoverable state.

**Exit gate**
- Fresh install, upgrade, interrupted install, low-storage install and app restart pass on supported Android versions.
- A failed dependency is shown as unavailable and cannot masquerade as a working feature.

### Phase 3 — repair UI/API/backend contracts and persistence

**Work**
- Centralize API request validation, response schema, HTTP status handling, timeouts and user-visible error mapping.
- Correct optimistic UI state: only commit model/workspace/settings state after backend confirmation; otherwise restore prior state and show the actual error.
- Connect `guide.json` to agent context and remove the legacy context mismatch.
- Make workspace/project/session/settings writes atomic, versioned and recoverable.
- Persist render/chat job records, status, progress, checkpoints, cancellation and restart recovery.
- Ensure chat history is written exactly once and partial/fallback output is not mixed or lost.
- Add migration and corruption recovery for existing JSON data.

**Exit gate**
- For every core operation, UI state equals persisted backend state after success, failure, process restart and retry.
- No silent catch converts a failed operation into apparent success.

### Phase 4 — consolidate and verify free-first AI

**Work**
- Select one canonical AI orchestration path; migrate legacy callers to it or explicitly isolate/remove legacy routing.
- Keep automatic routing free-only. Never silently fall back to a paid model or paid service.
- Verify free eligibility at runtime where the provider exposes it; display unknown/expired/quota states honestly.
- Implement deterministic fallback rules for 401, 403, 404/model removed, 408, 429, 5xx, timeout and malformed response. Respect Retry-After, backoff and circuit breaking.
- Keep API keys out of source, command-line arguments, logs, crash reports and agent-visible environment; store them in app-private storage with least privilege.
- Validate model capabilities per task: text, JSON, vision, tool calling, long context and streaming.
- Separate optional BYOK paid providers from the free automatic route.
- Treat free image generation and Edge TTS as external dependencies with health checks and honest limits; do not promise unlimited availability.

**Exit gate**
- With only a verified free provider configured, chat, tool calls, JSON output and required multimodal tasks pass.
- Simulated quota exhaustion/provider outage triggers a tested free fallback or a clear failure; paid usage never occurs automatically.
- No secret appears in logs, process arguments or returned UI data.

### Phase 5 — make the content-production pipeline correct end to end

**Work**
- Validate the complete workflow: brief/research → concept → script → scene plan → source selection → asset acquisition/generation → per-asset QA → timeline → voiceover/audio → render → output validation → project persistence/export.
- Repair asset router write-back so only QA-approved assets are attached to scenes.
- Make QA strict for file integrity, type, dimensions, duration, frame readability, aspect ratio and audio stream; missing tools must be reported as degraded, not silently passed.
- Preserve reference domain/modality and project DNA. Enforce short/long formats and 16:9, 9:16, 1:1 and 4:5 across all active production paths.
- Consolidate the legacy director's hard-coded 9:16 guardrails.
- Enforce scene continuity, source suitability, no duplicate/repetitive assets, deterministic seeds and checkpoint resume.
- Track media source, license, attribution and allowed use; do not imply downloaded third-party footage is automatically royalty-free or safe to publish.
- Make render atomic and validate final video/audio streams, dimensions, duration, frame rate, audio sync and non-zero file size before marking complete.

**Exit gate**
- A clean workspace can produce a valid output from a natural-language brief without manually editing JSON or using terminal commands.
- The final output plays, matches requested format/ratio/duration, contains correct audio, passes FFprobe/QA and remains available after app restart.
- Failed stages can be retried without corrupting prior valid work.

### Phase 6 — complete feature behavior and honest UI

**Work**
- Connect every visible control to a tested action or clearly label it read-only/unavailable.
- Complete Extensions lifecycle only if it is part of the supported product scope: discover, install, validate, enable, disable, update and remove skills/MCP servers safely.
- Keep Publish Kit clearly distinct from actual social publishing. Add official platform APIs only after permissions/audits; otherwise present export-ready manual packages.
- Improve progress, cancellation, retry, empty states, validation messages and error recovery.
- Test accessibility, small-screen layout, touch targets, keyboard/IME behavior, long content and large media lists.

**Exit gate**
- No dead button, fake success state, hidden failure or misleading “connected/ready” label remains.
- A user can complete supported workflows from the UI without developer tools.

### Phase 7 — automated regression and device reliability

**Work**
- Expand CI to run Python tests, Node bridge tests, static checks and security regression tests.
- Add Kotlin unit tests for repositories, state transitions, API parsing and runtime state; add instrumented tests for core Compose journeys.
- Add integration tests with mocked AI providers and real media fixtures; add a controlled live-provider smoke test that cannot incur paid usage.
- Test offline/poor network, 401/429/5xx, low storage, memory pressure, process death, app background/foreground, interrupted render, corrupted project files and retry.
- Run device tests on Android 13 and representative lower-memory hardware; measure RAM, CPU, storage, thermal behavior and battery.
- Maintain a known-issues register and release evidence for each gate.

**Exit gate**
- All required automated tests pass on the candidate commit.
- Core journeys pass repeatedly on a physical Android device; no unresolved P0/P1 defect remains.
- Performance and storage limits are documented and acceptable.

### Phase 8 — release readiness; APK only at the end

**Work**
- Freeze scope and dependencies; verify licenses, permissions, privacy, data handling, backup behavior and platform compliance.
- Produce a release candidate only after Phases 0–7 pass.
- Run installation, upgrade, rollback and real-world acceptance tests on the release candidate.
- Generate/sign APK and verify checksum, package identity, version, permissions and install/launch behavior.

**Exit gate**
- Product readiness is signed off independently of APK build success.
- APK is a packaging artifact, not a substitute for product validation.

## 5. Non-negotiable release gates

Content Studio is **not ready** until all conditions below are met:

- [ ] Every visible feature is classified and its supported behavior is tested.
- [ ] No P0/P1 security, data-loss or false-success defect remains.
- [ ] Core UI → API → backend → AI/media → result → persistence workflows pass.
- [ ] A verified free AI route works; paid providers are never required or selected automatically.
- [ ] Provider outage/quota/timeout behavior is predictable and honest.
- [ ] Media assets pass QA and failed assets cannot enter the final timeline.
- [ ] Rendered files are validated and survive process/app restart.
- [ ] Project guide, reference DNA, session history and settings actually affect the engine.
- [ ] No dead controls, unconnected UI, silent failures or misleading readiness indicators remain.
- [ ] CI and physical-device regression tests pass.
- [ ] Documentation, dependency provenance, licenses and known limitations are complete.

## 6. Execution order and scope control

1. Complete Phase 0 inventory and evidence.
2. Fix Phase 1 security/data-integrity blockers before adding features.
3. Stabilize Phase 2 runtime and Phase 3 contracts/persistence.
4. Consolidate AI in Phase 4.
5. Validate the production pipeline in Phase 5.
6. Complete UI behavior in Phase 6.
7. Prove reliability in Phase 7.
8. Only then consider Phase 8 packaging.

Do not start APK work to create an appearance of progress. Do not add new feature breadth while the core workflow is failing. Keep each fix small, tested, reviewable and reversible.

## 8. Work log — current verified state

**Phase 1 remains OPEN. No release-readiness claim is made.**

| Work item | Current state | Evidence / remaining gap |
|---|---|---|
| Agent filesystem policy | Implemented; partially verified | Python regression suite includes path traversal, symlink, sensitive-path and atomic-write tests. OS sandbox/TOCTOU risk remains. |
| Skill ZIP extraction | Implemented and tested | ZIP traversal, special entry, duplicate, expansion and size-limit tests. Trusted publisher/signature policy remains open. |
| Remote Skill download | Implemented and tested | Public HTTPS validation, bounded response reads and streamed ZIP download. |
| Python outbound transport | Broad migration completed for reviewed modules | Shared DNS-pinned transport and bounded response reader; `yt-dlp` redirect/CDN traffic remains an explicit gap. Full repository scan is not yet signed off. |
| Stock/image/thumbnail downloads | Implemented and tested | Bounded response/streaming tests. Live provider/CDN behavior still needs integration testing. |
| MCP remote transport | Public HTTPS enforced in code | Requires integration tests against valid, unavailable and hostile endpoints. |
| Android bridge HTTP | Redirects disabled; response size bounded | Android unit/integration coverage still incomplete. |
| Bootstrap ZIP path/symlink policy | Implemented in branch | Android JVM tests are running; no pass claim until CI completes. |
| APT package transport | Insecure flags removed; HTTPS/signature checks enforced in source | Android JVM policy tests are running; fresh-install behavior still needs device validation. |
| Antigravity updater | Manifest bounded and redirects disabled; download host/path checked; checksum checked; tar extraction rejects traversal/symlinks/special files | Optional updater path still needs Android CI and a controlled install test. |
| Proxy egress | Not fixed | Private/link-local/metadata destination and CONNECT policy remain open. |
| FileProvider scope | Not fixed | External storage root still exposed in provider paths. |
| Asset QA write-back | Not fixed | Failed asset can still be written into scene visuals until router logic is corrected. |
| Render queue/recovery | Not fixed | In-memory job state remains non-durable. |

**Latest Python validation evidence:** commit `c0d9495ac12263604dda4a48cdfbe6789eb6fc65`; `compileall` succeeded and 95 tests passed.
**Android validation:** workflow `Android Runtime Policy Validation` was added; the latest run is not yet confirmed successful. It runs JVM tests only and does not build an APK.
## 9. Audit limitations at this baseline

- This is a source-level audit of the repository branch, not a completed physical-device acceptance test.
- The previously recorded Python validation result (46 tests passing on commit `dc8359d`) does not cover later UI/runtime behavior or all workflows.
- `tests/studio-bridge.test.js` exists but is not run by the current automatic validation workflow.
- The actual free-tier status, quotas and availability of third-party AI/media services must be checked against their current provider terms and live behavior before release.
- No claim of production readiness is made in this document.
