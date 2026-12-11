# Content Studio — Session Handoff

> Compact continuation point for the next ChatGPT session. Read `PROJECT_MEMORY.md` for the full rules and project context.

## Current checkpoint — 9 December 2026 (after PR #78)

- Main product-source merge: PR #78, `0cdf14e6f444caaba49cd32bf9d40b256b89222b`. Later main commits are documentation-only.
- PR #74–#78 are merged. PR #75 exact-head push/PR CI `48252560385` / `48252573781` and post-merge main CI `48252921241` SUCCESS. PR #76 post-merge CI `48252096539` SUCCESS. PR #77 post-merge CI `48252275866` SUCCESS. PR #78 exact-head push/PR CI `48252799124` / `48252812741` and post-merge main CI `48253150073` SUCCESS.
- PR #75 adds MediaStore video export, FileProvider playback, confirmed Gallery deletion, and expanded Android acceptance instrumentation. The test source now covers ARM64 Termux tools, repository workspace creation, FFmpeg/FFprobe, Bridge render, MediaStore, app/Bridge restart, and Gallery deletion.
- Android physical workflow attempt `48252981548` stopped at credential preflight because `FIREBASE_SERVICE_ACCOUNT_JSON` and `FIREBASE_PROJECT_ID` are missing. No device or FFmpeg test ran.
- Provider live workflow attempt `48253172692` stopped at credential preflight because `OPENROUTER_API_KEY` is missing. No live request, billing, quota, or provider fallback evidence exists.
- Phase 0: IN PROGRESS / NOT ACCEPTED. Phase 1 unauthorized. APK packaging deferred. Numeric progress/audit/readiness scorecards remain retired.

## Immediate next actions

1. Continue only from current `main`; reconcile remaining source defects and avoid duplicating merged work.
2. Obtain/configure the missing repository secret `FIREBASE_SERVICE_ACCOUNT_JSON` and variable `FIREBASE_PROJECT_ID`, then rerun Android Physical Device Acceptance on the ARM64 Firebase device.
3. Obtain/configure `OPENROUTER_API_KEY`, run Live Zero-Cost Provider Acceptance, and inspect the sanitized artifact for actual model, zero generation cost, quota, and fallback evidence.
4. Run the complete app workflow on device and close any failures in bootstrap, provider selection, scenes/assets, render, Gallery/MediaStore, and restart. Do not infer runtime acceptance from CI compilation.
5. Keep Phase 1 unauthorized and release APK packaging deferred until Phase 0 is accepted.

## Session log

### 2026-12-07 — Initial cross-session checkpoint
- Created from the latest available project conversation and GitHub audit state.
- Latest audit documentation commit: `a79fd9eb901014b6dc0720084aee22c87c4e642d`.
- Findings AUD-105–AUD-109 documented; no production source changes and no runtime PoC/E2E performed in that batch.
- Next focus: trace upload/chat/generation/render/TTS/persistence workflows and close evidence gaps.


### 2026-12-08 — Shared memory system created
- Added `PROJECT_MEMORY.md` as the canonical long-lived project context and operating rules.
- Added `SESSION_HANDOFF.md` as the compact continuation record with dated append-only session entries.
- Updated root `AGENTS.md` to require all AI sessions to read the shared memory, handoff, README, roadmap branch, and audit report before acting.
- Verified all three files are present on `main`. Main HEAD after the AGENTS update: `4a7bdc59b0216b321a91459ebe57e69e59d2c258`.
- No product source code, roadmap percentage, audit finding status, or phase authorization was changed.
- Next: continue the authorized Phase 0 audit using the latest GitHub state.


### 2026-12-08 — Phase 0 chat/attachment trace
- Revalidated current main HEAD: `281298d7b2541ff87f80e385a45c1653b3b37534`; PR #2 remains open and draft at the time checked.
- Traced ChatScreen attachment selection → upload/cache fallback → ChatController → Bridge /chat → operator/llm_hub attachment encoder.
- Added AUD-110 (P1) to the Phase 0 audit report: if upload and local cache copy both fail, ChatScreen still adds a filename/URI label as an attachment; the encoder silently drops nonexistent paths and the model receives text-only input. Source-level only; no device fault injection.
- Audit report commit: `f538110e937f9731d1ff46984a9b1a1a7a9c1a1a` on `phase-0/audit-progress`.
- No production source code changed; no tests/device E2E run; no roadmap percentage update. Phase 0 remains at the last defensible checkpoint of retired numeric progress tracking; Phase 1 remains unauthorized.
- Next: continue tracing session/history persistence, chat error propagation, generation and render state transitions; test execution remains a separate open deliverable.


### 2026-12-08 — Phase 0 chat and context persistence follow-up
- Added AUD-111 (P2): `context_manager.save_state()` exposes a boolean failure, but `record_turn()` and `refresh_working_memory()` ignore it; `run_agent_turn()` still returns success. Source-level only; no storage fault injection.
- AUD-110 and AUD-111 are recorded in audit report commit `4005c6416ee40d8e663aba3401d2df56a00a9c4a` on `phase-0/audit-progress`.
- The earlier attachment trace (AUD-110) remains source-only; no device or E2E test was run.
- No production source code changed. Roadmap and numeric progress tracking is retired; Phase 1 remains NOT STARTED.
- Next: inspect generation/render job state transitions and output validation; then consolidate findings and test gaps before considering Phase 0 review readiness.


### 2026-12-08 — Phase 0 generation/render pipeline trace
- Added AUD-112 (P1): asset router can return `status: ok` when generated assets are not written back to `project.json`, because `_write_back_visuals()` swallows read/write failures and returns no status.
- AUD-112 is in audit report commit `58b488eff84a8c8038363640b89f8d0270f6ade5` on `phase-0/audit-progress`.
- Reconfirmed earlier known render risks in `studio_cli.py::cmd_render_start()` (local fallback marks stage render and returns ok when Bridge is unavailable; overlaps P0-062) and voiceover duration fallback (overlaps P0-066); these were not assigned duplicate finding IDs.
- No production source changes, runtime fault injection, or E2E tests. Roadmap percentage remains unchanged at retired numeric progress tracking; Phase 1 remains NOT STARTED.
- Next: continue tracing final render job API/state, artifact validation, and project persistence; reconcile known P0-062/P0-065/P0-066 against current main before final Phase 0 closure.


### 2026-12-08 — Phase 0 render route and job recovery trace
- Reconciled P0-062 against current source: `studio_cli.py::cmd_render_start()` posts to `/render/{project}`, while the Bridge exposes `POST /workspaces/{name}/render` and no matching legacy route. This makes the CLI fallback a deterministic false-success path when called against the current Bridge contract. Added this as a P0-062 evidence addendum, not a duplicate finding.
- Added AUD-113 (P2): render job metadata is stored only in the Bridge process-local `Map`; status polling returns `idle` when the Map has no entry, and there is no durable job recovery record visible in the inspected path.
- Audit report updated on `phase-0/audit-progress`: commit `8d74d02c223e552ec3503439059b1f544f71a100`. Verified fetched audit file contains Section 55 and AUD-113; blob SHA `9239920ebae49ca65972f24632e30c11c9445500`.
- Source review only. No HTTP integration test, runtime render, Bridge restart/fault injection, device test, or E2E was run. No production source changes.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 remains NOT STARTED and unauthorized. APK remains out of scope.
- Next: trace Android render entry points and polling contract against Bridge routes; inspect project save/read consistency and render final artifact validation; reconcile remaining P0-065/P0-066 evidence without duplicating findings.


### 2026-12-08 — Phase 0 Android render polling trace
- Traced the Android render path in `ProjectBoardScreen.kt`: Android calls the correct `/workspaces/{name}/render` endpoint, unlike the legacy CLI path recorded under P0-062.
- Added AUD-114 (P1): the UI polls every second while `isRendering`, handles only `Result.onSuccess`, and has no failure/timeout recovery. A network/Bridge error is ignored; an `idle` response (including after Bridge restart/AUD-113) also leaves the UI in its running loop.
- Audit report updated on `phase-0/audit-progress`: commit `4be64207d387ad36e1f17635b268a2cf0d2dff61`. Verified Section 56 and AUD-114 in fetched report; blob SHA `42600fa1208e47d5c372c2e7f5d42b35dcb44162`.
- Static source review only. No instrumented UI test, network simulation, Bridge restart, render runtime, or E2E test. No production source changes.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 remains NOT STARTED and unauthorized. APK not built.
- Next: inspect project save/load state in ProjectBoardScreen and Bridge, then validate final render artifact and reconcile P0-065/P0-066 with the current baseline. Keep roadmap percentage unchanged until Phase 0 acceptance gates are actually met.


### 2026-12-08 — Phase 0 project metadata recovery trace
- Added AUD-115 (P1): Bridge `readWorkspaceProject()` silently falls back to a blank default when an existing `project.json` cannot be parsed/read, and attempts to overwrite the original file. `writeWorkspaceProject()` also discards the prior parse failure by merging from an empty object. This can turn transient/corrupt metadata into apparent empty project state and make recovery harder.
- Audit report updated on `phase-0/audit-progress`: commit `2838254ac57ba6f3ff39594796807b3047d6665b`. Verified Section 57 and AUD-115 in fetched report; blob SHA `246e3056336a2d63287c61196deed8547612761f`.
- Static source review only; no filesystem fault injection, recovery test, instrumented test, or E2E. No production source changes.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 remains NOT STARTED and unauthorized. No APK build.
- Next: inspect render final artifact validation and project persistence contracts; reconcile P0-065/P0-066, then consolidate audit/test coverage gaps. Do not update phase percentage until acceptance evidence is complete.


### 2026-12-08 — Phase 0 final media artifact validation reconciliation
- Reconciled P0-065: Android Bridge render marks the job done after checking only that the final output exists and is nonzero; no final FFprobe validation is performed before project/output status is committed. The Python build pipeline also lacks a final post-publish probe.
- Reconciled P0-066: Bridge TTS reports success on exit code 0 plus nonempty MP3 only. The CLI path attempts FFprobe but silently falls back to a hardcoded 10-second duration when probing fails, then continues project/scene updates.
- Added the source evidence and acceptance tests to Section 58 of the Phase 0 audit report; no duplicate finding IDs created. Audit branch commit: `e45176c0140cab1ffca87a98f680fd7a20c57267`.
- Static source review only; no FFmpeg/FFprobe runtime, corrupt media fixture, fault injection, device test, or E2E. No production source changes.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 remains NOT STARTED and unauthorized. No APK build.
- Next: verify project metadata mutation coverage and audit/test inventory; then consolidate all Phase 0 acceptance gaps and ensure roadmap/handoff alignment. Do not raise phase progress without measurable completed gates.


### 2026-12-08 — Phase 0 test coverage inventory
- Added Section 59 to inventory the existing CI/test scope and missing tests for Bridge render routes, render polling/recovery, final FFprobe validation, TTS artifact integrity, project metadata recovery, and fault-injection cases AUD-110–AUD-115.
- Confirmed `engine-tests.yml` runs Python compile/unit tests, Node syntax/auth tests, and Kotlin compile only; this is not Android runtime or render E2E evidence. No tests were executed during this audit turn.
- Audit report commit: `c759e08b56fc2dcbf4372e2e8feebad423035a50` on `phase-0/audit-progress`. Fetched report contains Section 59; blob SHA `ec58a9a5fd67968b8c271ccdf0d6128c554a7164`.
- No production source changes. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 remains NOT STARTED and unauthorized; no APK build.
- Next: consolidate the complete Phase 0 evidence and acceptance checklist, verify roadmap/handoff consistency, and identify what can be tested safely within the authorized audit phase. Do not change the percentage without completed acceptance evidence.

### 2026-12-08 — Provider audit reconciliation, CI evidence, and shared checkpoint
- Re-audited `task_router.py`, `provider_config.py`, `usage_tracker.py`, `llm_hub.py`, and the provider test files on the current code-bearing baseline. Confirmed prior quota/capability/catalog/probe gaps and documented test coverage limits.
- Added AUD-116: `usage_tracker.refresh_live_catalog_and_limits()` filters OpenRouter models by zero prompt price but does not verify zero completion price; `provider_config._is_openrouter_free_model()` does check both. This affects `dynamic_models`, which currently is not consumed by the selector (AUD-78), so direct Auto-routing impact is not claimed.
- Reconciled finding IDs: OpenRouter Free Router capability evidence is cross-referenced to existing AUD-100; existing Extensions AUD-96/AUD-97 are not reused. AUD-116 is the unique new ID.
- Verified GitHub Actions `Engine Tests` run `47639290315` on code-bearing `main@a3c24864851aad70155d4c580ac560daf840bb52`: Python compile + unittest discovery, Bridge/auth JS syntax and node test, and Android Kotlin compile all succeeded. No APK was packaged. `main` HEAD at check was `3878a15c1f8590dc5a6ae7cd0aecd6f02f5b9c80`; compare shows 9 documentation-only commits and no source/workflow/test changes after the CI code baseline.
- Reconciled scorecard: UI mapping is 12/12 per roadmap Section 38; numeric Phase 0 scoring has been retired. Test inventory stays 7/8; CI success does not prove Android device, provider live, fault-injection, render/TTS E2E, or media output validation.
- Audit report latest commit: `fa59f1e6c604c79ba6ab4ed235d4c2bffb04ab7f` on `phase-0/audit-progress`. Roadmap latest commit: `4ff16ffc46f8d5603c988f22100ef7d207f28c78` on `docs/content-studio-roadmap`.
- Updated `PROJECT_MEMORY.md` as canonical checkpoint in main commit `5d48d1fbd562e272b8b222fddf117dc2e0a9565f`.
- No product source code changed; no tests were executed by this session; no provider live request/key was used; no PR was merged; no APK built. Phase 0 remains IN PROGRESS at retired numeric progress tracking; Phase 1 remains NOT STARTED and unauthorized.
- Next: continue Phase 0 source reconciliation for project metadata save/load, render artifact validation, and UI → Bridge → engine → output → persistence contracts. Close acceptance criteria only with evidence; do not start Phase 1 before owner approval.
### 2026-12-08 — Follow-up reconciliation with latest audit branch head
- Rechecked branch refs after parallel documentation updates. Latest audit report branch head is now `c759e08b56fc2dcbf4372e2e8feebad423035a50`, with Sections 55–59; latest roadmap remains `4ff16ffc46f8d5603c988f22100ef7d207f28c78`.
- Newer report sections 58–59 strengthen P0-065/P0-066 with final video FFprobe and TTS integrity gaps, and inventory missing Bridge render-route tests, UI polling/restart tests, render-job persistence tests, final media validation tests, TTS validation tests, project metadata recovery tests, and fault-injection coverage AUD-110–AUD-115.
- Confirmed the provider audit additions are present in latest report: AUD-116 is unique; OpenRouter Free Router capability evidence cross-references existing AUD-100; existing Extensions AUD-96/AUD-97 remain unchanged. No duplicate finding IDs introduced by the provider update.
- Latest main checkpoint commit at recheck: `9177c26f70bed71eebc33f4ada087814437bf38e`; it changes documentation only. Latest code-bearing source baseline remains `a3c24864851aad70155d4c580ac560daf840bb52`; CI run `47639290315` passed on that tree.
- Phase 0 remains IN PROGRESS at retired numeric progress tracking. No source implementation, runtime/device tests, provider live tests, PR merge, branch deletion, or APK build. Phase 1 remains NOT STARTED and unauthorized.
- Next: complete one reconciled Phase 0 acceptance checklist and ensure finding/route inventories agree across audit report, roadmap, and handoff. Then identify which tests can be safely executed without leaving audit-only scope. Do not start Phase 1 without owner approval.
### 2026-12-08 — Roadmap synchronized to latest Phase 0 report
- Updated official roadmap branch to include Sections 58–59 and latest audit branch head `c759e08b56fc2dcbf4372e2e8feebad423035a50`; roadmap commit `3cbda9f10a44436bf838dac7274ba483b4cfe908` on `docs/content-studio-roadmap`.
- The roadmap now records the P0-065/P0-066 final media validation gaps and eight missing test groups from Section 59. Weighted Phase 0 remains IN PROGRESS / NOT ACCEPTED; no acceptance gate is declared complete by CI success alone.
- Canonical memory checkpoint before this handoff update: `cc04479be35b7ad30f8f7870708699a86f906ea1` on `main`.
- No production source changes, test reruns, provider live calls, PR merge, or APK packaging. Phase 1 remains unauthorized.

## 2026-12-08 — Continuation note: CLI persistence contract audit

- Fase 0 remains **retired numeric progress tracking** (audit deliverable completion, not product readiness); Fase 1–7 remain NOT STARTED.
- Added source-level finding **AUD-117 (P1)**: `engine/studio_cli.py` exposes boolean persistence result from `write_project_json()`, but multiple mutating commands ignore it and still return `status: ok` / emit UI sync. Failed metadata writes can therefore be presented as saved. Related malformed JSON fallback is documented separately from Bridge AUD-115.
- Evidence document: `docs/audit/PHASE-0-PERSISTENCE-RENDER-CONTRACT-2026-12-08.md` on `phase-0/audit-progress`, commit `15f1423c44861726aa0528c24195e75b5f759dc5`.
- Roadmap log updated on `docs/content-studio-roadmap`, commit `c4cff48c4df5fe7b04c14d73b2e274898664b00c`.
- No production source changed; no tests run or fault injection performed; no provider live call; no PR merge; no APK build. Continue Phase 0 audit only. Next: inspect remaining route→engine→artifact→persistence contracts, then reconcile the acceptance checklist and repeatable test matrix. Do not begin Phase 1 without explicit approval.


### 2026-12-08 — Fase 0 acceptance reconciliation
- Added audit Section 60 with a criterion-by-criterion status and repeatable validation matrix: CI, Bridge contracts, Android runtime, free-provider verification, workspace persistence, media download/QA, final render, TTS/audio, and recovery/E2E.
- Audit report commit: b1e824fa582299e198cbab02fb8bd562e2a0b887 on phase-0/audit-progress.
- Roadmap log updated to reference that audit commit; Phase 0 remains IN PROGRESS / NOT ACCEPTED and IN PROGRESS. No weighted credit was added.
- Source mapping of visible UI is complete at source level; end-to-end flow-to-persistence mapping, reproducible current test evidence, and owner approval of the Phase 1 backlog remain open.
- No production source changes, no tests run in this update, no provider live calls, no PR merge, and no APK.
- Next: re-fetch current main source HEAD and audit exact project/chat/asset/render/persistence contracts against it; execute audit-only deterministic tests where possible without changing production behavior. Keep Phase 1 unauthorized.

## 2026-12-08 — Continuation note: render artifact isolation

- Phase 0 remains IN PROGRESS / NOT ACCEPTED; this is audit deliverable completion, not product readiness. Phase 1 remains NOT STARTED.
- Added **AUD-118 (P1)**: Android Bridge render writes final MP4 directly into `renders/`; if FFmpeg fails after partial output, catch cleanup removes only `.tmp_render`, not the partial final file. Gallery classifies media inside `renders/` as finished output based on location/extension without job-status or FFprobe validation.
- Evidence: audit report Section 61 commit `ff7704012e9a630750e0d89b50f3b30f0416026e`; supplemental document commit `1682558678fc3de49bf6cd94a569e41d10ad0997` on `phase-0/audit-progress`.
- Roadmap log updated on `docs/content-studio-roadmap`, commit `7dac80e13707fbdc3febd2d2b443b2540847e65d`.
- No production source changed; no FFmpeg fault injection or Gallery runtime test executed; no PR merge, provider live call, or APK build. Continue Phase 0 only.

### 2026-12-08 — Workspace persistence dan render artifact reconciliation
- Revalidasi source pada `main`: `engine/studio_cli.py` blob `5640dd7e0d43e2e7e4459e3b578a558b2fadba7a`; `android/app/src/main/assets/studio-bridge.js` blob `6ff7fd27cef1996a8b4deb08276536047c804fff`.
- Menambahkan Section 62 pada audit branch: memperdalam AUD-115 (project.json rusak diperlakukan sebagai default dan dapat tertimpa), AUD-117 (kontrak persistensi CLI/Bridge berbeda; Bridge write non-atomic), AUD-118 (output final hanya dicek non-zero, tanpa FFprobe; metadata failure dapat meninggalkan artefak), dan AUD-113 (render job Map proses hilang saat restart). Tidak membuat ID duplikat.
- Audit report commit: `3dc1196df16ce95a0ace624f3c07335890696ed7` pada `phase-0/audit-progress`. Roadmap commit: `7a6029343518b42dc9b3e178a071c92d94300696` pada `docs/content-studio-roadmap`.
- Verifikasi statis saja; tidak ada fault injection, test run, device/E2E, provider live request, perubahan production source, PR merge, atau APK build. Fase 0 tetap IN PROGRESS / NOT ACCEPTED; Fase 1 tetap NOT STARTED dan tidak diotorisasi.
- Berikutnya: konsolidasikan checklist acceptance Fase 0 dan lakukan test deterministik audit-only yang sudah tersedia tanpa mengubah production behavior. Jangan menaikkan persentase sebelum ada bukti gate yang benar-benar lulus.
### 2026-12-08 — PR hardening CI dan integrasi
- PR #2 head `359462d329720ab262c7825b908d7168f27c2657`, base SHA lama `404e4524ffd8dc156fd674bbe48ff3a2fc3c7d0e`, OPEN/DRAFT. Quality Gates run `47605371491` (PR) dan `47605368582` (push) SUCCESS: Python compile/unit tests + Node syntax/regression tests.
- PR #2 memuat perbaikan project JSON fail-closed/atomic write, FFprobe + atomic render publication, render-job persistence/recovery, workspace path security, free-only routing, dan fail-closed director/media. Regression test yang ada belum menguji fault injection project corrupt/write failure, FFmpeg partial output/FFprobe failure/metadata failure, full render E2E, atau Android runtime.
- HEAD main saat checkpoint `311b2b40a08cac541e2e6d0dc0e7f7d5bc743032`; tidak ada CI run/status terdeteksi pada SHA tersebut. PR #2 diverged terhadap main: 120 ahead/153 behind; tidak mergeable. PR #1 juga DRAFT dengan base `codex/stabilization-audit`, bukan main.
- Jangan merge atau menghapus branch PR tersebut. Next: baseline branch dari HEAD main, review dan port selektif, tambahkan fault-injection tests, lalu CI Python/Node/Kotlin pada SHA yang sama. Setelah itu baru Android device/E2E dan provider live tests.
- Fase 0 tetap IN PROGRESS / NOT ACCEPTED; tidak ada source production change, PR merge, atau APK build. Fase 1 tetap NOT STARTED.
### 2026-12-08 — Main baseline CI verification
- Added non-production CI marker `tests/ci-trigger.md` on `main`; commit `249da70c23a58d6528d88b9940d4d7cb9c164992` triggered Engine Tests run `47957563895`.
- Python compile, Python unittest discovery, Bridge/auth JS syntax, and Bridge auth Node tests PASS on that exact main SHA.
- Android Kotlin compile job has completed SDK setup and is still IN_PROGRESS at checkpoint; do not mark it PASS until the workflow reports completed/success.
- No APK packaging. Fase 0 remains retired audit scorecard. Fase 1 remains NOT STARTED.
### 2026-12-08 — Main baseline CI completed
- Run `47957563895` completed SUCCESS on `main` commit `249da70c23a58d6528d88b9940d4d7cb9c164992`.
- PASS: Python compile, Python unittest discovery, Bridge/auth JS syntax and tests, Android Kotlin `:app:compileDebugKotlin`.
- APK packaging was NOT RUN. CI does not cover device/UI, actual FFmpeg/FFprobe E2E, persistence/render fault injection, or provider live checks.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; no source production change or PR merge. Phase 1 remains NOT STARTED.
## Latest continuation — 2026-12-08 (Phase 0 persistence/render candidate)
- Branch: `phase-0/fix-project-json-fail-closed`; Draft PR #3: https://github.com/vinzhy80/Ghjs/pull/3.
- Candidate head at this checkpoint: `1a127b1c48a9daabf0b60c62fec8fc2c6cdea791`. Latest documentation memory commit on main: `4b56331314121bf2a86880199f48633adadd02b4`.
- Python CLI project metadata: existing malformed JSON/non-object now raises; write refuses corrupt existing metadata; valid writes avoid mutating caller data.
- Android Bridge project metadata: strict JSON object validation, atomic write with unique temp file/fsync/rename, cleanup on failure; listing preserves defaults for missing legacy project.json but surfaces corrupt metadata as project_error.
- Render: temporary output inside .tmp_render; FFprobe validates video stream, positive duration, exact dimensions; rename into renders only after validation; rollback final artifact if metadata persistence fails.
- Tests: 54 Python tests PASS; 14 Node tests PASS, including fake-FFmpeg/fake-FFprobe success, probe rejection, metadata-write rollback, corrupt metadata preservation, atomic rename failure, and legacy missing metadata initialization. The fake-binary tests are deterministic unit tests, not Android runtime/real FFmpeg E2E.
- CI run `47959469078`: Python/Node job SUCCESS; Android Kotlin compile still IN_PROGRESS at checkpoint. Verify the latest run for candidate head before claiming complete CI success.
- Do not merge PR #3 until Kotlin compile succeeds and code review is complete. No APK packaging.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED. Next: complete CI status; inspect PR diff; then tackle durable render job persistence/recovery and Android device/full workflow E2E, followed by free-provider live/end-to-end checks. Update percentage only when acceptance gates are evidenced.

## 2026-12-08 — latest candidate checkpoint (durable render jobs)
- Draft PR #3: https://github.com/vinzhy80/Ghjs/pull/3; branch `phase-0/fix-project-json-fail-closed`; candidate head `a641fe70a83f4508cf5d9c4846f93fa66d703dda`.
- Bridge persists render job snapshots to `.contentstudio/render-jobs.json` atomically. Progress/status mutations are persisted. On process restart, previously running jobs are recovered as `interrupted`, not silently reset to `idle`. Added regression coverage for progress persistence and restart recovery.
- Latest CI `47959973952`: Python compile + 54 Python tests PASS; Node syntax/auth + 15 Node tests PASS; Kotlin compile still IN_PROGRESS at checkpoint.
- Prior candidate `1a127b1c48a9daabf0b60c62fec8fc2c6cdea791` had full Engine Tests SUCCESS, including Kotlin compile, but it predates durable job persistence. Do not use that as proof for the newer head.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. PR #3 not merged. Phase 1 NOT STARTED. No APK packaging.
- Next: verify Kotlin compile on `a641fe7`; update PR body; continue real Android render/device E2E and free-provider end-to-end verification.

## 2026-12-08 — PR synchronized with latest main
- PR #3 head is merge commit `f414ee8308b4c6d9bb894cc69a5ab127255e8fcd`; branch `phase-0/fix-project-json-fail-closed` is now 25 commits ahead and 0 behind main. PR remains DRAFT, not merged.
- Prior source parent `a641fe70a83f4508cf5d9c4846f93fa66d703dda` had full Engine Tests SUCCESS in PR run `47959983171`. Fresh PR run `47960242574` on exact merge head: Python/Node job SUCCESS; Kotlin compile still IN_PROGRESS.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Phase 1 NOT STARTED. No APK packaging.
- Next: verify Kotlin result on exact merge head; keep PR draft; then continue device/full render E2E and live free-provider flow verification. Do not claim Phase 0 complete from CI alone.


## 2026-12-08 — Phase 0 regression coverage: FFmpeg partial-output failure
- Added deterministic Bridge regression test on branch `phase-0/fix-project-json-fail-closed`, commit `31cf8ca9c142c9e0c92c87ca8eb28d096289c8b7`: fake FFmpeg writes a partial temporary MP4 and exits non-zero; the test asserts job error, no final MP4 in `renders/`, and temporary render directory cleanup.
- CI run `47960765727` on that exact commit: Python compile + 54 Python tests PASS; Node syntax + 16 Node tests PASS, including the new partial-output failure test. Android Kotlin compile was still IN_PROGRESS at this checkpoint; do not claim full CI success until it completes.
- PR #3 remains DRAFT and unmerged. Latest compare against main: candidate 26 commits ahead / 2 behind; the two main-only commits are documentation updates to `PROJECT_MEMORY.md` and `SESSION_HANDOFF.md`, not product source changes. Reconcile before merge/review.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. This additional test strengthens AUD-118 coverage but does not close Android runtime/real FFmpeg, full UI→Bridge→engine→output E2E, or live free-provider acceptance. Phase 1 NOT STARTED. No APK packaging.


## 2026-12-08 — CI complete for partial-render regression candidate
- CI run `47960765727` completed SUCCESS on source commit `31cf8ca9c142c9e0c92c87ca8eb28d096289c8b7`: Python compile + 54 Python tests PASS; Node syntax + 16 Node tests PASS; Android `:app:compileDebugKotlin` PASS. APK packaging was not run.
- The added FFmpeg fault-injection test passed: fake FFmpeg writes a partial temporary output and exits with code 17; Bridge reports error, removes the temporary render directory, and publishes no final MP4.
- Candidate branch was synchronized with latest main using a two-parent merge commit `a8a0260ca58ca816bc044f5d1760a8e4af64dab1`. Compare main..candidate is 27 ahead / 0 behind. The merge adds only current `PROJECT_MEMORY.md` and `SESSION_HANDOFF.md`; implementation/test tree is unchanged from CI-tested source commit `31cf8ca9c142c9e0c92c87ca8eb28d096289c8b7`. No CI run was generated for the docs-only merge commit itself.
- PR #3 remains DRAFT and unmerged. Phase 0 remains IN PROGRESS / NOT ACCEPTED; the new fault-injection test improves AUD-118 coverage but does not close real Android FFmpeg/FFprobe, Android device/UI, full UI→Bridge→engine→output E2E, or live free-provider verification. Phase 1 NOT STARTED. No APK packaging.


## 2026-12-08 — CLI persistence contract and render-job recovery hardening
- Candidate branch `phase-0/fix-project-json-fail-closed`, current source/test head `888e321ed9a910e4d99e07f753a871a3a6eca52f`.
- Closed the CLI false-success path for project metadata: `write_project_json()` now raises when durable persistence fails, so project/script/scene/voice/audio/publish mutators cannot continue to emit UI sync or return success after a failed write. `write_json_file()` now uses a unique same-directory temporary file, flush + fsync, atomic replace, and cleanup on failure.
- Added Python regression tests for mutator failure propagation and atomic replace failure preserving the old file/cleaning temporary files.
- Render job recovery now records malformed state/invalid entries as recovery errors; the status endpoint returns an explicit error instead of reporting idle when previous state cannot be trusted. Valid records remain recoverable; corrupt state files are preserved. Added two Node regression tests.
- Latest CI run(s) for exact source/test head `888e321ed9a910e4d99e07f753a871a3a6eca52f`: Python compile + 56 Python tests PASS; Node syntax + 18 Node tests PASS. Android Kotlin compile remains IN_PROGRESS at checkpoint; do not mark full CI complete until it finishes. APK packaging not run.
- PR #3 remains DRAFT/unmerged; candidate compares 34 ahead / 0 behind main. Phase 0 remains IN PROGRESS / NOT ACCEPTED: new tests and source fixes address persistence/recovery defects, but do not satisfy Android device/UI, real FFmpeg/FFprobe, complete user-flow E2E, or live free-provider acceptance. Phase 1 NOT STARTED.


## 2026-12-08 — CI completion for persistence/recovery hardening
- CI run `47961624632` completed SUCCESS on exact source/test head `888e321ed9a910e4d99e07f753a871a3a6eca52f`; duplicate run `47961628308` also SUCCESS. Both jobs passed: Python compile + 56 Python tests; Node syntax + 18 Node tests; Android `:app:compileDebugKotlin`. APK packaging was NOT RUN.
- The candidate remains a draft; CI does not substitute for real Android device/UI, real FFmpeg/FFprobe, complete UI→Bridge→engine→output E2E, or live free-provider verification. Phase 0 remains IN PROGRESS / NOT ACCEPTED and Phase 1 NOT STARTED.


## 2026-12-08 — Android runtime/provider contract and render-job persistence hardening
- Draft PR #3 candidate source/test head: `24d5c501352f1415c76a208167dc6df2c1f881b2` on `phase-0/fix-project-json-fail-closed`.
- Android `StudioRepository`: Bridge readiness now requires explicit `/health` status `ok`; `serverRunning` is consistent with the valid health response. Provider/model selection updates ChatController and StateFlow only after `StudioApiResponse.isOk`. Provider test-and-save requires both HTTP success and `ok=true` in response body.
- Render job persistence: tracked job mutations now record a persistence error when atomic snapshot fails; the status endpoint surfaces it instead of silently presenting stale state. A later successful full snapshot clears transient errors. Render completion asserts durable status; if persistence fails after project metadata committed an output path, the valid published artifact is preserved rather than leaving metadata pointing to a deleted file.
- Regression coverage added for Android runtime/provider contracts, render state persistence failure/retry, and published-output consistency when final job-state persistence fails.
- CI run `47963852895` SUCCESS on exact candidate head: Python compile + 56 tests PASS; Node syntax + 20 tests PASS; Android `:app:compileDebugKotlin` PASS. No APK packaging.
- PR #3 remains DRAFT/unmerged. Main comparison: 45 ahead / 0 behind at this checkpoint. Phase 0 remains IN PROGRESS / NOT ACCEPTED because real Android FFmpeg/FFprobe, physical device/UI, complete UI→Bridge→engine→output E2E, and live free-provider verification remain open. Phase 1 NOT STARTED.


## 2026-12-08 — Phase 0 continuation: PR #3 CI and branch reconciliation
- Current main HEAD at review: `1ba579a02ad683442176df652831f3cce68c464d`. PR #3 remains OPEN/DRAFT, unmerged. Candidate branch `phase-0/fix-project-json-fail-closed` compares 46 ahead / 0 behind main.
- Candidate source/test SHA `24d5c501352f1415c76a208167dc6df2c1f881b2`: GitHub Actions run `47963861347` completed SUCCESS. Python compile + 56 tests PASS; Node syntax + 20 tests PASS; Android `:app:compileDebugKotlin` PASS. APK packaging NOT RUN.
- Candidate implementation includes fail-closed project metadata, atomic persistence, render-job durable state/recovery, render failure publication protections, Bridge health/provider UI contract checks, and regression tests. All remain on the unmerged candidate branch.
- CI is not evidence for physical Android device/UI, real FFmpeg/FFprobe integration, full project→AI→scene→render→Gallery→restart E2E, or live free-provider availability. No device/runtime/E2E/provider test was run in this continuation; no product source was changed; no PR merged.
- Audit report Section 68 committed on `phase-0/audit-progress`: `14cc1fa091e1b4bc4e05a3740ffba3a5127e5c49`. Roadmap update committed on `docs/content-studio-roadmap`: `680f036289dd86d113cd13c4b0035696af35b0f7`.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED, IN PROGRESS; Phase 1 NOT STARTED and unauthorized. Next: continue closing remaining Phase 0 acceptance evidence—real Android runtime/device workflow and full UI-to-output persistence/restart E2E, then verify free-provider AI end-to-end. Do not merge PR #3 or raise the percentage until gates are met.


## 2026-12-08 — Android test-discovery defect correction
- Found two methods in `tests/test_android_runtime_security.py` were nested after `unittest.main()`; unittest discovery did not register them. Moved both methods into the test class and moved the main guard to EOF.
- Candidate commit: `ddd6cda274d4100738db1972869cbf5e1aa2da6c`. Expected Python test count +2 relative to the prior 56; CI for this exact commit was not visible yet. Do not claim pass until verified.
- PR #3 remains OPEN/DRAFT and unmerged. Candidate compare: 47 ahead / 2 behind. Reverse diff confirms main-only commits touch only `PROJECT_MEMORY.md` and `SESSION_HANDOFF.md`; source/test files have no main-only changes. Keep docs ancestry reconciliation as a pre-merge task.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; this is test harness correction, not proof of runtime acceptance. Real Android FFmpeg/FFprobe, physical device/UI, complete project→AI→scene→render→Gallery→restart E2E, and live free-provider verification remain open. Phase 1 NOT STARTED. No APK packaging.


## 2026-12-08 — CI result for test-discovery correction
- Candidate commit `ddd6cda274d4100738db1972869cbf5e1aa2da6c`: Python compile + **58 tests PASS**; Node syntax/authentication checks + **20 tests PASS**. Verified from run `47966396467` logs.
- Android `:app:compileDebugKotlin` remained IN_PROGRESS at last check; overall workflow not yet successful for this commit. Do not overstate CI result.
- PR #3 remains OPEN/DRAFT. Candidate comparison is 47 ahead / 4 behind main; reverse diff shows main-only changes limited to PROJECT_MEMORY.md and SESSION_HANDOFF.md. Reconcile before merge.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; no physical Android/device, real FFmpeg/FFprobe, full E2E/restart, or live provider acceptance yet. No APK packaging.


## 2026-12-08 — Full CI success after Android test-discovery fix
- Exact candidate commit `ddd6cda274d4100738db1972869cbf5e1aa2da6c` passed push run `47966396467` and PR run `47966405098`: Python compile + **58 tests PASS**, Node syntax/authentication + **20 tests PASS**, Android `:app:compileDebugKotlin` PASS. APK packaging NOT RUN.
- The two previously undiscovered Android runtime/provider contract tests now execute and pass.
- PR #3 remains OPEN/DRAFT/unmerged. Candidate is 47 ahead / 6 behind main; reverse comparison confirms main-only commits are docs-only (`PROJECT_MEMORY.md`, `SESSION_HANDOFF.md`). Reconcile docs ancestry before merge.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Physical Android/device UI, real FFmpeg/FFprobe, full project→AI→scene→render→Gallery→restart E2E, and live free-provider verification remain open. Phase 1 NOT STARTED.


## 2026-12-08 — TTS artifact validation hardening
- Candidate PR #3 head d40ed1bbcd4d4422dd8bdb1366f978b227527f7e hardens Bridge and CLI TTS: FFprobe must confirm MP3 audio stream, codec, sample rate, channels and finite positive duration before atomic publication. CLI no longer substitutes 10 seconds when FFprobe fails.
- Added Bridge tests for valid audio, no audio stream and FFprobe failure; CLI tests for actual duration, probe failure preserving prior VO, missing audio stream and malformed FFprobe JSON.
- Bridge TTS run 47966937864 SUCCESS: Python 58, Node 23, Kotlin compile PASS. Latest CLI run 47967153371: Python 62 and Node 23 PASS; Kotlin compile IN_PROGRESS at checkpoint.
- Candidate 54 ahead / 8 behind main; main-only changes are docs-only. PR #3 remains OPEN/DRAFT. Phase 0 remains IN PROGRESS / NOT ACCEPTED; real Edge TTS, device UI, full E2E and live provider gates remain open. No APK.


## 2026-12-08 — TTS validation hardening CI complete
- Candidate head d40ed1bbcd4d4422dd8bdb1366f978b227527f7e passed Engine Tests run 47967153371: Python compile + 62 tests PASS; Node syntax/authentication + 23 tests PASS; Android :app:compileDebugKotlin PASS. No APK packaging.
- Bridge and CLI TTS now validate MP3 via FFprobe before atomic publication. CLI no longer uses 10-second fallback and preserves existing VO when validation fails. P0-066 source/test gates are closed on candidate branch.
- Remaining: live Edge TTS/provider availability, physical Android device/UI, full UI→AI→TTS→render→Gallery→restart E2E. PR #3 remains OPEN/DRAFT/unmerged.
- Candidate 54 ahead / 10 behind main; all main-only commits are documentation-only. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED.


## 2026-12-08 — AUD-103/AUD-104 media integrity candidate work
- Continued Fase 0 on candidate PR #3, latest candidate head `2e165860eb6fb5fcdef2a0a6775d655369594bba`.
- FFprobe QA now fails closed for probe errors, malformed metadata, missing required streams, invalid dimensions, and invalid duration; separate media contracts cover video, audio-only, and images.
- yt-dlp downloads now use per-job staging directories, reject stale-file fallback, require exactly one non-empty artifact and passing QA, and publish unique final paths. Project copies use temporary files and atomic replacement.
- Bridge rejects non-JSON or success-shaped download responses without a real file and QA pass.
- Added six Python QA tests, three Python download isolation/concurrency tests, and three Bridge response-contract tests. Commits are recorded in PR #3 and audit Section 74.
- CI run lookup for latest candidate head has not returned a run. Do not claim these latest tests pass until CI evidence is available. Real Android FFmpeg/FFprobe, device UI, full project-to-video E2E, Gallery and restart recovery remain unverified.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. PR #3 OPEN/DRAFT/unmerged; Phase 1 NOT STARTED; no APK packaging.


## 2026-12-08 — AUD-103 follow-up
- CLI `media_fetcher.py qa` now exits non-zero unless the media result explicitly passes; candidate source commit `bb28ef4f2fda8095af33adf04b671b574b1625cf`.
- Added two CLI exit-code tests; latest candidate head `51ed5932ab82d6a0160974c2d57870b9fed43050`.
- No workflow run is visible for the latest candidate SHA. AUD-103/AUD-104 changes remain committed but not CI-verified. Previous CI run #225 predates these changes and must not be used as their verification.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; PR #3 draft/unmerged; physical device and full E2E gates remain open; no APK.


## 2026-12-08 — Media QA regression CI checkpoint
- Candidate `a757e53c1375ee78295e7a82352ecb511546b098` corrects the subprocess stub in the new QA regression tests.
- Engine Tests run #250 (`47969193109`): Python compile + **73 tests PASS**; Node syntax/auth + **26/26 PASS**. Android Kotlin compile remains IN_PROGRESS at last check.
- Runs #246/#247 on previous candidate `51ed5932..` had Python test failures (4 failures, 2 errors); the test harness was corrected and the new Python/Node run is green.
- Do not mark full CI green until Kotlin completes. AUD-103/AUD-104 code and test coverage are candidate-only, not merged to main. Device FFmpeg/FFprobe, full project-to-video E2E, Gallery/restart and live free-provider gates remain open.
- Phase 0 retired numeric progress tracking; PR #3 OPEN/DRAFT/unmerged; Phase 1 NOT STARTED; no APK.


## 2026-12-08 — AUD-105 library copy boundary candidate
- Candidate commits `68d2aa82`, `4f024d48`, `88f38ecd` add canonical containment checks for workspace root, target directory, library category and source; reject traversal and symlink escapes; copy via unique temporary file and rename.
- Six Node regression tests cover traversal, target/source/workspace/category symlink escapes and successful copy.
- Candidate head `307c2d6c2c85beb0b1f6053a7740e535f6d07261`, CI run #262: Python compile + 73 tests PASS; Node syntax/auth + 32 tests PASS; Android Kotlin compile IN_PROGRESS at last check.
- AUD-103/AUD-104 media QA/download hardening is included in the candidate tree. No device/runtime or full production E2E is claimed. Phase 0 remains IN PROGRESS / NOT ACCEPTED; PR #3 draft/unmerged; no APK.


## 2026-12-08 — AUD-106 audio mastering containment checkpoint
- Candidate Bridge commit `727dcca0f5f08c41d9d151147ba93312e827edc1` confines audio mastering to canonical workspace files, rejects absolute/traversal/NUL/symlink escapes and unsupported extensions, and verifies regular input files.
- Four Node regression tests cover traversal, absolute path, symlink escape, and valid audio output.
- Candidate SHA `9d62689abc7e8f1878ea687106d45f26294d1b04`, CI #268: Python 73 tests PASS; Node 36 tests PASS; Android Kotlin compile still IN_PROGRESS at last check.
- Previous run #266 failed because parallel download tests patched the global QA function concurrently; test harness corrected in `9d62689a`, and run #268 now passes Python/Node.
- AUD-105 full CI on run #262 is SUCCESS (Python 73, Node 32, Kotlin compile PASS). AUD-106 awaits Kotlin completion. No physical-device/E2E proof, no APK.


## 2026-12-08 — AUD-103–AUD-106 full CI success
- Candidate PR #3 head `9d62689abc7e8f1878ea687106d45f26294d1b04`, Engine Tests run #268 `47969999102`: **SUCCESS**.
- Python compile + 73/73 tests PASS; Node Bridge syntax/auth + 36/36 tests PASS; Android `:app:compileDebugKotlin` PASS. No APK packaging.
- Candidate covers fail-closed media QA, isolated concurrent media download, canonical workspace/library copy containment, and audio mastering path containment. Audit Section 79 records details.
- CI does not prove physical Android FFmpeg/FFprobe, real network download, full production E2E, Gallery/restart, or live free provider behavior.
- PR #3 remains OPEN/DRAFT/unmerged. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED; no APK.


### 2026-12-08 — AUD-121 usage ledger persistence audit
- Revalidated PR #3 #268 through GitHub job details: run `47969999102` completed SUCCESS; Python compile + 73 tests PASS, Node syntax/auth + 36 tests PASS, Android `:app:compileDebugKotlin` PASS. PR #3 remains OPEN/DRAFT/unmerged. This is candidate CI evidence only; no physical device/runtime/E2E/provider-live evidence.
- Continued Phase 0 source audit on code-bearing `main`. Found AUD-121 in `engine/usage_tracker.py`: ledger write failures are silently ignored by callers; fixed `.tmp` path and unlocked read-modify-write permit races/lost updates; malformed existing ledger is treated as empty/default and can be overwritten on subsequent mutation.
- Added Section 80 / AUD-121 to `phase-0/audit-progress`, commit `07b0406079a0c32d7ce337ff0b1fca36f52ca924`. Finding remains OPEN and source-level; no production code changed, no tests/fault injection/provider live calls run.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED/unauthorized. No merge, APK packaging, or roadmap percentage change.
- Next: continue code-evidenced audit of chat/session lifecycle and generation state; verify whether existing AUD-51–AUD-54 remain present on current main, then consolidate acceptance tests and close findings only with evidence. Keep PR #3 draft until required gates and ancestry review are complete.


### 2026-12-08 — Revalidasi chat/session persistence
- Revalidated existing findings against current code-bearing main; AUD-54 remains open: Bridge DELETE session handler unlinks transcript without stopping/invalidating the matching active chat process, while the process exit callback can still call `saveSession(session)`. Main Bridge blob: `6ff7fd27cef1996a8b4deb08276536047c804fff`.
- AUD-53 remains open: `engine/operator.py::save_chat_history()` still swallows all write exceptions and returns no persistence status. Main blob: `d83ff989f826a1d57d614d35937ee6ffdf253d43`.
- Added audit Section 81 revalidation (no duplicate finding IDs), commit `09b209d05929bbd52668f034ef4789241b0b7461` on `phase-0/audit-progress`. AUD-121 was recorded in Section 80, commit `07b0406079a0c32d7ce337ff0b1fca36f52ca924`.
- No production source changes or tests/fault injection run. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED/unauthorized; PR #3 remains draft/unmerged; no APK.
- Next: continue Phase 0 audit by reconciling attachment upload/consumption and generation state/cancellation against current main, then update acceptance evidence. Do not claim runtime closure without Android device access.


### 2026-12-08 — AUD-122 multimodal attachment delivery
- Traced Android upload → Bridge `--file` → operator `run_agent_turn(attachments=..)` → `llm_hub.build_vision_content/encode_attachment`. Found a source-level functional gap: uploads accept up to 25 MiB, but multimodal encoding rejects source files >6 MiB before resize; video is silently omitted when FFmpeg/contact-sheet extraction is unavailable; absent/invalid attachment encoding can still proceed as text-only; CLI fallback ignores attachments entirely. This can make UI look as though an attachment was analyzed when it was not.
- Added AUD-122 / Section 82 to `phase-0/audit-progress`, commit `de7c5ceb76cbf3a5bae962943bf637054e2a23ab`. OPEN, source-level only; no production patch/tests/device/provider run.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; no percentage change, no APK, no PR merge. Existing AUD-121, AUD-53, AUD-54 remain open.
- Next: inspect generation/render orchestration for state transitions, cancellation, and restart recovery; then prepare a deterministic remediation/test sequence for open P1 findings.


### 2026-12-08 — AUD-123 render lifecycle/recovery audit
- Inspected `executeRenderPipeline()` and workspace render/status routes. Found job state only in process-memory `renderJobs Map`, no durable manifest/restart reconstruction, no render cancel route/process handle, and output acceptance checks only existence + nonzero size (no FFprobe stream/duration/resolution validation). Failure cleanup removes `.tmp_render` but may leave partial final output in `renders/`, where Gallery indexes by media extension.
- Added AUD-123 / Section 83 to `phase-0/audit-progress`, commit `046dd60f0c4e765bf122befd02bbb13895a62f51`. OPEN source-level; no runtime/device render, FFprobe, restart or cancel tests.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. AUD-121, AUD-122, AUD-123, AUD-53, AUD-54 remain open. PR #3 still draft/unmerged; no APK.
- Next: continue inspect Gallery indexing/reconciliation and project output metadata behavior, then audit app/bridge startup and lifecycle on Android-specific code. Prioritize testable remediation plan; do not close runtime gates by source review alone.


### 2026-12-08 — Gallery cross-check for render recovery
- Reviewed `buildGalleryTree()` / `handleMediaIndex()`: Gallery scans media extensions and folder names, not render job state or FFprobe validity. A partial/corrupt `final_*.mp4` left by failed mux can be classified as finished. Gallery rescans persisted files after Bridge restart, but it cannot reconstruct active/interrupted render progress because the render job Map is volatile.
- Added Section 84 cross-evidence under AUD-123 on `phase-0/audit-progress`, commit `797f59f076c0d3b213de8d8b59121dbb9a10db6c`.
- Current open blockers: AUD-53/54 chat persistence/deletion races; AUD-121 usage ledger durability/concurrency; AUD-122 silent multimodal attachment omission; AUD-123 render job recovery, cancellation, FFprobe validation and Gallery publication gating. All are source-level findings; no runtime/device proof.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. PR #3 remains draft/open/unmerged. No APK.


### 2026-12-08 — Remediasi AUD-122 dan AUD-123 (candidate PR, belum merge)
- AUD-122 candidate PR #7: https://github.com/vinzhy80/Ghjs/pull/7, branch `phase-0/remediate-aud-122`. `engine/llm_hub.py` kini mencoba resize gambar sebelum batas payload; lampiran gagal/di-skip menyebabkan error 422 yang eksplisit, bukan request text-only; fallback CLI dilewati jika request membawa lampiran. Ditambahkan 4 tes regresi.
- Validasi AUD-122: run awal menemukan satu kegagalan pada test mock karena `os.path.exists` untuk fixture palsu; test diperbaiki pada commit `92ea4a81a6c15066cce1c5199622473f1eb59e4d`. CI ulang masih berjalan pada saat handoff ini; jangan menandai PASS sebelum seluruh job selesai. Tidak ada panggilan provider live atau pengujian perangkat.
- AUD-123 candidate PR #8: https://github.com/vinzhy80/Ghjs/pull/8, branch `phase-0/remediate-aud-123-validation`. Bridge kini wajib memeriksa stream video, stream audio, dimensi, dan durasi dengan FFprobe sebelum job berstatus done; output parsial dihapus pada kegagalan agar tidak tertinggal sebagai item Gallery. Ditambahkan 2 Node source-contract tests.
- Batas AUD-123: validasi FFprobe belum dijalankan di Android nyata; belum ada durable render-job manifest/restart recovery atau cancellation/process control. PR #8 draft/open/unmerged; CI berjalan.
- PR #4 (AUD-121), #5 (AUD-54), #6 (AUD-53), #7 (AUD-122), dan #8 (AUD-123) adalah candidate changes terpisah, seluruhnya perlu CI, review, dan merge terkontrol; jangan menganggap perubahan branch PR sudah ada di main.
- Phase 0 tetap retired numeric progress tracking; belum ada bukti penerimaan yang cukup untuk menaikkan persentase. Phase 1 belum dimulai. APK/build packaging tetap ditunda. Berikutnya: selesaikan CI dan perbaiki setiap kegagalan, lanjutkan durable render job state/recovery dan concurrency safety ledger, kemudian susun uji Android nyata untuk FFmpeg/FFprobe, end-to-end produksi, Gallery, dan restart.


### 2026-12-08 — AUD-123 render state recovery + CI coverage correction
- Extended PR #8 branch `phase-0/remediate-aud-123-validation`: render job snapshots are atomically written to `renders/.render-job.json`; render progress updates persist snapshots; a persisted `running` job discovered after Bridge restart is reported as `interrupted` instead of incorrectly returning `idle`. This records interrupted state but does not resume FFmpeg work automatically.
- Added Node contract test for durable snapshot/restart-state recovery. Updated Engine Tests workflow on PR #7/#8 branches to run all `tests/*.test.js`; previous workflow only ran bridge-auth tests and therefore did not execute new Node contracts.
- AUD-122 current candidate branch head `dceebb76ddc20c9d94c507ee08832ae4b23bcc43`: Python 53 tests PASS and Node 4 tests PASS in run `47974272839`; Android Kotlin compile was still IN_PROGRESS at last check. Earlier attempts exposed fixture mocking defects; those were corrected. Do not use earlier failing runs as final candidate result.
- AUD-123 candidate branch head `0f0a5ceb1ecd8ec6b7be3313721cd35d064c1b6d`: Python tests PASS; Node/Kotlin jobs are still running at last check. Earlier source-only candidate run before durable snapshot extension had Python 49 tests PASS and Node 6 tests PASS; not final head.
- PR #7 and #8 remain draft/open/unmerged. No Android device runtime validation has been performed; FFprobe manifest persistence is CI/source-contract evidence only. Phase 0 remains IN PROGRESS / NOT ACCEPTED; no APK.


### 2026-12-08 — CI update AUD-122/AUD-123
- AUD-122 branch head `dceebb76ddc20c9d94c507ee08832ae4b23bcc43`: Python 53/53 PASS and Node 4/4 PASS in run `47974272839`; Android Kotlin compile still IN_PROGRESS at last check. Run includes the corrected resize test fixture.
- AUD-123 branch head `0f0a5ceb1ecd8ec6b7be3313721cd35d064c1b6d`: Python 49/49 PASS and Node 7/7 PASS in run `47974375225`; Android Kotlin compile still IN_PROGRESS at last check. Node checks include FFprobe validation ordering, failed-output cleanup, and durable render job recovery source contracts.
- These results are candidate-branch CI only. No real Android FFprobe/render/restart run has been performed. Both PRs remain draft/open/unmerged; Phase 0 remains IN PROGRESS / NOT ACCEPTED.


### 2026-12-08 — AUD-124 workspace deletion/render lifecycle race
- Continued Phase 0 source audit on current code-bearing `main` (`fa4faf9211162ad65a4bb843615347c53776873d`).
- Found AUD-124 / Section 85: both `DELETE /workspaces/:name` and `DELETE /api/projects/:name` call `deleteWorkspace()` without checking or cancelling an active render. The deletion recursively removes the workspace while `executeRenderPipeline()` can still be running asynchronously against paths under that workspace; the render job remains in the in-memory Map. Recreating the same workspace name before the old process exits creates a path/identity race. Static source finding only; no race test/device reproduction.
- Recorded finding on `phase-0/audit-progress`, commit `2b38f9635a6a08c9038727f434b9e64dcc23bd8e`. No production code changed.
- Revalidated AUD-123 candidate PR #8 exact head `0f0a5ceb1ecd8ec6b7be3313721cd35d064c1b6d`: Engine Tests run `47974375225` completed SUCCESS (run #299); candidate CI evidence only. PR #8 remains draft/open/unmerged. PR #4–#8 remain separate draft candidates and must not be assumed present on main.
- Fase 0 remains **retired audit scorecard**. Open evidence gates include physical Android FFmpeg/FFprobe, full UI→Bridge→engine→output workflow, Gallery/restart, live free-provider behavior, and deterministic concurrency/fault-injection tests for persistence and lifecycle findings. Fase 1 NOT STARTED/unauthorized. No APK packaging.
- Next: continue Phase 0 audit of Android startup/Bridge lifecycle and workspace/session cleanup interactions; prepare a single prioritized acceptance matrix. Do not modify production code or begin Phase 1 until explicitly authorized.

### 2026-12-08 — AUD-125/AUD-126 Android runtime audit checkpoint
- Continued Phase 0 source audit on `main` at baseline `fa4faf9211162ad65a4bb843615347c53776873d`.
- AUD-125: Android `BootstrapInstaller.install()` and `LinuxRuntimeManager.extractStudioCore()` write ZIP entries directly under destination without canonical-path containment checks; bootstrap SYMLINKS entries also lack safe link-path/target validation. Bootstrap download script has no pinned checksum verification. Source-level security finding; no malicious archive reproduction or patch.
- AUD-126: `ensureServerRunning()` and `startBackgroundNodeServers()` have no lifecycle-wide synchronization around health-check/stop/spawn/handle publication. Concurrent callers from Activity resume, watchdog, and HTTP recovery can race and spawn duplicate Node Bridge processes; source-level finding only.
- Findings committed to `phase-0/audit-progress`, commit `484b720756272ce0e38562a444979a5a6fa0ba9d` (Sections 86–87).
- No production code changed. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED/unauthorized. Continue source audit and acceptance matrix; no APK packaging.
### 2026-12-08 — AUD-127 Android test coverage checkpoint
- Android Gradle module declares `testInstrumentationRunner` but `android/app/build.gradle.kts` has no JUnit/AndroidX test dependencies; repository Android tree has no `src/test/` or `src/androidTest/` directories at audited baseline. Existing engine CI does not exercise Kotlin runtime/bootstrap/service/Bridge/MediaStore lifecycle.
- Recorded AUD-127 in Phase 0 audit Section 88, branch `phase-0/audit-progress`, commit `6b4c4b142845b513a1245f7ebcf722e3b2dbd568`. This is an acceptance/coverage gap, not a reproduced runtime bug.
- Previous audit findings AUD-125/AUD-126 are documented in Section 86–87. No production code or test harness changed. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED/unauthorized; no APK.

### 2026-12-08 — AUD-128 provider quota fallback audit
- Source review menemukan blok fallback terakhir pada `engine/task_router.py::select_best_route()` mengabaikan `_quota_ok()` setelah kandidat prioritas/fallback kosong. Jika semua provider terkonfigurasi berstatus exhausted, router masih dapat mengembalikan provider pertama yang modelnya cocok.
- Dicatat sebagai AUD-128 / Section 89 pada `phase-0/audit-progress`, commit `79d3135b525fedd439a72e551568b0e131833c56`. Source-level finding; belum ada patch atau regression test.
- Audit lanjutan memeriksa Android lifecycle entry points dan AI routing. `MainActivity.onResume()` dapat memanggil `ensureServerRunning()` dari thread terpisah, sedangkan service start/stop juga mengendalikan runtime; ini memperkuat kebutuhan single lifecycle coordinator pada AUD-126. `StudioRepository.deleteWorkspace()` membentuk URL dengan nama workspace tanpa URL encoding; perlu validasi batas nama pada API sebelum diputuskan sebagai temuan terpisah.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Phase 1 NOT STARTED/unauthorized. No production changes, no APK.
 

### 2026-12-08 — AUD-129 workspace deletion while AI chat is active
- Source review menemukan `deleteWorkspace()` menghapus file sesi yang terhubung workspace, tetapi tidak menghentikan child process di `activeChatProcs`. Handler child process masih dapat memanggil `saveSession()` setelah delete dan membuat kembali file JSON sesi; ini dapat menghasilkan sesi yatim dan callback chat terlambat.
- Dicatat sebagai AUD-129 / Section 90 di `phase-0/audit-progress`, commit `b6239b5f684c2688c9315d9ae32ce1bbdb4599ee`. AUD-128 juga diperluas: execution loop `llm_hub.py` hanya melewati kandidat exhausted jika masih ada kandidat berikutnya; kandidat terakhir yang exhausted masih bisa dipanggil. Bukti tambahan ada di commit `71b38d549363d5e8f734d7f2de2c6e893728c0b0`.
- Tidak ada production patch atau reproduksi test pada checkpoint ini. Phase 0 remains IN PROGRESS / NOT ACCEPTED.
 

### 2026-12-08 — AUD-130 Gallery refresh failure state
- `LinuxRuntimeManager.fetchGalleryTree()` returns an empty GalleryTreeResult on HTTP non-200/network/parse exceptions; `StudioRepository.refreshGallery()` overwrites the last visible tree with it. GalleryScreen suppresses the exception and has no distinct loading/error/retry state. A transient Bridge failure is therefore indistinguishable from a genuinely empty Gallery and clears the last in-memory view.
- Recorded as AUD-130 / Section 91 on `phase-0/audit-progress`, commit `82c47fce648634866cf3f70ede386c0312cafb5e`. This is a source-level UI/state defect; no device test and no production patch.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Remaining acceptance blockers include complete endpoint/worker/provider trace, full security/media pipeline audit, repeatable tests on current baseline, Android real-device Gallery/restart + FFmpeg/FFprobe E2E, live free-provider checks, and approved prioritized backlog. Phase 1 remains unauthorized; no APK.


### 2026-12-08 — AUD-131 media symlink boundary + AUD-129 session-delete addendum
- AUD-131 / audit Section 92: `resolveSafeMediaPath()` in Bridge enforces lexical containment using `path.resolve`, but then uses `existsSync/statSync` without canonical realpath containment. Since stat follows symlinks and media stream/thumbnail use this resolver, a symlink planted under an allowed root could potentially expose a file outside that root to an authenticated Bridge caller. Source-level finding only; exploitability not reproduced. Remediation: canonical root/target checks, symlink/TOCTOU-safe open, stream allowlist, symlink regression tests.
- AUD-129 addendum: `DELETE /sessions/:id` unlinks session JSON without terminating `activeChatProcs`; late child-process exit callback may call `saveSession()` and recreate the deleted session. This extends AUD-129, not a duplicate new ID. Add deterministic delete-active-session and late-callback tests.
- Audit branch `phase-0/audit-progress` commit `f8f9f0958537de09f2d95668a0ed9f4783658f9b`. No production patch/device test. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; APK deferred.


### 2026-12-08 — Pull request reconciliation checkpoint
- PR #3 `phase-0/fix-project-json-fail-closed` is OPEN/DRAFT, head `9d62689abc7e8f1878ea687106d45f26294d1b04`, and its latest referenced CI run `47969999102` is SUCCESS (Python 73 tests, Node 36 tests, Kotlin compile per PR verification notes). Current compare against main baseline `68a8a381dbbcf2f6947b580477e1018c3ee78bda` reports **76 ahead / 29 behind** and diverged. Do not merge; rebase/port and rerun CI against current main before considering integration.
- PR #8 `phase-0/remediate-aud-123-validation` is OPEN/DRAFT, head `0f0a5ceb1ecd8ec6b7be3313721cd35d064c1b6d`, based on main `68a8a381dbbcf2f6947b580477e1018c3ee78bda`; CI run `47974375225` completed SUCCESS. Its declared scope is render FFprobe validation and partial output cleanup only; device/E2E remains unverified.
- Neither PR is merged. CI green on candidate branches is not a Phase 0 acceptance pass. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; no APK.


### 2026-12-08 — AUD-128 quota fail-closed remediation in progress
- Current production baseline at start: main `adaf6339b887620f39d3a350b1587542e84dcadd`.
- Draft PR #9: https://github.com/vinzhy80/Ghjs/pull/9; branch `phase-0/remediate-aud-128-quota-fail-closed`; latest head `37a17f657f4f4040f77118becaeff5d2c2ca84f0`.
- Fixed three source paths on candidate: `task_router._quota_ok()` now rejects quota-store errors/unknown states; the last-resort router fallback now checks quota; `llm_hub.run_agent_turn()` no longer invokes an exhausted final candidate. Added five regression cases.
- CI run `48006812478` failed on the initial test syntax; the failure was corrected. Latest run `48006916881`: Python compile + 54 tests PASS and Node syntax/authentication PASS. Android Kotlin compile is still running as of this handoff; no final green status yet. Do not mark PR #9 complete until the Kotlin job finishes successfully.
- No APK packaging, live provider test, or Android device test. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED/unauthorized.
- Next: verify the Kotlin job on run `48006916881`; then review PR #9 against the updated main docs ancestry and reconcile the candidate. Continue Phase 0 with AUD-131 canonical media-path hardening and AUD-129/AUD-130 lifecycle/Gallery fixes. Do not increase Phase 0 percentage based on source-only fixes.


### 2026-12-08 — AUD-128 candidate CI green; docs ancestry pending
- PR #9 candidate `37a17f657f4f4040f77118becaeff5d2c2ca84f0`: Engine Tests run `48006916881` SUCCESS (Python compile + 54 tests; Node syntax/authentication; Android Kotlin compile). No APK packaging.
- Current main after progress docs: `7cf1c8939a37344e0032bdefd912f359ebbd519a`. Compare main..PR #9: 7 ahead / 2 behind, diverged. The 2 behind commits are documentation-only (`PROJECT_MEMORY.md`, `SESSION_HANDOFF.md`); implementation diff is limited to router/hub plus regression tests. Reconcile docs ancestry and rerun checks on the final candidate before merge.
- PR #9 remains OPEN/DRAFT/unmerged. Do not merge yet. The automated candidate gate is green; live provider/quota behavior is still unverified. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED/unauthorized; APK deferred.
- Next: reconcile PR #9 docs ancestry, then continue Phase 0 remediation AUD-131 (canonical media resolver), AUD-129 (active chat/session deletion lifecycle), and AUD-130 (Gallery error/stale-data contract). Keep all source-only work separate from device acceptance claims.


### 2026-12-08 — Batch review: AUD-129/AUD-131 candidate residuals
- Revalidated `main` HEAD `5eb3c75c0e42ec3d232be77fcf9c1acf5fa75951`. PR #15 (`phase-0/accelerated-closeout-2026-12-08`) is OPEN/DRAFT at `de5abed88bc0fe9256f8d60f6b6653a8dd05a884`, compare 57 ahead / 0 behind. Exact-head Engine Tests run `48026100203` SUCCESS. No merge.
- Reviewed candidate `media-path.js`, `studio-bridge.js`, and regression tests. AUD-131 remains open due TOCTOU between path validation and later stream open/delete; no race PoC/test. AUD-129 tombstones block session resurrection, but `killChatProc` sends signals asynchronously and deletion does not await process exit; current tests do not prove a running child has terminated before workspace removal.
- Added audit Section 93 on `phase-0/audit-progress`, commit `fd322e4dd7fede503eb2220d2c1527360a3a878f`; synchronized roadmap log on `docs/content-studio-roadmap`, commit `73f4a0ed60d2337b9a08a2f89e62b550efe1d157`. Shared memory updated on main in commit `a98a679615b54c9c1c982c5120848c219c3b3333`.
- PR #9 AUD-128 current head `b2f436f517566b054196093e1083ead82cfce6ee` has exact-head Engine Tests run `48030189081` SUCCESS; remains OPEN/DRAFT. Live provider/quota verification is still absent.
- No production source changed, no PR merged, no physical Android test, no FFmpeg/FFprobe device test, no full UI→output E2E, and no APK build. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 remains unauthorized.
- Next batch: add deterministic child-process termination/wait tests and close the media resolver TOCTOU design; then re-review exact-head CI. Keep hardware acceptance BLOCKED until a physical Android lane actually runs.


### 2026-12-08 — AUD-129 implementation batch
- Implemented asynchronous child process termination on `phase-0/fix-session-process-termination-wait` (PR #16 DRAFT, based on accelerated closeout branch). Exact head `2aada60a76d08a62a9e588be75732d7a34f9dd0a`.
- `killChatProc` now sends SIGTERM, waits up to 1.5s, escalates SIGKILL, waits another 1.5s, and fails closed if no exit. Session DELETE and workspace DELETE await termination. New chat processes are rejected if the session tombstone exists.
- Added two lifecycle regression tests. Exact-head Engine Tests run `48033305636`: Python compileall + 49 Python tests PASS; Bridge node checks PASS; 15/15 Node tests PASS. Kotlin compile still in progress at handoff; check run before claiming complete CI.
- First test run failed because the test used a different reloaded Bridge module instance for registry vs termination; corrected to use one shared module instance. Current exact head is after that fix.
- Audit Section 94, roadmap and memory updated. AUD-129 remains PARTIAL until Android/OS child-process behavior is validated. AUD-131 remains open. PR #16 not merged. Phase 0 remains IN PROGRESS / NOT ACCEPTED; no APK.


- AUD-129 follow-up: fixed disconnect race in `7160bbde712845d7905189d0596228c5b527b12f` by retaining active process map entry until exit and adding a tombstone check immediately before spawn. Exact-head CI run 48033620376: Python/JS PASS; Android Kotlin compile still running at handoff. Previous exact head 2aada60 passed full CI, but this latest patch needs complete CI confirmation. PR #16 remains DRAFT/unmerged; audit Section 94 follow-up, roadmap and memory synchronized.


### 2026-12-08 — AUD-131 and AUD-130 continuation
- PR #16 exact head `22b501669ab57f317e205a8aff061a5c44887511` has full Engine Tests SUCCESS (run 48035093774): 49 Python, 20 Node, Kotlin compile PASS. It includes AUD-129 async termination and AUD-131 descriptor-pinned media reads/FFmpeg fd inheritance/descriptor-relative deletion. AUD-131 remains PARTIAL pending real Android procfs/O_NOFOLLOW/FFmpeg tests. PR #16 remains DRAFT/unmerged.
- PR #17 DRAFT created at `https://github.com/vinzhy80/Ghjs/pull/17`, base branch PR #16. Latest head `3c384cd09ee9c9c3024b614ca2a7b47a8ba7896e` improves Gallery UI loading/error/retry and avoids showing false empty state when refresh fails or is pending. Source fetch already propagates HTTP/parse errors; repository publishes only on successful fetch, preserving last good snapshot. Exact-head run 48035586203 Python PASS, Kotlin compile IN_PROGRESS. Check completion before claiming CI green.
- Audit Sections 95–96 and roadmap synchronized. AUD-130 PARTIAL until exact-head Kotlin compile and Compose/device/restart acceptance. Phase 0 remains IN PROGRESS / NOT ACCEPTED; no APK.


### 2026-12-08 — AUD-130/125/126 batch
- PR #17 exact head 3c384cd CI SUCCESS (48035574504 + 48035586203): Python/Node/Kotlin. Gallery UI now displays loading/error/retry, retains stale snapshot, and suppresses false empty state. Device/Compose/restart acceptance remains.
- PR #18 exact head 9ef62ec CI SUCCESS (48036202375), including `:app:testDebugUnitTest`. ZIP extraction validates canonical entry paths and rejects traversal/absolute/backslash/NUL/symlink escapes. First compile attempt failed on malformed Kotlin escape; fixed and exact-head CI passed. PR #18 remains DRAFT; device extraction and archive size/integrity remain.
- PR #19 latest head 2ab027b: shared lifecycle lock serializes Bridge startup/shutdown; bounded process exit wait blocks respawn if old process remains; JUnit concurrency test added. Exact-head CI 48036595208 Python PASS, Kotlin/unit test still IN_PROGRESS at handoff. Verify completion before reporting green. Device process-count stress test remains.
- Audit Sections 97–99 and roadmap updated. Phase 0 still retired numeric progress tracking; PR #16–#19 are stacked DRAFTs and none merged to main. No APK.


### 2026-12-08 — AUD-126 and AUD-122 batch
- PR #19 exact head 3efc938 CI SUCCESS run 48036906662, including Python/Node, Kotlin compile and Android JVM unit tests. Bridge startup/shutdown is serialized; bounded process exit is confirmed before respawn; generation+process identity guard ignores stale watchdog callbacks. Android device stress/process count/port contention still open.
- PR #20 DRAFT exact head b5b0598: multimodal attachment preflight now fails explicitly rather than silently dropping; image resized before payload limit; video fails when FFmpeg/contact sheet unavailable; unique temp output; CLI candidates skipped if attachments exist. Exact-head run 48037211867 Python 56 PASS + Node 20 PASS; Kotlin compile still in progress at checkpoint. Check full CI before claiming green. Provider live + Android upload E2E not yet done.
- Audit Sections 100–101, roadmap and memory updated. Phase 0 retired numeric progress tracking; PR #16–#20 are stacked DRAFTs, none merged to main. No APK.


- PR #20 exact head b5b0598 CI SUCCESS (48037211867 + 48037249394): Python 56, Node 20, Kotlin compile PASS. AUD-122 candidate fail-closed attachment contract; provider live and Android E2E still open.
- PR #21 AUD-124 latest head 13f3891 adds 409 conflict for active render deletion, workspace deletion lock through async chat termination (blocks render/create/delete races), and duplicate render guard. Exact-head CI pending at handoff. Need confirm run and review the lock/finally paths. AUD-123 durable render recovery/cancellation remains open.
- Audit Section 102 and roadmap updated. Phase 0 retired numeric progress tracking; PR #16–#21 remain stacked drafts, none merged to main.


- PR #21 exact head 8860f72 passed run 48038083517: Python 56, Node 24, Android Kotlin compile and JVM unit tests PASS. Deletion lock is verified with fake active child: render/create blocked until exit, then lock releases. AUD-124 remains PARTIAL pending real FFmpeg/Android runtime race tests. AUD-123 remains OPEN. PR #21 DRAFT/unmerged.


### Phase 0 PR stack checkpoint
- PR #16–#21 all OPEN/DRAFT, none merged to main. Dependency order: #15 -> #16 -> #17 -> #18 -> #19 -> #20 -> #21. See `docs/BRANCH-GUIDE.md` for exact branches/heads/scopes.
- Latest exact heads with green CI: #16 22b5016; #17 3c384cd; #18 9ef62ec; #19 3efc938; #20 b5b0598; #21 8860f72. #18–#21 include Android JVM test task. Do not claim device validation from CI.
- Keep branches until reviewed/merged in order. No APK work.


## 2026-12-08 — Phase 0 batch continuation (PR #22–#24)
- PR #22 `phase-0/fix-render-job-durability`, exact passing head `0ab62fe55fbfc87a5762c186154304f2ecba1497`, base PR #21. Engine Tests run 48040972742 SUCCESS: Python tests, Node regression tests, JS syntax/auth contract, Android Kotlin compile and JVM unit tests all green. Scope: durable render manifests/recovery, FFmpeg cancellation and process tracking, FFprobe output validation, atomic final publication, UI restore/cancel. Physical Android FFmpeg/FFprobe, process-kill and restart acceptance remains open.
- PR #23 `phase-0/fix-quota-ledger-fail-closed`, exact passing head `ec1aaef3fca3e6d2175f8b48f29079fdc52c10fc`, base PR #22. Engine Tests run 48042092754 SUCCESS: 76 Python tests, 37 Node tests, JS syntax/auth contract, Android Kotlin compile and JVM unit tests. Scope: corrupt quota ledger fail-closed, atomic persistence, explicit provider quota state, final fallback quota checks and retry-after handling. Live provider/quota headers still require environment acceptance.
- PR #24 `phase-0/fix-media-stream-fd-reopen`, exact head `263a5137245be83c50f6fb11991225116a06d024`, base PR #23. Fixes AUD-131 read-side TOCTOU: Gallery stream now consumes the pinned FD; image thumbnail streaming reuses the same opened descriptor; byte-range parser corrected. Deterministic symlink-swap/range regression test added. CI run 48042494355: Python 76 PASS, Node 37 PASS, JS syntax PASS; Android Kotlin compile/JVM unit tests were still in progress at documentation time. Do not mark full CI green until exact run completes.
- PR #16–#24 remain OPEN/DRAFT and unmerged. Stack order #15 -> #16 -> #17 -> #18 -> #19 -> #20 -> #21 -> #22 -> #23 -> #24. No PR should be merged out of order. No APK packaging.
- AUD-131 read/stream race is covered by code and deterministic test on PR #24, but device runtime validation and any other path-based call sites must be reviewed before closure. Fase 0 stays at retired numeric progress tracking until acceptance gates are actually met.


- PR #24 exact-head CI completion: run 48042494355 SUCCESS, Python 76, Node 37, JS syntax/auth contract, Android Kotlin compile and JVM unit tests PASS. PR #24 remains DRAFT/unmerged; AUD-131 still needs Android device/MediaStore runtime acceptance and full call-site review. Audit Section 105 and roadmap updated.


- AUD-130 PR #25 exact head `908ac6c66da554a344e0a9df79283b90148ba796` passed Engine Tests run 48043556688: Python 76, Node 40, JS syntax/auth, Kotlin compile and JVM tests. Gallery scan now fails closed with HTTP 503 on permission/I/O errors instead of returning false empty state. Device Gallery/MediaStore/restart acceptance remains open. Audit Section 106, roadmap and branch guide updated.


- PR #26 exact head 72b3a4a CI run 48044117689 SUCCESS (Python 76, Node 41, Kotlin compile + JVM tests); render cancellation now signals detached process group and Node test proves descendant receives SIGTERM.
- PR #27 exact head 969ad53 CI run 48045049383 SUCCESS (Python 76, Node 45, Kotlin compile + JVM tests); session writes are atomic, failed user-message persistence returns 503 before AI spawn, assistant done is emitted only after durable history write. AUD-53/54 device acceptance remains open.
- PR #28 branch `phase-0/fix-provider-capability-evidence`, head `ea685701da46c1ab2c90e9a1cdcac8ef4a481f23`, base PR #27. AUD-100/AUD-116: model capabilities require provider API evidence; live OpenRouter free catalog requires zero prompt+completion prices and :free ID. CI pending. Stack order extended through PR #28; keep DRAFT/unmerged.


### 2026-12-08 — Phase 0 consolidation into main
- PR #30 merged as `ba8096682d393be0df7e4dc2f581ba58522c5e00` (media path and descriptor-pinned Gallery access). Exact-head CI passed: 49 Python, 9 Node, Kotlin compile.
- PR #31 consolidated the existing stacked remediation work onto a clean branch from main and merged as `0170ffe356a6d77b9b92f3dfa47aaf6cf51a08cc`. Candidate head `882cebadba78562c3a68e825508533101878634d`; CI run `48085882937` SUCCESS: 114 Python, 62 Node, Kotlin compile and Android JVM unit tests PASS.
- Superseded PRs #3–#5, #7–#9, #13, and #15–#29 are closed. Their branches are retained as historical evidence; no bulk branch deletion was done.
- Distinct remaining PRs: #6 (engine/operator chat history), #11 (physical Android test lane), #12 (BootstrapInstaller path hardening), #14 (ChatController mutation lifecycle). #1/#2 remain quarantined legacy drafts pending unique-diff review.
- Phase 0 remains open. CI does not establish physical Android FFmpeg/FFprobe, MediaStore, Gallery/restart, full production E2E, or live free-provider acceptance. APK packaging not run.
- Next batch: reconcile PR #6/#12/#14 into one bounded integration review, rerun exact-head CI, then execute the final regression/acceptance matrix. Do not start Phase 1 until Phase 0 acceptance is documented and authorized.


### 2026-12-08 — Residual fixes merged; bounded PR inventory closed
- PR #32 merged to main as 8e18d15964ce7f3e299204f5a1ecd7acc85a190c. Exact candidate head edf10a775ae232b75d6eab6dc6e735b0a1752bad, run 48087459031 SUCCESS: 116 Python tests, 62 Node tests, Kotlin compile and Android JVM unit tests PASS.
- PR #30 media descriptor fix, PR #31 cumulative reliability stack, and PR #32 residual chat/bootstrap fixes are all merged.
- Superseded PRs #3–#9, #12–#14, and #15–#29 were closed. Legacy PR #1/#2 were closed as quarantined (not merged); their unique source changes remain archived in their branches. PR #11 remains open as the physical Android acceptance lane.
- Phase 0 code consolidation is complete for these audited candidate stacks. Phase 0 is still NOT ACCEPTED: no physical Android test, real FFmpeg/FFprobe, bundled Termux manifest compatibility, real Gallery/MediaStore, force-stop/restart full E2E, or live zero-cost provider run has been recorded.
- Next is not another broad audit. Configure/run PR #11 device acceptance, verify the measured checklist in docs/BRANCH-GUIDE.md, address only concrete failures, then publish a final Phase 0 acceptance report. Do not build APK as a proxy for readiness.
- Historical branch refs have not been deleted; connector does not expose a branch-delete action. Keep them archived until unique contents/automation references are reviewed.

 
### 2026-12-08 — Provider/UI and credential transport hardening merged (PR #36)
- PR #36 merged to main as `980e02f47e933d3986ea29ff6d12c021153011ef`.
- Backend model-level `free` evidence now propagates through Android HubModelOption and VerifiedModel; Settings can only activate models with explicit `free=true` for the exact provider. Unknown/paid-only models fail closed.
- Provider selection and Auto mode are persisted by the backend before local active state changes. A failed save keeps the previous active provider and displays the error. API-key input is retained when verification/persistence fails and cleared only on success.
- Android Network Security Config disables global cleartext and allows HTTP only to local Bridge loopback (`127.0.0.1`/localhost); a device instrumentation assertion checks loopback allowed and external HTTP denied.
- Provider API keys, secret-bearing Settings JSON, and OAuth authorization codes no longer enter Python child-process argv through Bridge routes. They are delivered through process stdin; CLI `--stdin-json` forms are covered by regression tests. Older CLI argument forms remain for compatibility with manual/internal callers.
- Exact candidate head `7f97b9afa8528974cefd285cad7d33a31827ad99`, Engine Tests run `48108379573` SUCCESS: 148 Python tests, 64 Node tests, bootstrap shell syntax, Kotlin compile, Android JVM unit tests and instrumentation-source compile all passed. No APK packaged.
- Post-merge Engine Tests on main merge commit `980e02f47e933d3986ea29ff6d12c021153011ef` is queued as run `48108926315`; post-merge result is not yet known.
- PR #36 is merged; no open PRs remain at this checkpoint.

### Consolidated baseline after PR #30–#36
- PR #30 `ba8096682d393be0df7e4dc2f581ba58522c5e00`: descriptor-pinned media access / canonical media path.
- PR #31 `0170ffe356a6d77b9b92f3dfa47aaf6cf51a08cc`: consolidated session, Gallery, Bridge lifecycle, attachment, render, quota/provider, project persistence and media-QA fixes.
- PR #32 `8e18d15964ce7f3e299204f5a1ecd7acc85a190c`: atomic chat history, BootstrapInstaller ZIP/SYMLINKS protection, ChatController session mutation/load safeguards.
- PR #33 `f8cf8a02f99719362589ffbba3b4a56cc4a26912`: physical-device Firebase/local USB acceptance lane; instrumentation now also checks loopback-only cleartext policy.
- PR #34 `4471bb51ebee72a3a69b663ef35a1059742acdce`: render path confinement, Python-owned SSRF-safe fetch, isolated media download, FFprobe audio/video fail-closed QA, active Termux PREFIX.
- PR #35 `357b328d594f1261d925ed4d0aee374ea3a7d078`: Gemini key in header, same-origin provider catalog redirect policy, fail-visible config persistence.
- PR #36 `980e02f47e933d3986ea29ff6d12c021153011ef`: free-model selection guard, provider state persistence, Android cleartext policy, stdin-only provider/API/OAuth secrets.
- All superseded/quarantined PRs are closed. Legacy PR #1/#2 remain closed without bulk merge; their branches are retained for audit history. Historical branch refs have not been deleted.

### Phase 0 acceptance status — still not accepted
Code consolidation and all listed exact-head CI gates are green. This is not evidence of complete product readiness. Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. The retired historical audit metric score remains a weighted audit-document deliverable score only, not a product functionality/readiness percentage.

Outstanding acceptance evidence:
1. Execute the PR #33 physical Android lane (Firebase Test Lab or local USB) on supported ARM64 hardware. The device matrix has not run.
2. Verify the real bundled Termux bootstrap and actual `SYMLINKS.txt` manifest on device.
3. Verify Linux runtime/Bridge startup and that the new loopback-only cleartext policy still permits the real app Bridge on device.
4. Run real on-device FFmpeg encode and FFprobe inspection; record exit codes, file size, codec/streams, dimensions and duration.
5. Complete project → AI/provider → scenes/assets → render → validated final file → Gallery workflow with real UI/backend calls, no mock provider.
6. Verify Gallery/MediaStore visibility, refresh/retry, delete, and last-known-good behavior on device.
7. Force-stop/restart app and Bridge; verify chat history, project metadata, render state/output and Gallery recover without deleted sessions returning.
8. Verify at least one current zero-cost AI provider live, including actual response, model input/output price evidence, quota and fallback behavior.
9. Rerun CI on final post-merge main HEAD and record result once run `48108926315` completes.

Firebase Test Lab workflow needs repository secret `FIREBASE_SERVICE_ACCOUNT_JSON` and repository variable `FIREBASE_PROJECT_ID`; credential configuration and a physical matrix result are not established by this code-only work. Do not put credentials in chat or commit them.

No release APK was built. The normal CI Android job compiles Kotlin, JVM tests and instrumentation test sources without APK packaging. The manual Firebase workflow builds debug APKs only as a test input after explicit dispatch; it is not release packaging. Phase 1 remains NOT STARTED and unauthorized.


### Addendum — post-merge main CI completed (2026-12-08)
- Engine Tests run `48108926315` completed **SUCCESS** on main merge commit `980e02f47e933d3986ea29ff6d12c021153011ef`.
- Python: **148/148 tests PASS**; Node: **64/64 tests PASS**; bootstrap downloader shell syntax PASS; Android Kotlin compile PASS; Android JVM unit tests PASS; Android instrumentation-source compile PASS.
- Normal CI did not package any APK. The physical-device matrix, live provider validation, full UI-to-final-video E2E and Gallery/MediaStore/restart acceptance remain NOT RUN.


### 2026-12-08 — PR #37 bootstrap symlink target confinement merged
- PR #37 merged to main as `07f8fc71a784058044f9cd818ef11f1e8db77848`.
- BootstrapInstaller now validates each SYMLINKS.txt target before recording and immediately before creation: relative paths must resolve within staging; absolute paths must remain inside the final app-private PREFIX. Legitimate internal relative targets remain supported.
- Symlink creation is verified with `Os.readlink()` against the exact target. This avoids following an absolute link whose target is deliberately located in the final prefix before the staging directory is promoted.
- Exact candidate head `d40a50fe193d3ad6f21217760fe2fb4cb5c54bbc`, Engine Tests run `48110428822` SUCCESS: 148 Python, 64 Node, bootstrap shell syntax, Kotlin compile, Android JVM unit tests and instrumentation-source compile passed.
- Main post-merge Engine Tests run `48111163763` is IN_PROGRESS at this checkpoint; record its result after completion.
- The real Termux ARM64 archive and real SYMLINKS.txt manifest have not been installed/tested on a physical device. This remains an explicit PR #33 acceptance gate.
- PR #37 is merged. No open PRs remain at this checkpoint. No APK was packaged.


### Addendum — post-merge PR #37 CI completed (2026-12-08)
- Engine Tests run `48111163763` completed **SUCCESS** on main merge commit `07f8fc71a784058044f9cd818ef11f1e8db77848`.
- Python: **148/148 tests PASS**; Node: **64/64 tests PASS**; bootstrap downloader shell syntax PASS; Android Kotlin compile PASS; Android JVM unit tests PASS; instrumentation-source compile PASS.
- Normal CI did not package an APK. Physical device/Termux manifest, live provider and full workflow acceptance remain open.


### 2026-12-08 — Branch/PR consolidation verification after PR #37
- Current repository branch inventory: 45 refs total (44 non-main refs, including the roadmap docs branch); no open PRs were returned by the GitHub PR inventory.
- PR #30–#37 are merged to main. PR #11 is closed as superseded by PR #33. PR #1/#2 are closed as quarantined without wholesale merge. Other old PRs are closed/superseded.
- Compared 43 non-main/non-roadmap refs against main. The legacy remediation/audit refs are predominantly diverged, with some carrying 100–287 unique commits and 57–251 commits behind main; a few are already behind-only. Do not merge these refs wholesale.
- Remote branch refs were not deleted. The available GitHub connector exposes branch search/compare but no branch-delete operation. README.md now records this honestly and designates main as the only product baseline. Final deletion requires an authorized GitHub UI/API action after archive/retention review.
- PR #37 post-merge Engine Tests run 48111163763 SUCCESS on main@07f8fc71a784058044f9cd818ef11f1e8db77848: Python 148/148, Node 64/64, bootstrap shell syntax, Kotlin compile, Android JVM tests, and Android instrumentation-source compilation PASS. No APK packaging occurred. Later main commits in this checkpoint are documentation-only.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. retired historical audit metric is the audit deliverable score, not product readiness. Real device/Termux SYMLINKS manifest, loopback Bridge, on-device FFmpeg/FFprobe, UI-driven production E2E, Gallery/MediaStore/restart, and live zero-cost provider acceptance remain unproven.
- The PR #33 Firebase Test Lab workflow exists but has not been dispatched. Repository secret FIREBASE_SERVICE_ACCOUNT_JSON and variable FIREBASE_PROJECT_ID must be configured by the repository owner; credentials must not be sent in chat. The workflow's debug APK is QA input only, not release packaging.
- No further broad audit or overlapping remediation branch should be opened. Next work must execute the existing physical-device lane when repository credentials are configured, or use a documented local USB run; fix only failures reproduced by that acceptance run. Phase 1 remains unauthorized.


### 2026-12-08 — Branch inventory, baseline verification, and acceptance blocker reconciliation

- Verified current branch inventory: 45 refs; 0 open PRs; 0 open issues. PR #30–#37 are merged into main. Current baseline before this documentation update was main@21aba2439c100b3cfe11792c55f0dec09326c29a.
- Reconciled latest post-merge CI: Engine Tests run 48111163763 SUCCESS on code commit 07f8fc71a784058044f9cd818ef11f1e8db77848. Results: 148 Python tests, 64 Node tests, bootstrap shell syntax, Kotlin compile, Android JVM unit tests, and instrumentation-source compile all passed.
- Compared 07f8fc7 to main@21aba243: seven commits ahead, zero behind; the only changed paths are PROJECT_MEMORY.md, README.md, SESSION_HANDOFF.md, and docs/BRANCH-GUIDE.md. The product source tree is therefore unchanged from the code tree that passed run 48111163763; the CI run is not relabeled as having tested the later documentation-only SHA.
- Compared all 44 non-main branch heads against main and recorded all 45 refs, head prefixes, purposes, PR state, and ahead/behind counts in docs/BRANCH-GUIDE.md. Important caveat: commit-graph ahead counts are not unique source deltas because squash merges create divergent histories.
- No bulk branch deletion was performed. phase-0/remediate-aud-131-media-realpath is the only checked branch with 0 commits ahead and 0 changed files; it is a prune candidate after automation-reference review. Other historical/audit/phase-1 refs retain unique or not-yet-reconciled source, test, or audit material and remain archived/quarantined.
- Updated docs/BRANCH-GUIDE.md (commit 4ee239ee87eeb7ffb987b49f49ca3869f7b30f83) with a 45-ref map and current Fase 0 acceptance gates. Updated README.md (commit 528ba25e6b029bb61d1a14fda2a22a168f255d0d) so baseline, roadmap, audit, branch guide, CI evidence, and blockers agree.
- Physical Android acceptance remains NOT RUN. Local runtime has no adb, fastboot, Android emulator, gcloud, or attached USB device. The manual workflow .github/workflows/android-device-acceptance.yml requires FIREBASE_SERVICE_ACCOUNT_JSON and FIREBASE_PROJECT_ID; this session cannot inspect secret values or dispatch the workflow. No physical Termux manifest, on-device FFmpeg/FFprobe, Gallery/MediaStore, force-stop/restart, or UI-to-final-video E2E result is claimed.
- Live zero-cost provider acceptance remains NOT RUN; no provider credential or real provider execution was used. Do not infer live response or zero input/output price from static catalog/tests.
- Fase 0 remains retired audit scorecard on the historical audit deliverable score, IN PROGRESS — NOT ACCEPTED. Phase 1 remains unauthorized. No production source changed; no APK was built.
- Next action: obtain a supported ARM64 Android device through the existing Firebase Test Lab workflow or documented local USB lane, execute the physical acceptance checklist, capture logs/results, then run a real zero-cost provider acceptance and update only the blockers backed by evidence. Do not create another overlapping fix branch or rebuild APKs as a readiness shortcut.
 
### 2026-12-09 — Phase 0 device-acceptance reconciliation

- main HEAD at start: `18a4e8b375fc4c8ecd9807ec8739ad792e2027e1`. Compare from code-bearing CI SHA `07f8fc71a784058044f9cd818ef11f1e8db77848` to main: 13 ahead, 0 behind; only documentation paths changed. No product-source modifications.
- Rechecked Engine Tests run `48111163763`: Python and Android jobs both SUCCESS. This remains CI evidence for the code-bearing baseline, not a physical-device run.
- Rechecked GitHub state: 46 branches, 0 open PRs, 0 open issues. `phase-0/device-acceptance-metadata-20261209` is identical to main (0 ahead/behind, no file diff); no unique patch to integrate.
- Inspected actual physical-device instrumentation scope. test00 checks loopback cleartext policy. test01 waits for bootstrap/Bridge, runs a synthetic FFmpeg→FFprobe sample, directly writes project metadata and media under a workspace, then queries Bridge Gallery. test02 asserts the app PID changed and output/Gallery persisted. It does not execute the real UI→provider→scene/assets→render-job→final output flow, does not compare Bridge PID across restart, and does not test media stream playback/range/delete/failure recovery. The inspected Gallery path is Bridge-indexed workspace files; no MediaStore/ContentResolver use was found in the Gallery screen/repository/API files examined. See audit Section 103.
- Updated audit report `phase-0/audit-progress@a27c970cf86df60b631e1f3dc6463739bff8dbc0` (Section 103) and roadmap `docs/content-studio-roadmap@7db816b80a53b508a58c0110316bb44088beb10f`. Updated main checkpoint docs: README `cba18459a68f65816481dd1e72ecec6268094aac`, branch guide `399ac39c9e63778ba79dbb9d24872399df4bb9f7`, project memory `a4308ed31126cf06aa6f473f2d09d025698c5f16`.
- Firebase Test Lab workflow is manual and requires `FIREBASE_SERVICE_ACCOUNT_JSON` + `FIREBASE_PROJECT_ID`, or local ARM64 USB. The available GitHub connection has no workflow-dispatch action; no Firebase/USB device run or live provider test was performed. No provider response, zero input/output price, quota or live fallback evidence exists in this session.
- Local clone was attempted but failed because this runtime could not resolve github.com; no local tests were executed. No APK was built.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED historical audit-deliverable score, **IN PROGRESS / NOT ACCEPTED**. The percentage was not changed. Phase 1 remains NOT STARTED and unauthorized. The exact remaining acceptance gates are enumerated in audit Section 103 and the roadmap 9 Dec addendum.


### 2026-12-09 — Product readiness score re-baseline

- Owner requested that the historical 84 score become a product-readiness basis. Recalculated using a separate evidence-weighted product-readiness rubric; did not simply relabel 84.
- **Product readiness: NOT READY.** Historical audit deliverable completion remains retired audit scorecard and is explicitly kept as a separate metric.
- Score basis (credits/weights): core user E2E 3/25; Android ARM64 runtime/bootstrap/Bridge 3/15; media pipeline/FFmpeg/FFprobe 6/15; zero-cost AI live path 4/15; persistence/Gallery/recovery 4/10; security/privacy/data integrity 8/10; repeatable automated regression 9/10. Total NOT READY.
- Rationale: code-level pathways and automated tests earn partial credit only. No physical Android execution, full UI-driven provider→assets→render→Gallery E2E, Bridge PID restart verification, or live zero-cost provider response/pricing/quota/fallback was evidenced. See audit report Section 104 for point-by-point reasoning and scoring thresholds.
- Hard gates: full UI E2E, real ARM64 bootstrap/runtime/Bridge/FFmpeg/FFprobe and restart acceptance, and at least one live zero-cost provider with verified zero input/output prices, quota and safe fallback. A numeric score cannot override these gates.
- Updated roadmap ROADMAP.md on docs/content-studio-roadmap with authoritative NOT READY re-baseline; updated README, Branch Guide and Project Memory. Product source unchanged; no tests run; no APK built.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Phase 1 remains NOT STARTED and unauthorized. Release APK remains out of scope until readiness hard gates pass.


### 2026-12-09 — Re-baseline consistency verification

- Verified main at `323cb1e4563e7e641d1e340011175cee4185e314`. Compare from code-bearing CI SHA `07f8fc71a784058044f9cd818ef11f1e8db77848`: 21 commits ahead, 0 behind; all changed paths are documentation only (`PROJECT_MEMORY.md`, `README.md`, `SESSION_HANDOFF.md`, `docs/BRANCH-GUIDE.md`). Product source tree remains identical to the CI-tested code baseline.
- Re-fetched all six current source-of-truth documents (README, Branch Guide, Project Memory, Session Handoff, roadmap branch, audit branch). All show the new **NOT READY product readiness** and distinguish **retired audit scorecard audit deliverable completion**.
- Arithmetic check: weights 25+15+15+15+10+10+10 = 100; credits 3+3+6+4+4+8+9 = 37.
- Rechecked run `48111163763`: both CI jobs completed SUCCESS; Python/Node suites and Android compile/JVM/instrumentation-source steps succeeded. No physical device or provider-live test is implied.
- No product code changed and no tests were run in this re-baseline session. Phase 0 remains IN PROGRESS / NOT ACCEPTED. Readiness remains **NOT READY** until fresh runtime/E2E/provider evidence is delivered.


### 2026-12-09 — First source remediation merged (PR #38)

- Owner's direction changed immediate work from status/audit-only reporting to implementing confirmed blockers toward product usability. This permits focused Phase 0 blocker fixes, not Phase 1 start or APK packaging.
- Identified and fixed P0-062: Master CLI called non-existent `POST /render/{name}` and returned fake success without a render job. It now calls `POST /workspaces/{name}/render` and requires a non-empty Bridge `job_id`.
- Identified and fixed AUD-132: Master CLI omitted Bridge Bearer auth; auth/transport errors could become ambiguous `None`, and workspace deletion could fall through to local recursive delete outside Bridge's render lock. Token now travels from Bridge to Agent Hub on dedicated fd 3, is delegated only to the CLI child environment, and is consumed at CLI startup. Delete requires exact Bridge confirmation; local delete bypass removed.
- Fixed additional executable defect found by CI: `engine/operator.py` used `subprocess.run` without importing `subprocess`, causing the Master CLI tool call to error.
- Added tests: `tests/test_studio_cli_bridge_contract.py`, `tests/test_operator_bridge_token.py`, `tests/test_cli_bridge_token_handoff.test.js`.
- PR #38 merged into main: `5645e6738033d477a4f34b0087f51b720ed32945`.
- Exact PR head `55241452445491763b14eaa36dc3a2e5317cc115`, Engine Tests run `48193331957` SUCCESS: 162 Python tests; 65 Node tests; bootstrap shell syntax; Android `:app:compileDebugKotlin`, `:app:testDebugUnitTest`, `:app:compileDebugAndroidTestKotlin` all passed. No APK packaged.
- Post-merge main run `48193637696` completed **SUCCESS** on exact merge SHA `5645e6738033d477a4f34b0087f51b720ed32945`; both Python and Android jobs succeeded, including 162 Python tests, 65 Node tests, shell syntax, Kotlin compile, Android JVM tests, and instrumentation-source compile.
- Audit Section 106 and roadmap addendum record implementation/test evidence; Project Memory records the owner's new targeted implementation authorization.
- Still unverified: real ARM64 device bootstrap/Bridge/FFmpeg/FFprobe; full UI→provider→scene/assets→render→Gallery E2E; Bridge/app restart and media behavior; live zero-cost provider with price/quota/fallback proof. Do not mark Phase 0 accepted, raise readiness, or claim end-to-end product readiness from this PR alone.
- Next: verify post-merge main CI, then select next confirmed P0/P1 defect from audit backlog; maintain one consolidated remediation stream and run exact-head CI for each batch.

- P0-062 and AUD-132 are closed at source + regression-CI level. Physical Android runtime, live provider and complete production E2E remain unverified and keep Phase 0 open.


### 2026-12-09 — PR #39 chat attachment/retry bug fix merged

- Source failure: UI allowed `*/*` while Bridge only accepts images/videos up to 25 MiB. On upload failure it enqueued an Android-private cache path or display-name string as if it were a Bridge path, so the Agent process could receive a non-existent attachment.
- Source failure: `retryLastFailed()` retained prompt but not attachments; transient errors silently caused retries to omit files. Partial assistant output was not always removed before retry.
- Fix merged as `966e5c53ae89485b41181cccefc255a1bcf24c87` via PR #39:
  - picker uses Bridge-supported image/video MIME types;
  - queue only receives a non-empty Bridge-returned path;
  - upload failure appears beside composer; no private-cache/name fallback;
  - 25 MiB limit is centralized and shared with uploader;
  - retry stores/restores same request attachment paths, removes the failed turn including partial assistant output, and clears retained payload on success/session deletion.
- Added `HubAttachmentContract.kt` and `HubAttachmentContractTest.kt`.
- Exact PR head `8faaa068b41435902b8141f97556bc9f826a1190`, Engine Tests push run `48197374983` SUCCESS: 162 Python tests, 65 Node tests, shell syntax, Android Kotlin compile, Android JVM tests and instrumentation-source compile. No APK packaging.
- Post-merge main run `48197810976` pending at handoff update; verify exact main SHA/run before claiming post-merge regression complete.
- No physical Android picker/upload, provider-live, or complete UI→AI→render E2E test was run. Phase 0 remains IN PROGRESS / NOT ACCEPTED; readiness remains NOT READY. Do not raise score on this source/CI fix alone.
- Next: verify post-merge CI; inspect and fix the next confirmed core workflow failure without repeating already merged work.


### 2026-12-09 — PR #40 bounded-memory attachment upload merged

- Continued the attachment workflow fix after PR #39: `LinuxRuntimeManager.uploadHubAttachment()` used `readBytes()` and loaded the complete user-selected file into RAM before checking the 25 MiB ceiling. This was an OOM risk for large videos.
- PR #40 merged to main: `b1aa8395b4e33d660883e8a4924a009d05bb2a07`.
- The uploader now stages with an 8 KiB bounded stream into unique app-cache temp storage, rejects empty/oversize input before HTTP begins, streams only validated staging file with fixed content length, and deletes temp file/disconnects in finally.
- Added JVM tests for valid stream, empty rejection, over-limit rejection and maximum partial output.
- Exact PR head `f79cf1f2800b349ac8e5294d56dacd6cdf3d4594`, Engine Tests push run `48198116275` SUCCESS: 162 Python, 65 Node, shell syntax, Android Kotlin compile, JVM unit tests and instrumentation-source compile.
- Post-merge main run `48198512708` completed **SUCCESS** on exact merge SHA `b1aa8395b4e33d660883e8a4924a009d05bb2a07`; both jobs passed.
- No physical Android large-file upload or heap measurement was run; no release APK packaged.
- PR #39 chat attachment/retry fix is already merged at `966e5c53ae89485b41181cccefc255a1bcf24c87`; do not repeat work. Together #39 and #40 close source-level false-attachment success, retry payload loss, and unbounded readBytes() memory use.
- Product readiness remains NOT READY pending runtime/device/provider E2E. Phase 0 remains IN PROGRESS / NOT ACCEPTED.
- Next: verify post-merge run, inspect next unclosed user-visible P0/P1 workflow blocker from current main, implement only actual missing behavior with tests and exact-head CI. Continue one consolidated stream; no APK release.

- PR #40 post-merge CI is green; do not re-open its branch or repeat this patch.


### 2026-12-09 — PR #41 chat SSE false-success fix merged

- Bug: when the Android SSE reader reached EOF without explicit `done` or `error`, it called `onDone("")`. Controller marked an incomplete/truncated model answer successful and dropped retry metadata.
- Fix merged through PR #41 as `b6b0a65a1aa8675f06b9c57a9670585c86dfa521`: EOF without terminal now calls `onError`; reader stops after first terminal event to avoid contradictory callbacks.
- Added `ChatStreamTerminalContract.kt` and JVM tests.
- Exact PR head `28ab37e9e3a8da56e07a6575c04f2c751a907d28`, run `48198999873` SUCCESS: 162 Python, 65 Node, shell syntax, Android Kotlin compile, JVM tests, instrumentation-source compile.
- Post-merge main run `48199320915` completed **SUCCESS** on exact merge SHA `b6b0a65a1aa8675f06b9c57a9670585c86dfa521`; both jobs passed.
- No physical-device network disconnect test, live provider call or full UI E2E. Readiness remains NOT READY, Phase 0 remains NOT ACCEPTED.
- Do not repeat PR #39–#41 fixes; continue next unclosed core user-facing blocker.


### 2026-12-09 — PR #42 workspace refresh and attachment storage leak fix merged

- User-facing defect: Workspace refresh could return cached/empty state without surfacing HTTP/schema failure; screens swallowed refresh errors.
- User-facing defect: Bridge `listWorkspaces()` and `scanMediaFiles()` included internal `workspaces/_attachments` folder created by chat uploads. It could appear as a project or project media source.
- PR #42 merged as `960faadf0f8e8b400eac218483876d99322c2ae8`.
- Refresh now validates HTTP/schema, serializes refresh, preserves last-known-good list, exposes error/retry, and resets loading on cancellation.
- Shared Bridge internal-directory exclusion protects workspace list, media index, and Gallery tree.
- JVM/Node regressions added.
- Exact PR head `299fffb190d81b4026805f3985675a560ba22fc2`, Engine Tests `48200703975` SUCCESS: 162 Python, 66 Node, shell syntax, Kotlin compile, JVM tests, instrumentation-source compile.
- Post-merge main run `48201058701` SUCCESS on exact merge SHA.
- No physical-device E2E or APK release.
- Next discovered issue: Android workspace-create dialog ignores Bridge's canonicalized returned workspace name; typing `my project` may create `my_project` but navigate to raw input. PR #43 `fix/workspace-create-canonical-name-20261209` is in progress; do not repeat or merge until exact-head CI succeeds.
- Product readiness remains NOT READY, Phase 0 IN PROGRESS / NOT ACCEPTED.


## 2026-12-09 — Session handoff after PR #42

- Verified main baseline: `960faadf0f8e8b400eac218483876d99322c2ae8`.
- Provider SSE false-success fix is in main at `ac2b3db0c9cd992cbd405cab983dffaadb4b218e`. OpenAI-compatible SSE requires `[DONE]`; Gemini requires a terminal `finishReason`; continuation does not count as terminal; JSON fallback remains supported. Six new tests. Exact-main run `48199822122` SUCCESS.
- PR #42 merged at `960faad`: strict workspace-index response contract, preserve last good rows on Bridge failure, visible error/retry states, serialized refresh, cancellation loading reset, and exclude `_attachments` from workspace/media/Gallery indexes. Four JVM + one Node regression tests. Exact PR head `299fffb`, runs `48200703975` and `48200711201` SUCCESS. Post-merge run `48201058701` SUCCESS: Python 168, Node 66, Kotlin compile, JVM tests and instrumentation-source compile all PASS.
- No APK packaging, Android device run, actual ARM64/Termux bootstrap, on-device FFmpeg/FFprobe, Gallery/restart/media acceptance, live provider request, or full UI-driven production E2E occurred.
- PR #43 is the only known open PR at handoff: `fix/workspace-create-canonical-name-20261209`, exact head `64f7c5639783d18894f09c8cd1b0132c7e855c26`, still OPEN/DRAFT. It fixes Android navigation to use Bridge's canonical workspace name. Runs `48201373530` and `48201432502` were IN_PROGRESS at last check; Python jobs passed, Android jobs were still compiling. Re-fetch exact PR status/runs before any merge.
- Next source-level lifecycle issue found on main: Gallery refresh catches `CancellationException` and converts cancellation to an ordinary error; WorkspaceListScreen and WorkspaceDetailsScreen `LaunchedEffect` wrap suspend refresh calls in `runCatching`, which swallows cancellation. Once PR #43 is settled, fix `refreshGallery()` to reset loading and rethrow cancellation and remove those `runCatching` wrappers so a leaving screen cannot carry on with the next refresh call. Add focused tests where possible; do not overlap PR #43 changes to `StudioRepository.kt`.
- Readiness remains **NOT READY**. Historical audit scorecard retired is distinct. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED/unauthorized. Release APK is out of scope until hard acceptance gates pass.
- Physical-device acceptance workflow `.github/workflows/android-device-acceptance.yml` needs repo secret `FIREBASE_SERVICE_ACCOUNT_JSON` and variable `FIREBASE_PROJECT_ID`, or local ARM64 USB access. The available GitHub actions connector has no workflow-dispatch operation and no device is attached here; do not claim device acceptance or request credentials in chat.


### 2026-12-09 — PR #43 canonical workspace creation navigation merged

- Bug: Bridge normalizes workspace names (e.g. spaces to underscores) and returns the real name, but Android ignored that response and navigated using raw input. A workspace could be created successfully, then the app would open a non-existent name.
- PR #43 merged as `fe65713f94892b34022b6a609f4544d9e182440d`.
- Repository active-workspace pointer and dialog navigation now use the canonical `workspace.name` returned by Bridge; success without a valid name fails closed.
- Added `WorkspaceCreationContract` and `WorkspaceCreationContractTest`.
- Exact PR head `64f7c5639783d18894f09c8cd1b0132c7e855c26`, run `48201373530` SUCCESS: 168 Python, 66 Node, shell syntax, Kotlin compile, JVM test, instrumentation-source compile.
- Post-merge main run `48201770843` pending at handoff update; verify before claiming.
- No physical-device create/navigate acceptance or APK release. Product readiness remains NOT READY; Phase 0 IN PROGRESS / NOT ACCEPTED.


## Handoff terbaru — 9 Desember 2026 (setelah PR #47)

- **Main**: `cbde20c5d0dcf389fc934a84e31662f0bb309cd7`.
- PR #43 merged (`fe65713`): canonical workspace name from Bridge is now used for Android navigation after workspace creation.
- PR #44 merged (`2a8e508`): AI artifact tools confined to selected workspace, reject traversal/symlink escape, reserve `project.json`, pass selected workspace through Gemini/OpenAI tool calls.
- PR #45 merged (`33d95af`): Gallery/workspace refresh resets loading on cancellation and propagates `CancellationException`; UI `LaunchedEffect` no longer swallows it.
- PR #46 closed as duplicate of PR #45; do not reapply.
- PR #47 merged (`cbde20c`): render status retries transient Bridge failures, validates response envelope/job identity, and scopes render lifecycle/progress/output/error state to `workspaceName` so switching Board routes cannot carry previous workspace state.
- PR #47 exact head `6e821ce23fd69830f3b4da583dac3302870257a2`: push run `48203480613` and PR run `48203489374` SUCCESS; 179 Python, 66 Node, Kotlin compile, JVM unit tests, instrumentation-source compile passed.
- PR #47 post-merge run `48203900428` is at exact main SHA `cbde20c`; Python job passed, Android job was still running at handoff. Re-fetch final result.
- PR #43/#44/#45 post-merge runs are SUCCESS: `48201770843`, `48202275370`, `48202841912` respectively. Provider SSE source fix `ac2b3db`, PR #42 workspace refresh `960faad` remain integrated; their post-merge runs are green.
- PR #46 is closed duplicate; at checkpoint there are no open PRs and no branches deleted.
- Product readiness remains **NOT READY**, historical audit docs completion **retired audit scorecard** separate; Phase 0 IN PROGRESS / NOT ACCEPTED. Phase 1 unauthorized.
- Still unverified: physical Android ARM64 bootstrap/SYMLINKS, Termux/Bridge startup and restart, on-device FFmpeg/FFprobe, real Gallery/media playback/range/delete/recovery, full UI→provider→assets→render→Gallery E2E, and live zero-cost provider price/quota/fallback. CI is not device acceptance; no APK release packaged.
- Immediate next action: verify run `48203900428`; then continue next concrete source blocker after auditing current main. Do not reopen old PR branches or create overlapping work. Use existing physical acceptance lane when repository Firebase secret/variable or local ARM64 access exists; no secrets sent in chat.


### 2026-12-09 — PR #47 render-status recovery and workspace isolation merged

- Defect: Project Board ignored failed initial and active `getRenderStatus()` calls; status outage could hide a running render or leave stale progress without an error.
- Defect: non-2xx HTTP error JSON could be returned as a successful result and interpreted as an actual FFmpeg job `error`, because the parser only checked that `status` existed.
- PR #47 merged as `cbde20c5d0dcf389fc934a84e31662f0bb309cd7`.
- Initial status lookup retries until known; active polling continues through outages while preserving last progress and surfacing a warning. Unknown statuses are retried. Non-idle statuses require a job ID; HTTP error envelope is a polling error, not a job failure. Render UI state is scoped by workspace.
- Added `RenderStatusPollingContractTest` and `RenderStatusResponseContractTest`.
- Exact PR head `6e821ce23fd69830f3b4da583dac3302870257a2`, run `48203480613` SUCCESS: 179 Python, 66 Node, shell syntax, Kotlin compile, JVM tests, instrumentation-source compile.
- Post-merge main run `48203900428` SUCCESS on exact merge SHA.
- No physical-device network-cut or FFmpeg E2E test. Readiness remains NOT READY, Phase 0 IN PROGRESS / NOT ACCEPTED.
- PR #48 currently handles Bridge media-key storage / JSON body limits; avoid duplicate implementation.


## Handoff — latest mainline state (9 December 2026, after PR #51)

- Main baseline: `ab7506c3dbac55bf4c0d05c1af8d2beffbfc81c0`.
- No open PRs; 61 branch refs remain. No refs were deleted in this batch.
- PR #48 merged `16e2848`: canonical media-key path, byte-counted JSON body cap, fail-closed workspace index metadata. Post-merge CI `48205119683` SUCCESS (exact head push/PR CI `48204721939` / `48204730908`, 185 Python / 78 Node, Kotlin/JVM/instrumentation compile).
- PR #49 merged `b904ae5`: render-start success requires `job_id`. Exact push/PR CI `48204789198` / `48204954452` SUCCESS; post-merge `48205241434` SUCCESS.
- PR #50 merged `8dcea1d`: render status polling effect now keys on `isRendering` and stops after terminal state. Exact push/PR CI `48205615903` / `48205655003` SUCCESS; post-merge `48206063948` SUCCESS.
- PR #51 merged `ab7506c`: usage/quota ledger now serializes read-modify-write through thread + process locks; avoids lost updates between workers. Exact PR head `c64537f300e92b4ac7b4800bc285933072c0d3e1`; push/PR CI `48205535088` / `48206053974` SUCCESS; post-merge `48206380121` SUCCESS (188 Python / 78 Node + Kotlin/JVM/instrumentation-source compile).
- Earlier merged: PR #42 workspace false-empty-state repair; #43 canonical workspace creation name; #44 AI artifact filesystem confinement + protect `project.json`; #45 refresh cancellation propagation; #47 render status retries and per-workspace state; provider SSE terminal validation commit `ac2b3db`. PR #46 duplicate closed.
- Product readiness remains **NOT READY**; historical audit output retired audit scorecard is separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized.
- No APK packaged. Not yet verified on a physical Android ARM64 device: Termux/bootstrap/SYMLINKS, Bridge startup/restart, FFmpeg/FFprobe, Gallery media lifecycle, full user-driven UI→provider→assets→render flow, or real zero-cost-provider billing/quota/fallback.
- Next: audit actual free-provider routing/catalog provenance and live quota/fallback constraints; do not claim zero cost from static allowlists alone. Continue one consolidated remediation stream with exact-head CI. Device lane only when actual ARM64 device or approved Firebase repo configuration is available. Branch cleanup remains outstanding; classify all 61 refs before deleting any.


## Handoff — 9 December 2026 (after PR #52)

- Main: `40dea2e7f19b2f03aa065ae4e19eee5bb9d27f0a`.
- PR #52 merged; OpenRouter cached free models now require persisted official catalogue evidence that both prompt and completion prices are numeric zero. Suffix-only/missing/non-zero/boolean evidence is rejected. Exact PR head `696d9481d7bbae3394e1ec34c674a1893233759b`; push run `48207500351` and PR run `48207506569` SUCCESS (189 Python; Kotlin/JVM/instrumentation-source compile PASS).
- Audit report Section 113 commit: `68c6ed9d977907c620562b970f1c0a95fbe5c417` on `phase-0/audit-progress`. Roadmap update: `16be752e31c158e56f68522f4010958473bf6fdc0` on `docs/content-studio-roadmap`.
- Post-merge main run `48207822940` on exact SHA `40dea2e7f19b2f03aa065ae4e19eee5bb9d27f0a`: Python passed; Android compile job was still running at checkpoint. Recheck before finalizing.
- Earlier batches #48–#51 remain integrated and their post-merge checks passed. Do not reopen or duplicate them.
- Product readiness remains NOT READY; historical audit scorecard retired is separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. No physical Android ARM64, live provider billing/quota/fallback, full user E2E, or release APK acceptance.
- Next action: verify run `48207822940`, then continue live free-provider and full workflow acceptance gaps. No APK packaging. Branch cleanup remains incomplete; inspect and classify all refs before deletion.

## Handoff — 9 December 2026 (after PR #53)

- Main: `c94836fdca3a76fdfa4bc06aa0bd4a3889584bfb`.
- PR #52 OpenRouter price evidence merged as `40dea2e7f19b2f03aa065ae4e19eee5bb9d27f0a`; post-merge run `48207822940` SUCCESS.
- PR #53 rolling RPM + atomic reservation merged as `c94836fdca3a76fdfa4bc06aa0bd4a3889584bfb`. Exact PR head `2d5634cd47db2b5034be015d25cfe6dc87f18118`; push and PR runs `48208309043` / `48208372289` SUCCESS; 192 Python tests and Android compile/JVM/instrumentation-source compile PASS.
- Main post-merge run `48208635033`: Python 192 PASS; Android job was still running at checkpoint.
- PR #54 is an active follow-up on `fix/openrouter-pricing-evidence-freshness-20261209`, exact head `1381266ac1756cd2788ccc02ad33de83be484e06`; adds 24h TTL for persisted OpenRouter price evidence. Its base is before PR #53; verify mergeability and exact-head checks. Do not duplicate its work.
- Audit Section 114 commit `b286a3a3ee50905d99a5187e9db8cb1ded4577ca`; roadmap update `1daa216c4a9342d382291d171284fc1f37688156`.
- Product readiness NOT READY; audit scorecard retired is separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical Android/device E2E and live provider pricing/quota/fallback remain unverified. No APK packaging.
- Next: verify `48208635033`; finish PR #54; continue the real Android ARM64 and full user E2E/live-provider acceptance blockers.

## Handoff — 9 December 2026 (after PR #54)

- Main: `50ff73483aa9d23c0aa2c4ec6f75646a00cffaeb`.
- PR #53 RPM reservation merged as `c94836fdca3a76fdfa4bc06aa0bd4a3889584bfb`; post-merge run `48208635033` SUCCESS (192 Python tests and Android jobs).
- PR #54 merged as `50ff73483aa9d23c0aa2c4ec6f75646a00cffaeb`: OpenRouter price evidence includes `verified_at` and expires after 24 hours; stale/missing/future/boolean timestamps fail closed. Exact PR head `1381266ac1756cd2788ccc02ad33de83be484e06`; push/PR runs `48208496395` / `48208502817` SUCCESS (190 Python tests and Android jobs).
- Main post-merge run `48208857838`: Python 193 tests PASS; Android job was still running at checkpoint.
- Audit Section 113–114 commit `7a8d5912859f586c4c50ad6b9d53616980df4548`; roadmap update `4d5a193b73afb1d1df0bce1cde02857e687a82f9`.
- Product readiness NOT READY; historical audit scorecard retired is separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical Android ARM64, live provider billing/pricing/quota/fallback, and full user E2E remain unverified. No APK packaging.
- Next: verify run `48208857838`, then continue the remaining live-provider and physical Android acceptance blockers. Do not duplicate PR #48–#54.

## Handoff — 9 December 2026 (after PR #54 post-merge CI)

- PR #54 post-merge run `48208857838` SUCCESS on `50ff73483aa9d23c0aa2c4ec6f75646a00cffaeb`: 193 Python tests; Kotlin compile, JVM tests, instrumentation-source compile passed.
- PR #55 active: `fix/gemini-free-tier-unknown-auto-routing-20261209`, head `0718252399a4b0213ebb080eb1fd060f06b138db`. Auto Router excludes Gemini while project Free Tier status is unknown; manual selection remains with an explicit warning. Python exact-head push/PR checks passed (193 tests); Android exact-head checks still running. Do not merge before both pass.
- Audit Section 115 commit `e18337c29144ad5aa35d3570ab99a5368311a1d0`; official docs support project-tier distinction. See Section 115.
- Product readiness NOT READY; audit scorecard retired separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical Android, live provider billing/quota, and full UI-to-output E2E remain unverified. No APK.
- Next: finish/review PR #55 exact-head CI, then continue live-provider and physical-device acceptance. Avoid duplicate Gemini billing-tier work.

## Handoff — 9 December 2026 (after PR #55)

- Main: `787f45165072b100a4820459bbebc90ca2cc56cd`.
- PR #55 merged: Gemini is excluded from Auto Router until the Google AI Studio project Free Tier status can be proven; explicit manual selection remains with an Android Settings warning. Exact PR head `0718252399a4b0213ebb080eb1fd060f06b138db`; push/PR runs `48209228857` / `48209251205` SUCCESS (193 Python tests, Kotlin/JVM/instrumentation-source compile).
- Main post-merge run `48209552950`: Python 193 PASS; Android job still running at checkpoint.
- PR #54 post-merge run `48208857838` SUCCESS (193 Python tests and Android jobs).
- Audit Section 115 commit `eaef1f5ccbda26d96b2953d8ab619255dd8a5604`; roadmap update `b3d070c5daa6847dfa0c1a04f4891980d571de5a`.
- Product readiness NOT READY; audit scorecard retired separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical Android, live provider billing/pricing/quota/fallback, and full UI-to-output E2E remain unverified. No APK packaging.
- Next: verify `48209552950`, then continue real-device and live-provider acceptance. Avoid duplicating merged PR #48–#55 work.

## Handoff — 9 December 2026 (PR #55 post-merge verification)

- Main source SHA `787f45165072b100a4820459bbebc90ca2cc56cd`; branch guide documentation commit `738c6775b7131d6551028a782c6500cb14e05979`.
- PR #55 post-merge run `48209552950` SUCCESS: 193 Python tests, Android Kotlin compile, JVM unit tests, instrumentation-source compile.
- Branch inventory refreshed: 65 refs, 0 open PRs. PR #48–#55 merged; PR #46 duplicate closed. Three refs are 0 ahead / no diff candidates for pruning after workflow-reference checks. No refs deleted; connector has no delete-branch action.
- Audit report Section 115 evidence commit `8909dd1c7efbbd3f08ff8ed11350a3971b3c2d23`.
- Product readiness NOT READY; audit scorecard retired separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical Android, live provider billing/quota, and full UI-to-output E2E remain unverified. No APK packaging.
- Next: continue physical Android and live provider acceptance. Do not duplicate PR #48–#55. Branch cleanup requires an authorized GitHub ref-delete operation unavailable in this connection.

## Handoff — 9 December 2026 (Phase 0 remediation active; PR #56)

- Owner authorization changed: Phase 0 source fixes, regression tests, CI, and integration of verified fixes are now explicitly authorized. This supersedes the older audit-only default. Phase 1 remains unauthorized; APK packaging remains deferred. Shared memory update commit: `a63af3c6247a311cc4900329c89c9a860296fbdc`; AGENTS policy update: `e4b307e03143f2773bfbb53ac629ee84a2ab5179`.
- PR #56: https://github.com/vinzhy80/Ghjs/pull/56, branch `fix/asset-writeback-fail-closed-20261209`, exact head `ece2fe9e10838397a87fc71ea3c7d2cb58ac7a59`. Fixes AUD-112: asset resolution no longer reports success when required visual references cannot be persisted to `project.json`; it performs same-directory atomic write, fsync, read-back verification, workspace-path validation, and rollback after failed verification.
- Exact-head Python tests: `203 tests` PASS. Push run `48210327047` and PR run `48210332734`: Python jobs SUCCESS; Android Kotlin/JVM/instrumentation-source jobs were IN PROGRESS at handoff. Do not merge or mark AUD-112 closed until both exact-head workflows are fully SUCCESS.
- PR #55 post-merge main CI run `48209552950` SUCCESS on `787f45165072b100a4820459bbebc90ca2cc56cd`: Python 193 tests and Android Kotlin/JVM/instrumentation-source jobs passed.
- Next: finish PR #56 exact-head Android jobs, merge only after push and PR workflows are green, verify post-merge CI, then remediate AUD-111 (working-memory persistence failures are still ignored by `record_turn` / `refresh_working_memory`).
- Physical ARM64 Android, FFmpeg/FFprobe on-device, live zero-cost provider billing/quota/fallback, and full UI-to-render-to-Gallery/restart acceptance remain unverified. Phase 0 remains NOT ACCEPTED; no APK packaging.

## Handoff — 9 December 2026 (after PR #57)

- Main source: `b98aa05212533502b3cc266907c4767e083137f9`; branch guide docs commit `72af911885399d94f4d102f013eda9f56205fdce`.
- PR #56 asset write-back fix merged as `ed68fe92126d8a227b636c1154c6b11b3612c006`; exact-head push/PR CI passed; post-merge run `48210659438` still running at checkpoint.
- PR #57 physical-device acceptance harness improvement merged as `b98aa05212533502b3cc266907c4767e083137f9`; actual Bridge render, FFprobe final validation, Gallery, Android app restart, Bridge restart/recovery. Exact-head push/PR runs `48210506872` / `48210534900` SUCCESS; post-merge run `48210842203` queued.
- Firebase Test Lab physical-device workflow has NOT been run. No physical device result is claimed; manual workflow requires Firebase secret/variable. No release APK built.
- Audit Section 116 / AUD-133 commit `c1adcaa4d87ec4f7262936c86839d21508133805`; roadmap `eb0819526d5b965cab457e817452666d7876880a`; branch guide `72af911885399d94f4d102f013eda9f56205fdce`.
- Branch inventory 67 refs, 0 open PR. Three stale 0-ahead refs remain candidates; deletion unavailable through this connector.
- Product readiness NOT READY; audit scorecard retired separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Live provider and physical Android/full E2E remain unverified.
- Next: verify `48210659438` and `48210842203`, then execute physical acceptance only with authorized Firebase access. Continue Phase 0; do not build release APK prematurely.

## Handoff — 9 December 2026 (PR #56–#57 post-merge CI complete)

- Main source SHA: `b98aa05212533502b3cc266907c4767e083137f9`.
- PR #56 post-merge run `48210659438` SUCCESS: 203 Python tests and Android Kotlin/JVM/instrumentation-source compile.
- PR #57 post-merge run `48210842203` SUCCESS: 203 Python tests and Android Kotlin/JVM/instrumentation-source compile.
- Physical Firebase Test Lab workflow NOT RUN. CI did not execute instrumentation on a physical device; no device acceptance claim and no release APK packaging.
- Audit report update `f53b321d28daa88c231cb25248caef967f334c05`; roadmap update `5e677772faf6ea50875cd8276dfc67645254063b`.
- Product readiness NOT READY; audit scorecard retired separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Live provider billing/quota and physical Android/full UI E2E remain hard gates.
- Next: run physical device workflow only through an authorized workflow-dispatch path with Firebase credentials; continue remaining Phase 0 source and live-provider acceptance. Do not prioritize release APK.

## Handoff — 9 December 2026 (PR #58 validation active)

- Main checkpoint: `10ad67ad38dcb4ffc70628dfe6dde3e7027a45b1`.
- PR #56 post-merge Engine Tests `48210659438` SUCCESS on `ed68fe92126d8a227b636c1154c6b11b3612c006`: 203 Python tests + Android Kotlin/JVM/instrumentation-source compile.
- PR #57 post-merge Engine Tests `48210842203` SUCCESS on `b98aa05212533502b3cc266907c4767e083137f9`: 203 Python tests + Android Kotlin/JVM/instrumentation-source compile. It extends physical acceptance test source to real Bridge render, FFprobe, Gallery, app restart, Bridge restart/recovery. Firebase Test Lab physical-device workflow has NOT been dispatched/run.
- PR #58: https://github.com/vinzhy80/Ghjs/pull/58, branch `fix/context-memory-persistence-contract-20261209`, exact head `e5a7988909c0f0a3f109450898e4a55fea00bc8e`. Context-manager writes now raise a typed persistence error; Agent Hub returns a successful model answer with explicit `memory_persisted=false` / `memory_warning` metadata when history or working-memory persistence fails; Android shows the warning. Exact-head push run `48211579739`: Python 212 tests SUCCESS; Android compile in progress. PR run `48211587824`: Python SUCCESS; Android compile in progress. Do not merge until both exact-head workflows pass.
- Latest inventory: 69 branch refs, one open PR (#58). No ref cleanup performed; connector exposes no delete-branch operation.
- Firebase Test Lab workflow still requires `FIREBASE_SERVICE_ACCOUNT_JSON` and `FIREBASE_PROJECT_ID`; physical execution NOT RUN, and no device pass is claimed.
- Product readiness NOT READY; audit scorecard retired separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. No release APK.
- Next: finish PR #58 Android CI and post-merge CI; continue Phase 0 only after verified evidence. Do not repeat completed audits or duplicate merged changes.

## Handoff — 9 December 2026 (AUD-111 merged through PR #58)

- Main SHA: `7ae6e9f16f067a545bcff2327d3e43b213ce2631`.
- PR #58 merged AUD-111: `ContextPersistenceError` now reports failed session/working/visual memory writes; Agent Hub preserves successful AI output and emits `memory_persisted` / `memory_warning`; Android Chat UI displays a persistence warning.
- Exact PR #58 head `e5a7988909c0f0a3f109450898e4a55fea00bc8e`: push run `48211579739` and PR run `48211587824` SUCCESS. Python 212 tests PASS, plus Android Kotlin/JVM/instrumentation-source compile PASS.
- Post-merge run `48211944566` on exact main SHA: Python job SUCCESS; Android Kotlin/JVM/instrumentation-source job still running at handoff. No APK packaging.
- Duplicate PR #59 was closed unmerged after exact comparison showed the same AUD-111 files/patches, and it had diverged behind the newer main. Do not merge its branch.
- Branch inventory 69 refs; 0 open PRs. No ref deletion was done; connector lacks delete-branch operation.
- PR #56 and #57 post-merge CI both SUCCESS. PR #57 supplies a physical-device acceptance harness, but Firebase Test Lab workflow has NOT RUN; no physical device result is claimed.
- Remaining hard gates: Firebase Test Lab on an actual supported ARM64 device, actual FFmpeg/FFprobe render, Gallery/MediaStore, restart/recovery, live provider zero-cost billing/price/quota/fallback, and full UI → Bridge → assets → render → Gallery journey. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; no release APK.
- Next: finish post-merge run `48211944566`, then move to the next outstanding, evidenced Phase 0 blocker without repeating AUD-111 or other merged PRs.

## Handoff — 9 December 2026 (after PR #58)

- Main source merge `7ae6e9f16f067a545bcff2327d3e43b213ce2631`; main HEAD at checkpoint `a021f2aaf2c3041a0646f8f51c24dde0eba038e5`.
- PR #58 merged AUD-111: context persistence failures are surfaced without discarding a successful AI reply; Android displays the warning. Exact PR head `e5a7988909c0f0a3f109450898e4a55fea00bc8e`; push/PR runs `48211579739` / `48211587824` SUCCESS.
- PR #59 closed as duplicate; no duplicate merge.
- Main post-merge run `48211944566` was still running at checkpoint.
- Audit Section 117 commit `72d88af1ad700816dad02ac405072c8bad4e52e5`; roadmap `e56bf2f73b3feead7bff20593571901cb55d9306`; branch guide `f885cbf19b9df6d6e5ef73ac4f5f752354f50bd4`.
- Product readiness NOT READY; audit scorecard retired separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical Android, live provider billing/quota, and full E2E remain unverified. No APK packaging.
- Next: verify `48211944566`; continue physical-device and live-provider acceptance, plus context-state corruption recovery. Avoid duplicate PR #58.

## Verification update — PR #58 post-merge CI

- Run `48211944566` SUCCESS on exact merge SHA `7ae6e9f16f067a545bcff2327d3e43b213ce2631`: 212 Python tests and all Android compile/JVM/instrumentation-source jobs passed.
- Audit update `5d735b7a1d945376378dde9d17305139413f62f6`; roadmap `f39ef4abc5331b7ee0fa428af2bf8a2e064386b0`.
- PR #59 closed duplicate; do not repeat AUD-111 implementation. Session-state corruption recovery and physical storage fault injection remain open.

## Handoff — 9 December 2026 (active PR #60)

- Main source baseline `7ae6e9f16f067a545bcff2327d3e43b213ce2631`; current main docs HEAD `50d41170a6b181ebaab035d5b0b1cff04e1594b9`.
- PR #60 active, exact head `1b701fbd946efff4caff0b7bd09f9782ab3c348c`: AUD-134 preserves malformed/unreadable session-state files and prevents silent reset/overwrite.
- Python tests 219 PASS on push/PR runs `48212566302` / `48212591589`; Android compile/JVM/instrumentation-source checks still running. No merge until exact-head checks pass.
- Audit Section 118 commit `c9cb4d0be0e5d6da7478f9db49bf9adcc90cbf57`.
- Branch refs 70, open PR 1. Product readiness NOT READY; audit scorecard retired separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical Android and live provider acceptance remain unverified. No APK packaging.
- Next: complete PR #60 CI, then continue remaining Phase 0 gates.

## Handoff correction — 9 December 2026

- PR #58 post-merge run `48211944566` is now **SUCCESS** on merge SHA `7ae6e9f16f067a545bcff2327d3e43b213ce2631`; 212 Python tests and all Android compile/JVM/instrumentation-source checks pass.
- PR #60 exact latest head `c49a99caa78c6eabe8b86e4f4914ec7b1abe3899`: AUD-134 now preserves malformed/unreadable session files; low-level `save_state()` validates existing state before replace. Exact push run `48212740637` and PR run `48212747847` Python jobs SUCCESS at **220 tests**. Android jobs still in progress; no merge until both exact-head Android jobs pass.
- Audit Section 118 updated in commit `c893c50ed4fa0df2965f78030704b20fac5edcbb`; main PROJECT_MEMORY update `9497b09274d5cfb60f4473eb69398a0842494b73`.
- 70 branch refs, 1 open PR (#60). No refs deleted.
- Physical-device Firebase Test Lab NOT RUN. Provider-live zero-cost/tier/quota/fallback and full UI→Bridge→assets→render→Gallery/restart remain unverified. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; no APK packaging.

## Handoff — 9 December 2026 (after PR #60)

- Main source: `204b139f5c37002d70c2f93398de62c8d2cd0368`.
- PR #60 merged AUD-134: corrupt/unreadable session state is preserved instead of silently replaced by an empty default. Exact head `c49a99caa78c6eabe8b86e4f4914ec7b1abe3899`; push/PR runs `48212740637` / `48212747847` SUCCESS, 220 Python tests and Android compile/JVM/instrumentation-source checks.
- Post-merge main run `48213106325` queued at checkpoint.
- Audit Section 118 commit `b53105e050d1caa4b2f76771f27b6825b62d4f84`; roadmap `60f626a745b8e7803a2861134f284e5db78e1b93`.
- Branch inventory 71 refs / 0 open PR. PR #59 duplicate closed; no refs deleted.
- Product readiness NOT READY; audit scorecard retired separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical Android, live provider billing/quota, and full UI-to-output E2E remain unverified. No APK.
- Next: verify `48213106325`, then continue remaining physical-device and live-provider acceptance. Avoid duplicate PR #58–#60.

## Handoff — 9 December 2026 (PR #60 merged; PR #61 active)

- Current main: `26ee9caf80903964904f69a662f374ff9cf50fbf`.
- PR #60 AUD-134 merged as `204b139f5c37002d70c2f93398de62c8d2cd0368`; post-merge run `48213106325` **SUCCESS**. 220 Python tests + Android Kotlin/JVM/instrumentation-source compile passed.
- PR #61 https://github.com/vinzhy80/Ghjs/pull/61, exact head `e968936acff28845c13069f2d96a03a5ec4ecac1`: Free Router is retained with empty model cache and advertises image/tool capabilities; tests cover automatic visual and pipeline route selection. Exact push `48213545502` and PR `48213617203`: Python 221 tests PASS; Android compile/JVM/instrumentation source jobs IN PROGRESS at checkpoint. Do not merge before both exact-head workflows pass.
- 71 branch refs, 1 open PR (#61). No branch refs deleted.
- Physical device Firebase Test Lab NOT RUN. Workflow dispatch + Firebase credentials are not available in this connector context; no real-device pass is claimed.
- Live provider zero-dollar usage/quota/fallback and complete UI→Bridge→asset→render→Gallery/restart remain hard acceptance gates. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; no release APK.

## Handoff — 9 December 2026 (PR #61 merged)

- Main merge SHA: `f2801fb27b4c102705999cc691fb146f7d6f1b25`.
- PR #61 AUD-135 merged: OpenRouter Free Router is included with an empty verified-model cache, supports Auto Router visual and tool/pipeline profiles, and does not claim reasoning support. Paid model fallback remains excluded.
- Exact PR #61 head `e968936acff28845c13069f2d96a03a5ec4ecac1`: push run `48213545502`, PR run `48213617203` both SUCCESS; 221 Python tests and Kotlin/JVM/instrumentation-source compile passed.
- Post-merge Engine Tests run `48214043248` was queued at handoff. Verify exact main merge SHA and both job results.
- PR #60 AUD-134 post-merge Engine Tests `48213106325` SUCCESS; 220 Python tests + Android compile/JVM/instrumentation-source pass.
- PR #56/#57/#58 and all earlier fixes remain integrated. No open PRs were expected at this checkpoint; no branch refs deleted.
- Hard gates still open: dispatch Firebase Test Lab with authorized repo secret/variable, run actual FFmpeg/FFprobe render through Bridge on Android, Gallery/MediaStore, app/Bridge restart, live provider zero-cost/limits/fallback, and full UI workflow. No physical-device pass claimed. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; no release APK.

## Handoff verification — PR #61 post-merge complete

- Exact post-merge run `48214043248` on `f2801fb27b4c102705999cc691fb146f7d6f1b25` **SUCCESS**: 221 Python tests and all Android Kotlin/JVM/instrumentation-source jobs passed.
- Exact PR #61 push/PR checks `48213545502` and `48213617203` SUCCESS.
- Latest product source PRs #55/#56/#57/#58/#60/#61 are merged. No open PRs at the last inventory check. Historical branch refs not deleted.
- Do not claim physical Firebase Test Lab, live provider billing, real device FFmpeg/FFprobe, Gallery/MediaStore or restart acceptance; those remain not run. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; no release APK.

## 9 Desember 2026 — Handoff setelah PR #62 dan #63

### Baseline dan merge terverifikasi
- Source baseline after PR #63: `7f0df192887c07e2d91c0b7e5ac0a8c7630bdfb6`. The following mainline commit `092fbdc1a961911348a70cf63b1b2b1c11c3154c` only synchronizes documentation and does not change application source.
- PR #62 Gallery state consolidation merged: `81827f77e2937bbbf0dc05b07f0e78f6e02e210f`. Exact-head push/PR runs `48215173139` / `48215216971` dan post-merge Engine Tests `48215618177` SUCCESS.
- PR #63 quota fail-closed merged: `7f0df192887c07e2d91c0b7e5ac0a8c7630bdfb6`. Exact-head push/PR runs `48215832572` / `48215879711` dan post-merge Engine Tests `48216179956` SUCCESS.
- PR #63: route tidak lagi dipilih jika quota tracker hilang. Call site produksi di `llm_hub.py` dan CLI memasok `usage_tracker.summary()`.

### Hasil rekonsiliasi branch
- 73 refs dan 0 open PR sesudah merge; tidak ada branch refs yang dihapus.
- Branch chat attachment bounded/fail-closed, SSE terminal, CLI Bridge auth, workspace refresh, dan Gallery cancellation dibandingkan dengan main. Patch/tes inti yang sudah identik atau telah digantikan oleh kontrak lebih baru tidak digabung ulang. Branch workspace yang lebih tua dikarantina karena penanganan cancellation tidak setara dengan helper main.
- Peta keputusan rinci dicatat di `docs/BRANCH-GUIDE.md`.

### Batas dan next action
- CI PASS bukan device acceptance. Workflow Firebase Test Lab bersifat manual dan memerlukan secret `FIREBASE_SERVICE_ACCOUNT_JSON` + variable `FIREBASE_PROJECT_ID`; workflow belum dijalankan dan koneksi GitHub saat ini tidak menyediakan aksi workflow-dispatch.
- Instrumentation source yang tersedia memakai direct Bridge render; belum mencakup user-driven UI/provider flow atau Android MediaStore/System Gallery. Live provider zero-cost/billing/quota/fallback juga belum diuji.
- Product readiness terakhir NOT READY; Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 belum diotorisasi. audit scorecard retired adalah ukuran berbeda. Tidak ada APK release.
- Lanjutkan rekonsiliasi diff unik tersisa dan audit alur E2E/provider. Jangan menghapus refs tanpa bukti branch tidak menyimpan perubahan unik/dependensi; jangan memprioritaskan build APK.
### Branch audit lanjutan — 9 Desember 2026

- Rekap GitHub: 63 PR historis; 32 merged, 31 closed-unmerged, 0 open. Branch refs berjumlah 73.
- Tiga branch tanpa PR memiliki `ahead_by = 0` terhadap main (tidak menyimpan commit unik yang belum masuk): `fix/memory-persistence-fail-closed-20261209` (0 ahead / 61 behind), `phase-0/device-acceptance-metadata-20261209` (0 / 110), dan `phase-0/remediate-aud-131-media-realpath` (0 / 179). Diklasifikasikan stale/sudah terintegrasi, bukan kandidat merge.
- Empat branch lama yang divergen masih memiliki diff unik besar dan tidak boleh di-merge wholesale: `audit/core-reliability-2026-12` (256 ahead / 368 behind), `audit/quality-validation` (30 / 368), `codex/stabilization-audit` (287 / 368), dan `phase-1/security-data-integrity` (62 / 277). Semuanya dipertahankan untuk referensi dan dikarantina; branch Phase 1 tidak diotorisasi untuk porting saat ini.
- PR #59 secara eksplisit ditutup sebagai duplikat PR #58. PR #46 dinyatakan superseded oleh cancellation fix yang sudah di main. PR #11 dinyatakan superseded oleh PR #33; PR #10 dinyatakan superseded oleh PR #15. PR #1 dan #2 ditutup dan dikarantina karena divergensi besar serta perubahan unik yang belum direkonsiliasi.
- Cleanup fisik ref belum selesai: koneksi GitHub yang tersedia tidak memiliki aksi delete-ref. Tidak ada branch dihapus atau di-force-update.
### Pemetaan closed-unmerged PR lama ke integrasi mainline

- PR #30 mengintegrasikan media descriptor hardening: validasi path canonical, pinned file descriptors, stream/thumbnail dan deletion guard.
- PR #31 mengonsolidasikan reliability stack Fase 0 di atas main, menggantikan rangkaian PR lama yang tumpang tindih: session deletion/tombstone, Gallery fail-closed + retry, Bridge/bootstrap lifecycle + ZIP path, chat/session persistence + attachment contracts, render lifecycle/validation, quota/provider evidence, project metadata dan media QA.
- PR #32 secara eksplisit mem-port tiga residual scope yang tidak masuk PR #31: AUD-053 chat-history persistence, AUD-125 bootstrap archive path, dan AUD-132 ChatController mutation lifecycle (asal PR lama #6, #12, #14).
- PR #33 menggantikan branch device-lab lama (#11) dengan workflow Firebase Test Lab dan instrumentation mainline.
- PR #34 hanya mem-port perubahan yang ditelaah dari PR lama #1: network URL validation/pinning untuk Python-owned fetch, media download isolation, render path confinement dan FFprobe QA. Batas yang tetap dicatat: request internal/segment yt-dlp tidak sepenuhnya berada di bawah transport IP-pinned Python; jangan menyebutnya sandbox egress penuh.
- PR #35 mem-port perubahan kredensial/persistence terpilih dari PR lama #2: API key melalui header, pembatasan redirect origin, serta error saat persistence provider-config gagal.
- PR #36 memperkuat pemilihan model gratis dan transport secret di Android/Bridge; PR #37 mengunci target symlink bootstrap ke staging/app prefix.
- Karena port terukur di atas sudah masuk main, branch PR lama #1–#29 yang ditutup tanpa merge bukan antrean merge. Jangan merge branch tersebut wholesale; hanya port ulang satu temuan spesifik jika ada bukti bahwa baseline terkini masih belum menanganinya.
## Handoff — setelah PR #64 (9 Desember 2026)

### Mainline
- Main HEAD: `0b8f84715490dab5b4f830b522ed3832c7fe4421` (PR #64 merge).
- PR #64 exact head `03113debd4f73a618a2577796e2aa97995bfafef`; push `48217726699` dan PR `48217775430` SUCCESS 2/2. Python suite 237 tests PASS; Android Kotlin/JVM/instrumentation-source compile PASS; tidak ada APK packaging.
- Post-merge run `48218108242`: Python job SUCCESS, Android compile IN_PROGRESS saat checkpoint. Periksa hasilnya sebelum memperbarui status.

### Remediasi PR #64
- URL awal yt-dlp dibatasi ke HTTP(S), credential-free, host publik/resolvable, tidak lokal/reserved.
- Stock Worker sekarang memakai `_safe_urlopen` (pinned public IP + validasi redirect), streaming cap 512 MiB, temporary file + fsync + atomic replace, mempertahankan aset lama saat gagal.
- `engine.fetch` menolak port eksplisit 0.

### Blocker teknis berikutnya
- Residual utama keamanan: yt-dlp child process masih melakukan extractor/redirect/manifest/segment requests melalui transport internal. URL awal telah divalidasi tetapi seluruh egress belum dipin/diisolasi. Audit dan implementasikan batas proses (atau nonaktifkan direct yt-dlp URL download sampai bisa dibatasi); jangan klaim selesai hanya dari guard URL awal.
- Jalankan physical-device acceptance manual dan buktikan Bootstrap, FFmpeg/FFprobe, user-driven UI render, Gallery/MediaStore, playback, delete, restart, dan persistence.
- Buktikan provider live gratis: harga input/output nol, kuota, billing, rate limit, fallback dan usage evidence.
- 74 branch refs; 64 PR historis (33 merged, 31 closed-unmerged), 0 open. Branch fix PR #64 tetap sebagai arsip; delete refs belum dilakukan.
- Product readiness tetap NOT READY; Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 belum diotorisasi. Tidak ada APK release build.

## Handoff — setelah PR #65 (9 Desember 2026)

### Mainline dan validasi
- Main HEAD: `5201824f1f1714c4c579b0005ef73ed2c60d72fb` (PR #65 merge).
- PR #65 exact head: `3a8ae73087e31ee5a8485bbedebf3b5a592d91b5`; push run `48219001386` dan PR run `48219040743` **SUCCESS 2/2**.
- Regression results: Python **244 tests PASS**, Node **78 tests PASS**, Android Kotlin/JVM/instrumentation-source compile **PASS**. Post-merge Engine Tests run `48219303256` pada merge SHA yang sama **SUCCESS 2/2**.
- PR #65 menutup AUD-136 source-level: seluruh workspace path helpers memakai validator kanonis, menolak traversal/alias, control chars, symlink root, serta symlink workspace. Ini tidak mengklaim device filesystem fault injection.
- Repository inventory: 76 branch refs; 65 historical PR, 34 merged, 31 closed-unmerged, 0 open. Tidak ada ref dihapus.

### Residual dan langkah berikut
- PR #64 URL guard + bounded Stock Worker sudah integrated, tetapi internal yt-dlp requests/redirects/manifests/segments belum dibuktikan terkendali.
- Branch `fix/ytdlp-forced-public-egress-proxy-20261209` sedang mengembangkan proxy loopback yang mem-pin public destinations. Re-fetch current branch head and CI, review protocol coverage and bypass paths, and do not merge docs from that divergent branch wholesale.
- Physical-device acceptance tetap NOT RUN: Firebase Test Lab memerlukan secret `FIREBASE_SERVICE_ACCOUNT_JSON` dan variable `FIREBASE_PROJECT_ID`; tidak tersedia action dispatch dari koneksi GitHub saat ini. Jangan mengklaim FFmpeg/FFprobe, Gallery/MediaStore, app/Bridge restart, atau full UI E2E telah berjalan di device nyata.
- Live provider request, actual zero-dollar billing, account-specific quota/rate limits, dan fallback belum terbukti.
- Product readiness tetap NOT READY; Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. No APK release build.
- Next: close/review residual yt-dlp egress with exact-head tests, then pursue authorized physical-device and provider-live acceptance. Avoid repeating AUD-136/AUD-135/#64 work.

## Handoff — 9 Desember 2026 setelah PR #66

### Baseline dan validasi
- `main` source HEAD: `6cffdacba4b0f28a115d05d66f4be85cde7f98d8`.
- PR #66 exact head `98b850f2060fd164631ec1b4fd32cba985a32eef`, merge `6cffdacba4b0f28a115d05d66f4be85cde7f98d8`.
- Push run `48220729663`, PR run `48220737224`, dan post-merge run `48221065806`: SUCCESS 2/2. Python: 253 tests; Android Kotlin/JVM/instrumentation-source compile: PASS; no APK packaging.
- Mainline already includes PR #62 Gallery-state consolidation, #63 quota fail-closed, #64 bounded media download, #65 path hardening, and #66 forced yt-dlp egress proxy.

### Egress implementation
- Supported yt-dlp HTTP/S request path routes through loopback-only `PublicEgressProxy`; per-request DNS/public IP validation and pinned connect; HTTP port 80; HTTPS CONNECT 443; TLS passthrough.
- `--ignore-config`, `--proxy`, explicit proxy environment (upper/lower), blank NO_PROXY; HLS native; protocol allowlist limits chosen downloads to HTTP/S, HTTP DASH segments, native HLS.
- 253 Python tests include proxy HTTP forwarding, HTTPS CONNECT, private/link-local denial, redirect target re-check, nonstandard-port rejection, protocol allowlist and child proxy environment.
- Important limit: this is not an OS-level network firewall/namespace/seccomp boundary. Unknown direct socket use by future code is not ruled out. Device and live provider acceptance remain open.

### Next actions
- Run manual Firebase Test Lab lane after required secret/variable are configured and available through an authorized workflow-dispatch action; that action is not exposed by the current GitHub connector.
- Validate on physical Android: actual bootstrap, FFmpeg/FFprobe, UI-driven render, Gallery/MediaStore/System Gallery, playback, delete, kill/restart and persistence.
- Verify live provider zero-cost claims from actual price/quota/billing/usage evidence and exercise fallback/RPM handling.
- Maintain product readiness NOT READY; Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 not authorized. Audit completeness retired audit scorecard is not product readiness.
- Keep release APK packaging deferred.

## Handoff — AUD-137/AUD-138 dicatat (9 Desember 2026)

- Laporan audit Phase 0 diperbarui dengan Section 124 (AUD-137) dan Section 125 (AUD-138).
- AUD-137 merekam PR #66 egress proxy pada jalur yt-dlp HTTP(S), exact-head + post-merge tests hijau. Jangan klaim OS-level sandbox; physical device/live provider belum dijalankan.
- AUD-138 merekam false failure di project-copy success log; fix project_name → opts.project dan regression copy-to-workspace + JSON success ada pada PR #66.
- PR #66 main merge SHA 6cffdacba4b0f28a115d05d66f4be85cde7f98d8; exact PR checks 253 Python / 78 Node / Android compile pass; post-merge Engine Tests run 48221065806 SUCCESS 2/2.
- Phase 0 IN PROGRESS / NOT ACCEPTED; Product readiness NOT READY; audit scorecard retired terpisah; Phase 1 unauthorized; no APK build.
- Remaining hard gates: physical Android ARM64 bootstrap/runtime, FFmpeg/FFprobe, user-driven UI→AI/assets→render→Gallery/MediaStore/playback/delete/restart, dan provider-live zero-cost billing/quota/fallback.


## Handoff — setelah PR #67/#68 (9 Desember 2026)

- Main HEAD dcfa6c3828fbca1a4cc01dc4238a13082266ac96.
- PR #67 shared path-name validation pada media download merged; backslash aliases ditolak via engine.workspace_paths.validate_workspace_name(). Exact push/PR + post-merge CI SUCCESS 2/2; 253 Python / 78 Node / Android compile/JVM/instrumentation.
- PR #68 AUD-140 merged. Missing --project workspace fails before yt-dlp/network; workspace is revalidated before copy, and deletion during download yields error rather than JSON success while Library artifact remains. Exact push/PR + post-merge CI SUCCESS 2/2; 255 Python / 78 Node / Android compile/JVM/instrumentation.
- Audit Section126 = AUD-140; PR #67 is a follow-up to AUD-136. Inventory 78 branch refs; 68 PR historical (37 merged,31 closed-unmerged), 0 open; no branch refs deleted.
- Product readiness NOT READY; audit scorecard retired separate; Phase 0 IN PROGRESS / NOT ACCEPTED; Phase1 unauthorized. Physical device/runtime and provider-live gates remain unverified. No APK.


### 2026-12-09 11:13 WIB — Continuation checkpoint after PR #68
- Revalidated repository ownership/permissions and current product baseline. Main HEAD at inspection: `90d062992664b438bdd51c809cbb9dd9399a4499` (documentation-only child of source baseline `dcfa6c3828fbca1a4cc01dc4238a13082266ac96`). Repository is writable through the owner-linked GitHub connection.
- Confirmed PR #64–#68 are merged and no open PRs remain in the latest PR search. Main source baseline includes bounded/pinned stock downloads, configured yt-dlp HTTP(S) egress proxy, canonical workspace path/name validation, and fail-closed missing-project download behavior.
- Verified Engine Tests post-merge run `48223405187` on exact source SHA `dcfa6c3828fbca1a4cc01dc4238a13082266ac96` completed SUCCESS. README records 255 Python tests, 78 Node tests, Kotlin compile, JVM tests, and instrumentation-source compile. This is not a CI run on the later documentation-only HEAD.
- Re-read the current Phase 0 audit report on `phase-0/audit-progress` (blob `6d4a22697537e25e5e5aee0552bcb109801b42df`), current device acceptance workflow, instrumentation suite, and device acceptance procedure. Existing device suite covers bootstrap/Bridge health, local FFmpeg/FFprobe smoke, direct Bridge render, output metadata, Gallery repository listing, app-process restart, and Bridge-process restart. It does not establish full user-driven UI/provider workflow or Android System Gallery/MediaStore behavior.
- Confirmed Firebase Test Lab workflow is manual and requires repository secret `FIREBASE_SERVICE_ACCOUNT_JSON` plus variable `FIREBASE_PROJECT_ID`. This session did not dispatch the workflow; no physical-device, live provider/billing, or full UI E2E test was run. No APK packaging was run.
- No production source or test code was changed in this continuation. No new source defect was established by the checks performed; avoid creating another overlapping remediation branch or repeating already-merged fixes.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Product readiness remains NOT READY; historical audit score retired audit scorecard is not product readiness. Phase 1 remains unauthorized. APK remains deferred.
- Next concrete work: continue only from current main with a source-backed, non-duplicate defect and exact-head regression/CI; separately obtain authorized Firebase QA configuration to run the existing physical-device suite, then close the explicit UI→provider→asset→render→Gallery/MediaStore acceptance gap. Do not claim any device/provider gate closed until evidence is captured.


### 2026-12-09 — PR #69 AUD-141 router cooldown exhaustion fixed and integrated

- Current main at this handoff update: `47821a08b447f650331a6b59cb54cf85b3b99785`. Source merge SHA for this batch: `394138ee6ac07cedb685ca5e22519c6584d9c6c7` (PR #69 squash merge).
- Revalidated a reproducible source defect in `engine/router.py::route_call()`: the terminal path referenced undefined `diff` and `earliest_str`; when all provider keys were cooling down or every provider request failed, the error-reporting path raised `NameError` instead of reporting retry/unavailable state.
- PR #69 merged: https://github.com/vinzhy80/Ghjs/pull/69. Fix recomputes cooldown deadlines from latest provider state after attempts are exhausted and reports a bounded retry delay only when supported by cooldown evidence. If no cooldown deadline can be established, it returns an explicit exhausted/unavailable diagnostic. CLI exit code 42 and structured `RuntimeError` behavior are preserved.
- Added two regressions in `tests/test_legacy_router_free_policy.py`: all configured keys already cooling down; and provider attempts creating cooldowns during the same route call.
- Exact PR head: `eb44ece1e95cfc03de3bc5b471cbe53ba4df7786`. Push Engine Tests run `48244746283` SUCCESS: Python **257/257**, Node **78/78**, Android Kotlin/JVM/instrumentation-source compile SUCCESS. PR Engine Tests run `48244752494` SUCCESS: Python **257/257**, Android Kotlin/JVM/instrumentation-source compile SUCCESS. Post-merge main Engine Tests run `48245109402` on exact merge SHA `394138ee6ac07cedb685ca5e22519c6584d9c6c7` SUCCESS: Python **257/257**, Node **78/78**, Android Kotlin/JVM/instrumentation-source compile SUCCESS. No APK packaging.
- Durable documentation updated: Phase 0 audit branch now contains Section 127 / AUD-141 (commit `456801e345be9b6d14d28f321f26e3cf6af6e18c`); official roadmap branch records the same evidence (commit `a31f54a78bab20dc67c9677550c01e2028ee1a80`); README and branch guide on main include PR #69 and current inventory.
- Repository inventory after PR #69: **79 branch refs**, **69 historical PRs** (38 merged, 31 closed-unmerged), **0 open PRs**. The merged feature branch remains as an archive; no branch refs were deleted.
- No physical Android device workflow was dispatched, no live provider/billing/quota request was made, no full UI-driven production workflow was run, and no release APK was packaged. Firebase Test Lab still requires repository secret `FIREBASE_SERVICE_ACCOUNT_JSON` and variable `FIREBASE_PROJECT_ID` (or a connected physical ARM64 device for the local test lane).
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Product readiness remains **NOT READY**; audit deliverable score **retired audit scorecard** remains separate. Phase 1 is unauthorized. APK packaging remains deferred.
- Next: continue from this current mainline with a new, non-duplicate Phase 0 source defect and exact-head regression; separately obtain authorized physical-device QA execution and live free-provider evidence. Do not claim device/provider/UI end-to-end acceptance from CI-only results.


### 2026-12-09 — Dua remediasi legacy AI router terintegrasi (PR #69 dan #70)

- Main HEAD sebelum handoff ini: `3f68ec2d93b83f2a4f211f2f1518501139f195a9`. Source baseline terbaru: PR #70 merge SHA `8ea642c17c4174978c689812e7c352302844d072` (PR #69 sebelumnya merged sebagai `394138ee6ac07cedb685ca5e22519c6584d9c6c7`).
- PR #69 / AUD-141 memperbaiki `engine/router.py::route_call()` yang memakai `diff` dan `earliest_str` tanpa definisi saat seluruh provider habis. Router kini menghitung ulang cooldown deadline dari state terbaru, memberi retry delay bila ada bukti deadline, atau error eksplisit bila seluruh percobaan gagal/tidak tersedia. Merge: `394138ee6ac07cedb685ca5e22519c6584d9c6c7`.
- PR #70 / AUD-142 memperbaiki legacy cooldown/pacing ledger yang fail-open. Existing corrupt/unreadable/schema-invalid state sekarang fail-closed dan bytes asli dipertahankan. State write memakai temporary file unik same-directory, flush/fsync, atomic replace, cleanup, dan propagasi error; bila pacing/cooldown tidak dapat dipersist, request dihentikan sebelum provider API dipanggil. Merge: `8ea642c17c4174978c689812e7c352302844d072`.
- Validasi PR #69: exact-head push/PR runs `48244746283` / `48244752494` SUCCESS; Python 257/257, Node 78/78 (push), Android Kotlin/JVM/instrumentation-source compile PASS. Post-merge `48245109402` SUCCESS 2/2 dengan Python 257, Node 78, Android compile/JVM/instrumentation-source PASS.
- Validasi PR #70: exact-head push/PR runs `48245664568` / `48245697255` SUCCESS; Python 263/263, Node 78/78 (push), Android Kotlin/JVM/instrumentation-source compile PASS. Post-merge main run `48246046019` pada exact merge SHA `8ea642c17c4174978c689812e7c352302844d072` SUCCESS 2/2: Python 263/263, Node 78/78, Android Kotlin compile, JVM unit tests, instrumentation-source compile PASS. No APK packaging.
- Audit branch `phase-0/audit-progress` updated with Section 127 / AUD-141 and Section 128 / AUD-142; last documentation commit `800c63ef60606100773992778d1b522f8c356dd7`. Roadmap branch `docs/content-studio-roadmap` references both fixes and exact validation; last update `a4cb16129ad7d1b27b57393e08be22bf01f22076`.
- Main README and `docs/BRANCH-GUIDE.md` reflect PR #69/#70, inventory, and test evidence. Latest README update `1f30b1228625826d78a21238ab49e6c77bad1387`; latest branch-guide update/current main pre-handoff `3f68ec2d93b83f2a4f211f2f1518501139f195a9`.
- Current repository inventory: **80 branch refs**, **70 PRs** (39 merged, 31 closed-unmerged), **0 open PRs**. Merged source branches remain as archives; no branch ref deleted.
- No Firebase Test Lab run, local USB physical-device run, actual Android FFmpeg/FFprobe runtime acceptance, MediaStore/System Gallery validation, full user-driven UI→provider→assets→render→Gallery E2E, restart acceptance on a physical device, or live zero-cost provider/billing/quota/fallback test was run in these two PRs. CI compile/source tests must not be reported as those acceptance results. No release APK was built.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Product readiness remains **NOT READY**; audit deliverable score **retired audit scorecard** is separate. Phase 1 remains unauthorized; APK packaging deferred.
- Next: continue source-backed, non-duplicate Phase 0 remediation and regression work. In parallel, close actual Android/provider/user-flow acceptance gates only when a physical-device run and live-provider evidence are available. Note legacy router process-concurrency serialization remains outside PR #70 and must not be treated as closed by its atomic-write fix.


### 2026-12-09 — PR #70 / AUD-142 cooldown-ledger persistence fix completed

- Main HEAD before this handoff update: `3f68ec2d93b83f2a4f211f2f1518501139f195a9`. Current product source baseline: PR #70 merge SHA `8ea642c17c4174978c689812e7c352302844d072`.
- Confirmed AUD-142 in the legacy production-used route: `engine/director.py` imports `engine.router.route_call()`; that route read cooldown state through `load_state()` and wrote pacing/cooldown state through `save_state()`. Existing unreadable/malformed state had been silently replaced by an empty dict, and all write/replace errors had been swallowed. This could discard rate-limit/cooldown evidence and proceed as if persistence succeeded.
- PR #70 merged: https://github.com/vinzhy80/Ghjs/pull/70. The code now initializes empty state only when the ledger file is genuinely absent; existing unreadable/malformed/schema-invalid files raise a fail-closed RuntimeError without overwriting original bytes. It validates the fields consumed by the legacy router. Writes use a unique same-directory temporary file, flush/fsync, atomic replace, cleanup, and propagate failure so pacing/cooldown callers stop instead of making a provider request under a false persistence assumption.
- Six added regressions cover missing file default, corrupt existing byte preservation, invalid nested provider schema, successful atomic save/no temporary residue, failed replace preserving last-good state, and pacing persistence failure abort-before-provider-call.
- Exact PR head `8f5a408f3dc47dabe51bdc80d67ff86b7ca7b23a`. Push Engine Tests run `48245664568` SUCCESS and PR run `48245697255` SUCCESS. Both validate Python **263/263**; push validates Node **78/78**; Android Kotlin/JVM/instrumentation-source compile passes on both.
- Post-merge Engine Tests run `48246046019` on exact merge SHA `8ea642c17c4174978c689812e7c352302844d072` **SUCCESS 2/2**: Python **263/263**, Node **78/78**, Android Kotlin compile, JVM unit tests, and instrumentation-source compile all PASS. No APK packaging.
- Audit branch now has Section 127 / AUD-141 and Section 128 / AUD-142, including post-merge proof. Latest audit documentation commit: `800c63ef60606100773992778d1b522f8c356dd7`. Official roadmap records both PRs and proof; latest roadmap commit `a4cb16129ad7d1b27b57393e08be22bf01f22076`.
- README and branch guide reflect source baseline PR #70 and the final post-merge pass. README update `1f30b1228625826d78a21238ab49e6c77bad1387`; branch-guide update / main at this checkpoint `3f68ec2d93b83f2a4f211f2f1518501139f195a9`.
- Repository inventory: **80 branch refs**, **70 PRs** (39 merged, 31 closed-unmerged), **0 open PRs**. Merged remediation branches remain archived; no branch refs were deleted.
- Boundary: no Android physical-device acceptance, Android filesystem fault injection, concurrent legacy-router process test, live-provider billing/quota/fallback, or full UI→provider→assets→render→Gallery/MediaStore E2E was executed by PR #70. The atomic-write fix does **not** close concurrent read-modify-write serialization; record this as a separate remaining source review/test target. No release APK was built.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Product readiness **NOT READY**; audit deliverable **retired audit scorecard** is a separate metric. Phase 1 remains unauthorized; APK packaging remains deferred.
- Next: inspect and test concurrent legacy-router pacing/ledger updates as a separate, non-overlapping issue; continue Phase 0 only and do not claim device/provider acceptance from CI evidence.


### 2026-12-09 — PR #71 / AUD-143 legacy router pacing serialization completed

- Main source merge SHA: `58f4082626cb07e460e0b7796c21ab4937331aa9`. Main documentation has since been updated with README/branch guide checkpoints; current HEAD may be a documentation-only descendant of this source baseline.
- Confirmed AUD-143 in the production-used legacy router: `engine/router.py::enforce_pacing()` previously read `last_call_ts`, waited, and wrote without synchronization. Concurrent workers could read the same timestamp and both proceed immediately. Concurrent `mark_key_cooldown()` read-modify-write operations could overwrite other key cooldown records even though each individual file replacement was atomic.
- PR #71 merged: https://github.com/vinzhy80/Ghjs/pull/71. Adds persistent adjacent lock file with process-local `threading.RLock` and POSIX `fcntl.flock`, rejecting symlink/non-regular lock targets and failing closed when cross-process locking is unavailable. Pacing slots are reserved in the ledger while locked; wait occurs outside the lock. Cooldown mutations use the same lock.
- New regressions: two same-provider calls concurrently reserve separate pacing start times; a forked child process cannot enter the same state critical section before the parent releases it.
- Exact PR head `6b0c40511b9d2d9434b77357629889cf2dbdaa5b`. Push run `48246921058` SUCCESS: Python **265/265**, Node **78/78**, Android Kotlin/JVM/instrumentation-source compile PASS. PR run `48247037533` SUCCESS: Python **265/265**, Android Kotlin/JVM/instrumentation-source compile PASS. Post-merge main run `48247365047` on exact merge SHA `58f4082626cb07e460e0b7796c21ab4937331aa9` SUCCESS 2/2: Python **265/265**, Node **78/78**, Android Kotlin compile, JVM unit tests, and instrumentation-source compile PASS. No APK packaging.
- Phase 0 audit branch now contains Section 129 / AUD-143, commit `cd9011217458261d6c1b245a0b633ddf69f94b00`. Official roadmap branch now records AUD-143 and exact CI evidence, commit `829333be5893395d8c7c272ea39649493fd393c8`.
- Main README updated with PR #71 and current counts in commit `6a2348be092ab3b0b17dbb65340c17a9cc0f8614`; main branch guide includes the PR #71 inventory row in commit `afd1d0fd89f16fc17b78c7162e167257a79613b3`.
- Inventory after PR #71: **81 branch refs**, **71 historical PRs** (40 merged, 31 closed-unmerged), **0 open PRs**. Merged feature branches remain archived; no branch refs were deleted.
- Boundaries: no physical-device Android stress test, actual provider rate-limit/billing/quota request, full UI→provider→assets→render→Gallery/MediaStore E2E, or APK build. The cross-process lock regression uses POSIX fork in GitHub CI; this is not device acceptance. Runtime scheduler delays after a reserved slot are not a hard real-time guarantee.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Product readiness remains **NOT READY**; historical audit deliverable score **retired audit scorecard** remains separate. Phase 1 unauthorized; APK packaging deferred.
- Next source-backed issue identified for follow-up: Android crash-recovery handler posts CrashActivity launch onto the main looper and then blocks/sleeps before killing the process. When the uncaught exception occurs on the main thread, the posted launch cannot execute while that same thread sleeps; investigate and fix recovery launch in a separate Android process with a non-recursive crash-process guard. Do not claim this is a root-cause fix for any user-observed crash; it only makes crash diagnostics more reliable.


### 2026-12-09 — PR #72 / AUD-144 crash-recovery launch integrated

- Current main HEAD before this handoff update: `619c9f43338702a2f4360c30ba38799fd1f0be7e`; product source merge SHA: `503e40fd308f4730082e83ff92713624356de010`.
- Confirmed source defect in `ContentStudioApp.installCrashHandler()`: it posted `CrashActivity` launch to the main looper, then slept and killed the process. If the uncaught exception occurred on the main thread, that looper could not execute the queued launch before termination. Recovery UI also previously shared the failing process.
- PR #72 merged: https://github.com/vinzhy80/Ghjs/pull/72. CrashActivity now runs in a dedicated `:crash` process. Main process requests the activity directly from the uncaught handler; the 600ms sleep and main-looper post are removed. App settings/notification/crash-handler initialization is confined to the main process; the isolated recovery process does not recursively install a crash-launch handler. CrashActivity no longer initializes shared StudioSettings from its isolated process.
- Added three JVM unit tests for the process guard: primary package process is main, `:crash` is not, and unknown/unrelated process names fail closed.
- Exact PR head `324dab34ec8ae6f3fa5fe28a56f2a75ee53727b0`. Push run `48248136949` SUCCESS and PR run `48248182995` SUCCESS: Python **265/265**, Node **78/78**, Android Kotlin compile, JVM unit tests, instrumentation-source compile PASS. Post-merge main run `48248616653` on exact merge SHA `503e40fd308f4730082e83ff92713624356de010` **SUCCESS 2/2**: Python **265/265**, Node **78/78**, Android Kotlin compile, JVM unit tests, instrumentation-source compile PASS. No APK packaging.
- Audit report Section 130 / AUD-144, including post-merge proof: branch `phase-0/audit-progress` commit `d6c4cdf5ee226cd707ccdb697159417d8469fc89`. Official roadmap branch records AUD-144 and post-merge proof in commit `554b527cc32e35a1fd3e9725a8f0345bfa33dbf3`.
- Main README updated with PR #72 and current inventory in commit `5062ea6771ca5eb3662d4e0914e755107f724221`; branch guide includes PR #72 in commit `619c9f43338702a2f4360c30ba38799fd1f0be7e`.
- Repository inventory: **82 branch refs**, **72 PRs** (41 merged, 31 closed-unmerged), **0 open PRs**. Merged remediation branches remain archived; no branch refs were deleted.
- Boundaries: no crash injection on a physical Android device, no evidence that background-activity-launch restrictions always permit the recovery screen, and no diagnosis/fix for the underlying exception that caused any particular crash. No physical-device full workflow, live provider/billing/quota/fallback, MediaStore/System Gallery E2E, or APK packaging was run.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Product readiness remains **NOT READY**; audit deliverable score **retired audit scorecard** remains separate. Phase 1 unauthorized; APK packaging deferred.
- Next: continue non-duplicate source-level Phase 0 remediation and targeted regression tests, while treating physical-device FFmpeg/FFprobe, full user-driven UI→provider→asset→render→Gallery/restart, and live zero-cost-provider acceptance as separate hard gates. Do not label crash recovery as proof that the app's root crash issue is resolved.


### Current continuation checkpoint — 2026-12-09 after PR #73

- Revalidated latest product-source merge PR #73 at `23d04adda2c199a7bb1a619013b92312bc1fc150`; later main changes in this checkpoint are documentation-only.
- PR #72 crash-recovery launch fix remains merged; PR #73 (AUD-145) adds atomic Bridge-asset publication and fail-closed startup. Post-merge CI run `48250243890` passed Python 265, Node 78, Kotlin compile, JVM tests, and instrumentation-source compile.
- This is source/CI evidence only. Real Android crash injection, physical-device runtime, FFmpeg/FFprobe, UI E2E, MediaStore, restart, and live provider checks remain open.
- Numeric phase-progress and readiness scorecards are retired. Phase 0 is IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; APK deferred.


### 2026-12-09 — PR #73 Bridge startup reliability
- PR #73 merged to main: `23d04adda2c199a7bb1a619013b92312bc1fc150`.
- Fixed non-atomic Bridge asset copy that could truncate last-good runtime scripts; Node startup now stops on required asset-sync failure, and process spawn errors are surfaced safely.
- Exact-head CI runs `48249852102` / `48249858769` and post-merge run `48250243890` SUCCESS: Python 265, Node 78, Android Kotlin/JVM/instrumentation-source compile PASS.
- No physical-device storage fault injection or actual Android Bridge restart was run. Other device/provider/E2E hard gates remain open.
- Phase 0 IN PROGRESS / NOT ACCEPTED. Numeric scorecards retired; Phase 1 unauthorized; APK deferred.


### 2026-12-09 — Owner directive: numeric scorecards retired and docs reconciled
- Removed the numeric audit/progress and product-readiness scorecards from README, PROJECT_MEMORY, SESSION_HANDOFF, BRANCH-GUIDE, official ROADMAP, and Phase 0 audit report. Verified those six files contain no retired score values or duplicated readiness strings.
- Added the owner directive to `AGENTS.md`: no numeric phase-progress, audit-completion, or readiness scores; report only phase acceptance state and verifiable evidence.
- Mainline source remains PR #73 merge `23d04adda2c199a7bb1a619013b92312bc1fc150`; current main tip after documentation-only updates is checked separately from the source merge.
- PR #73 post-merge CI run `48250243890` SUCCESS; Python 265, Node 78, Android Kotlin compile, JVM tests, instrumentation-source compile.
- Reviewed the physical-device instrumentation source and render validation contract. It tests direct Bridge render/FFprobe/Gallery-index/app restart/Bridge restart; it does not constitute full UI-driven provider flow or MediaStore/System Gallery acceptance.
- No physical Android device, live provider credentials/requests, or workflow-dispatch action is available in this session. No device/provider result is claimed; no APK packaged.
- Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; APK deferred. Next: execute the existing manual Android acceptance lane with an ARM64 device and configured Firebase access, then close the remaining UI/provider/MediaStore evidence gates.


### 2026-12-09 — PR #74–#78 integrated; physical/live acceptance attempted
- PR #74 setup retry / Bridge lifecycle fix merged; exact-head CI `48251106101` SUCCESS.
- PR #75 Gallery playback, confirmed deletion, MediaStore export, and expanded device acceptance instrumentation merged as `8d5dca22e46c61aedd0637cf786f8ecb29c1f734`; exact-head push/PR CI `48252560385` / `48252573781` SUCCESS.
- PR #76 live OpenRouter acceptance workflow merged; post-merge CI `48252096539` SUCCESS.
- PR #77 bootstrap health validation merged; post-merge CI `48252275866` SUCCESS.
- PR #78 authoritative OpenRouter generation ID fix merged as `0cdf14e6f444caaba49cd32bf9d40b256b89222b`; exact-head push/PR CI `48252799124` / `48252812741` SUCCESS.
- Triggered the physical-device workflow through a one-shot test branch. Run `48252981548` failed before build/device execution because repository secret `FIREBASE_SERVICE_ACCOUNT_JSON` and variable `FIREBASE_PROJECT_ID` are absent.
- Triggered live OpenRouter acceptance through a one-shot test branch. Run `48253172692` failed before API request because secret `OPENROUTER_API_KEY` is absent.
- These failures are configuration preflight failures, not source test failures. No physical-device or provider-live result is claimed.



### 2026-12-09 — credentials configured; provider live passed; Firebase IAM remains blocked

- Owner configured the GitHub Actions repository Secrets `FIREBASE_SERVICE_ACCOUNT_JSON` and `OPENROUTER_API_KEY`, plus repository Variable `FIREBASE_PROJECT_ID`. The workflows now read all three values; no secret value was exposed to source or logs.
- PR #79 merged to main as `467f3c9815f35fff9bedee5ae496a5a2739d9961`. It adds `akita` / Android 35 defaults when workflow-dispatch inputs are absent on a push-triggered QA run, rejects an empty final device target, and extends Engine Tests to run when workflow definitions change. Regression test `tests/test_android_device_workflow_defaults.py`. Exact PR CI run `48309921686` SUCCESS (Python/unit tests and Android Kotlin/JVM/instrumentation-source compile).
- Re-ran Android physical acceptance: run `48252981548`, attempt 2. Credential and project-ID preflight passed; Android SDK setup, pinned Termux ARM64 bootstrap SHA-256 verification, debug app + instrumentation APK build, Google Cloud authentication, and gcloud setup all succeeded. Firebase Test Lab then failed before device allocation at environment-catalog access with `403 Not authorized for project`. No physical device session or instrumented test ran. Run log also exposed empty `DEVICE_MODEL` / `OS_VERSION` on the push event; PR #79 fixes those workflow defaults. Remaining external blocker: grant the CI service-account principal access to the dedicated QA project and ensure the Testing API is enabled. For the Firebase-created default results bucket, Google requires `roles/editor` on the dedicated QA project; if using a customer-owned bucket instead, use Firebase Test Lab Admin plus Firebase Analytics Viewer. Never grant Editor on production.
- Live OpenRouter acceptance run `48310129918` SUCCESS on a real API request. The returned model was `liquid/lfm-3-1.7b:free`; the provider selected a later candidate from the advertised all-free fallback chain. Actual `usage.cost = 0` (reported as `generation_cost_usd: "0"`), answer non-empty, 128 total tokens (36 input, 92 output), key remained on free tier and quota/usage stayed unchanged at 0 before/after. No paid model or paid fallback was used.
- Fixed verifier bug: `limit_remaining == 0` is not a valid reason to reject an actual $0-priced `:free` request. It now attempts only models with zero catalog prompt/completion prices, verifies the actual per-response billed `usage.cost` (and only falls back to generation stats if that direct field is absent), keeps HTTP 402 as a hard failure, and never routes to a paid model. Output budget was raised to let reasoning-capable models finish. Regression tests cover zero-budget free attempts, 402 hard failure, generation-ID precedence, structured response text, direct cost evidence, and nonzero-cost rejection.
- PR #80 contains the provider verifier/tests and is awaiting exact-head Android compile CI. Live zero-cost acceptance is now proven for the configured OpenRouter key, but this does not validate every provider/model or production reliability.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Physical Android FFmpeg/FFprobe, Gallery/MediaStore, process restart, full user-driven project→AI→assets→render→Gallery E2E remain unverified until Test Lab permissions are fixed and the device suite passes. Phase 1 unauthorized. No release APK build. Numeric scorecards remain retired.


### 2026-12-09 — PR #80 merged and post-merge baseline verified

- PR #80 merged to `main` as `817cedf6f639f2dc43595d7e958c54191a9584d6`.
- Exact-head PR CI `48310683364` SUCCESS: Python syntax/unit tests and Android Kotlin/JVM/instrumentation-source compile.
- Post-merge main CI `48311122681` SUCCESS on exact merge SHA `817cedf6f639f2dc43595d7e958c54191a9584d6`: Python syntax/unit tests and Android Kotlin/JVM/instrumentation-source compile. No APK packaging.
- Live free-provider evidence remains run `48310129918`: selected model `liquid/lfm-3-1.7b:free`, actual `usage.cost = 0`, non-empty answer, 128 total tokens, free-tier usage/quota unchanged. The acceptance verifier now rejects any response model outside its verified `:free` candidate set and never falls back to paid models.
- Android Test Lab still blocked before device allocation: run `48252981548`, attempt 2 reached Firebase Test Lab but received HTTP 403 `Not authorized for project` for project `constu-b3b10`. Credentials, project ID, SDK, ARM64 bootstrap integrity, QA app/test APK build, Google Cloud auth, and gcloud setup succeeded. No physical-device instrumentation ran.
- Required owner-side Google Cloud step: grant the service-account `client_email` the Test Lab roles on the dedicated QA project and enable Testing API. The gcloud default results bucket requires `roles/editor` scoped only to a dedicated QA project; using a user-owned results bucket permits the documented narrower roles Firebase Test Lab Admin + Firebase Analytics Viewer. Never apply Editor to production.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Remaining hard gates: physical ARM64 Android bootstrap/runtime, actual on-device FFmpeg/FFprobe, complete user-driven project→AI→assets→render→Gallery/MediaStore flow, playback/delete/retry and restart/recovery. Phase 1 remains unauthorized. Release APK remains deferred; no release APK was built.

### 2026-12-09 — Physical Test Lab raw-evidence diagnosis and bootstrap path fix (PR #81)
- Firebase Test Lab run `48313945785`, attempt 3, successfully uploaded the debug app/test APKs and allocated `akita-35-en-portrait`. JUnit raw evidence for matrix `7099146439733329341` was downloaded from the existing GCS results bucket using diagnostic workflow run `48318933493` (artifact `16294230097`).
- Exact JUnit outcome: Bridge cleartext policy test PASS; bootstrap/render/FFprobe/MediaStore test, app-process restart recovery test, and Bridge-process restart/Gallery deletion test FAIL with the same bootstrap setup exception: `Segmen traversal ditolak dalam arsip bootstrap: ./etc/apt/trusted.gpg.d/thunder-coding.gpg`.
- Inspected the actual `bootstrap-aarch64.zip` bundled in the tested APK: Termux `SYMLINKS.txt` contains 1,160 symlink paths with a safe `./` prefix. `BootstrapInstaller.resolveArchiveEntryPath()` incorrectly rejected both `.` and `..`; the exact failed manifest path was a safe current-directory relative path. Therefore the three tests all stopped before FFmpeg/render/Gallery/MediaStore/restart; these subsystems were not functionally tested on that run.
- Fix and regression tests are in PR #81, branch `fix/bootstrap-zip-dot-paths-20261209`, exact head `fc2000d23386715b85b052288a077cafba505ef6`. It permits harmless `.` components while retaining rejection of all `..`, absolute/drive paths, backslashes, NULs, and canonical paths escaping the staging root. Tests include the exact Termux path and traversal variants.
- Exact-head Engine Tests run `48319834486`: SUCCESS (Python/unit, Node syntax/auth contract, Kotlin, Android JVM tests, instrumentation-source compile). No release APK packaging.
- One-shot device QA source includes the same fixed `BootstrapInstaller.kt` on branch `test/run-android-physical-acceptance-20261209`, commit `3e007563ec5f618d4fff0a5d44a51128e02f2cc1`. QA Engine Tests run `48320408430`: SUCCESS. Physical Firebase Test Lab run `48320408445` has passed credential/target validation, Java/SDK setup, bootstrap download; debug/test APK build is in progress at this checkpoint. No new device result is available yet.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; PR #81 is open pending physical-device confirmation. Do not infer FFmpeg/render/Gallery/restart acceptance until the retest actually runs and its JUnit/logcat are inspected. Phase 1 unauthorized; release APK deferred.


## Current checkpoint — 10 December 2026 (PR #82 consolidated Android bootstrap and Gallery fixes)

- Product baseline remains `main@a41af3980aa74ad95b766845d6208a2992414a18`; no product source change from this work has been merged to main.
- Consolidated PR: [#82](https://github.com/vinzhy80/Ghjs/pull/82), branch `fix/bootstrap-apt-ca-verification-20261209`, exact tested head `688915b21b03b999c40869d12cca189e50008b26`. It contains verified APT HTTPS CA configuration, safe Termux `./` manifest path support, relocation of original-Termux absolute package symlinks into the app-private prefix for both Node/Python/PIP and FFmpeg package extraction, fail-closed package installation, and Gallery parser compatibility with both the current `general: []` Bridge payload and the legacy object envelope.
- PR #81 was closed as superseded after its safe-dot path fix and regression test were confirmed present in PR #82. Its branch has not been deleted.
- Exact-head Engine Tests: runs `48397177261` and `48397187997` both SUCCESS on the exact PR #82 head. Python 276/276; Node/auth contract 78/78; Android `:app:compileDebugKotlin`, `:app:testDebugUnitTest`, and `:app:compileDebugAndroidTestKotlin` all BUILD SUCCESSFUL. A prior test-source-only failure from Kotlin interpolation was corrected and the exact head retested successfully.
- Physical evidence: run `48392269988` reached an ARM64 Android 35 device. Bootstrap/runtime, Node/Python, FFmpeg/FFprobe and Bridge render progressed to Gallery refresh; the device test found the Gallery `general` array/object parser mismatch. The app/Bridge restart tests then failed downstream because the first Gallery proof had not been persisted. The parser fix is now in PR #82.
- Physical retests `48394353849` and `48395932272` successfully built QA debug/instrumentation APKs and passed Firebase authentication/setup, but Firebase rejected matrix execution with `TEST_QUOTA_EXCEEDED`. No device-side execution occurred on those attempts. The PIP CA symlink relocation and Gallery fix are therefore source/CI validated but not yet re-accepted on a physical device.
- Latest QA-only acceptance source is on `test/run-android-physical-acceptance-aptfix-20261209@1d5b7c3fa16f76264c27254c76260a670a68a27b`. Its instrumentation adds a PIP vendored-certifi/OpenSSL CA-load check. Do not run further Test Lab attempts while quota remains exhausted.
- Live OpenRouter free smoke result `48310129918` remains valid: selected `liquid/lfm-3-1.7b:free`, actual `usage.cost=0`, nonempty response, 128 tokens, and unchanged free-tier usage/quota. This is not evidence for the full UI-driven AI→assets→render flow.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Phase 1 unauthorized. Release APK packaging remains deferred; debug APK builds are only QA inputs. Numeric readiness/progress scorecards remain retired.
- Next: when Firebase physical-device quota is available, rerun the current QA branch and inspect JUnit/logcat for PIP TLS, full Gallery/MediaStore export, playback/delete, app restart, and Bridge restart. Fix any newly exposed failures before closing Phase 0.

## Current checkpoint — 10 December 2026 (PR #82 and PR #83 integrated)

- Current product baseline: `main@cf49ce60088f1a51779977d253939fca0102af23`.
- PR #82 merged as `60deb6f9ede7f873eec10eb5934cebe5a483548e`. It integrates the Termux bootstrap safe-dot manifest path, private-prefix package-symlink/CA relocation, fail-closed package extraction, and current/legacy Gallery response compatibility. Post-merge Engine Tests run `48438322817` completed SUCCESS (Python/Node suite plus Android Kotlin, JVM and instrumentation-source compile).
- PR #83 merged as `cf49ce60088f1a51779977d253939fca0102af23`. It changes render-job persistence to write candidate snapshots before publishing in-memory status, retains a terminal failure in the live Bridge when storage is unavailable, and preserves an interrupted render during restart recovery when the recovery manifest cannot be written. Three deterministic `ENOSPC` fault-injection tests cover these cases.
- PR #83 exact-head Engine Tests: push run `48439033387` and pull-request run `48439390932` both SUCCESS on `716173fb479b601a97da6dbbcd951defb3dc2332`; Python/Node plus Kotlin compile, JVM tests, and instrumentation-source compile passed. Post-merge main Engine Tests run `48439674485` is the remaining CI check at the time of this checkpoint; do not record it as passed until completed.
- PR search returned no open PRs after PR #83 merged. No release APK was built or packaged.
- Physical-device acceptance remains open. The last post-Gallery-fix Test Lab attempts were stopped before device allocation by `TEST_QUOTA_EXCEEDED`. Do not rerun repeatedly while quota is exhausted.
- Existing device instrumentation creates a QA workspace/project and exercises bootstrap, FFmpeg/FFprobe, Bridge render, Gallery/MediaStore, playback/delete, and app/Bridge restart. It does **not** yet prove the complete user-driven flow from Chat UI prompt through live AI, script/scenes, asset sourcing, TTS, render, and persisted final output.
- The one live OpenRouter zero-cost request from run `48310129918` remains valid evidence for that provider smoke test only; it is not complete Android UI/workflow acceptance.
- Continue only Phase 0. Remaining gates: post-merge CI #83; device acceptance after Firebase quota becomes available; full UI-driven AI→scenes/assets→TTS→render→Gallery acceptance; fix any newly reproduced device/runtime failures; final regression and evidence-backed Phase 0 review. Phase 1 unauthorized; release APK packaging deferred.
- Branch cleanup remains a reconciliation task. Candidate source patches inspected so far are already represented on main; do not wholesale merge or prune divergent historical refs without reviewing unique source/test deltas. No branch deletion has been performed.

### Post-merge verification update — PR #83

- Post-merge Engine Tests run `48439674485` completed **SUCCESS** on exact merge SHA `cf49ce60088f1a51779977d253939fca0102af23`.
- Both jobs passed: Python syntax/unit + shell/Node syntax and all Node tests; Android Kotlin production compile, JVM unit tests, and instrumentation-source compile.
- Source baseline remains `main@cf49ce60088f1a51779977d253939fca0102af23`; the latest main commit may be documentation-only. No open PRs. Branch Guide and audit/roadmap checkpoints are refreshed separately.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED because the Android physical-device retest after PR #82 and the user-driven full production flow are still unverified. This successful CI does not close those gates.


## Continuation checkpoint — 10 December 2026 (PR #84 merged; AUD-149 integrated)

- Product source baseline: `main@3eb51fc600014ccd663871d01c16d4b82d943f29`. This exact merge SHA contains PR #84. Documentation commits after that SHA update README, Branch Guide, and Project Memory only; source baseline remains this commit.
- PR #84, title `fix(cli): fail closed on channel and memory persistence errors`, merged as `3eb51fc600014ccd663871d01c16d4b82d943f29`. It closes AUD-149 at source/CI level: Bridge Channel DNA, Living Patterns, global/project Memory use strict no-follow JSON reads and atomic durable writes; the CLI rejects corrupted/symlinked persistence data and checks write success before UI sync. Global Memory now uses the same `ContentStudio/.cache/user_preferences.json` path in CLI and Bridge.
- PR #84 exact tested head: `6875bbf871cc58a70d1bb717a0a313c88f540ce9`. Exact-head push run `48441781072` and PR run `48441790946`: SUCCESS. Python `285/285`; Node/Bridge `89/89`; Android `:app:compileDebugKotlin`, `:app:testDebugUnitTest`, and `:app:compileDebugAndroidTestKotlin` all passed.
- Post-merge Engine Tests run `48442216146` completed SUCCESS on exact merge SHA `3eb51fc600014ccd663871d01c16d4b82d943f29`. Python `285/285`, Node `89/89`, Android Kotlin production compile, JVM unit tests, and instrumentation-source compile passed.
- Previous verified fixes retained in baseline: PR #82 (`60deb6f9ede7f873eec10eb5934cebe5a483548e), bootstrap/CA/private-prefix symlinks/Gallery response contract; PR #83 (`cf49ce60088f1a51779977d253939fca0102af23`, render manifest persistence/recovery on storage failure). Their post-merge Engine Tests runs `48438322817` and `48439674485` both SUCCESS.
- Audit evidence: Section 141 appended to `phase-0/audit-progress`, commit `2a11be737f38df654534905efcd5d4a24e79e056`. README, Branch Guide, and Project Memory refreshed on main to reflect the merged baseline. No branch was deleted.
- Open PR search after PR #84 merge returned 0 open PRs. No release APK was built or packaged.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Device-side acceptance after PR #82 remains unverified: Test Lab runs `48394353849` and `48395932272` were rejected before device allocation with `TEST_QUOTA_EXCEEDED`. Do not claim PIP CA, Gallery/MediaStore, playback/delete, or restart passed after the fixes without a new JUnit/logcat result.
- Existing device instrumentation still uses a QA fixture and direct Bridge render; it does not prove the user-driven Chat UI → live free provider → script/scenes/assets → TTS/audio → render → Gallery workflow. The zero-cost OpenRouter run `48310129918` is a single provider smoke test only.
- Next: add deterministic instrumentation for a real Home → Chat UI send through ChatController, Bridge and the custom OpenAI-compatible provider adapter using an isolated loopback mock server (no paid API, no real credential, no release APK). Keep that deterministic UI-path proof separate from live zero-cost provider and physical-device acceptance. Then rerun physical acceptance when Test Lab quota or a real ARM64 device is available; inspect all raw artifacts before closing Phase 0.
- Phase 1 remains unauthorized. Release APK packaging remains deferred. Numeric progress/readiness metrics remain retired.


## Continuation checkpoint — 10 December 2026 (PR #85 merged; PR #86 test-isolation follow-up)

- Product source baseline: `main@fdf42fd38b2fdc7a0d4de143983613d34c476726`. PR #82–#85 are merged. Documentation commits after this source SHA update README, Branch Guide, Project Memory, and audit evidence only.
- PR #85 / AUD-150 merged as `fdf42fd38b2fdc7a0d4de143983613d34c476726`. It adds a real Compose instrumentation path from Home prompt composer through Chat UI, ChatController, Bridge, and Python engine using a loopback OpenAI-compatible SSE server. Auto fallback is disabled, a dummy local-only key is used, and no external provider or paid request is made. The test verifies the Home prompt reached the provider adapter, assistant response streamed into Chat UI, and Bridge reload contains both persisted user and assistant messages.
- PR #85 exact-head PR Engine Tests run `48446744629` and post-merge main run `48447135519`: SUCCESS. Python syntax/unit and Android production Kotlin compile, JVM unit tests, and instrumentation-source compile passed. PR #86 exact-head and post-merge runs `48447268158` / `48447928987` also passed. These runs compile the instrumentation test but do not execute it on an Android device.
- PR #86 is the follow-up test-isolation hardening: preserve previous active workspace and previous chat session, verify Home creates a distinct QA session, delete only the QA session, and restore prior selection. Branch `fix/chat-ui-qa-state-restore-20261210`, head `91ba98e0d8c80cef4f5596ae4ffa4d0baac8f5ed`; PR #86 is open/draft. Exact-head Python checks passed; Android compile was still in progress at this checkpoint.
- PR #82–#84 retained: bootstrap/CA/private-prefix/Gallery fixes; render manifest persistence/recovery; strict no-follow + atomic Channel/Pattern/Memory persistence. Their exact post-merge Engine Tests remain green.
- Open PR inventory: PR #86 only. No branch has been mass-deleted. No release APK packaging was performed.
- Physical Android acceptance remains unverified. Firebase Test Lab attempts `48394353849` and `48395932272` failed before device allocation with `TEST_QUOTA_EXCEEDED`. Do not claim updated bootstrap PIP CA, Gallery/MediaStore, playback/delete, app/Bridge restart, or new Chat UI instrumentation passed on a device until a new ARM64 run yields JUnit/logcat evidence.
- The local mock test is a deterministic UI/Bridge/engine contract test, not a substitute for live zero-cost provider acceptance. The complete production flow prompt → script/scenes → assets → TTS/audio → FFmpeg render → FFprobe → Gallery remains OPEN.
- One OpenRouter free request `48310129918` proves a single zero-cost provider transaction only; it does not prove the entire product flow.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; APK release deferred; numeric progress/readiness scores retired.
- Next: finish PR #86 CI and merge; execute the full instrumentation suite on ARM64 when Firebase Test Lab quota or a local QA device is available; separately execute a live free-provider request and the full content-to-video workflow; inspect raw artifacts before acceptance.



## Continuation checkpoint — 10 December 2026 (PR #82–#86 merged)

- Product source baseline: `main@7ddcc126ecb65c751bbf6c8d7d08733cab521426`. PR #82–#86 are merged; repository open-PR search returned 0. Documentation commits after this source SHA update README, Branch Guide, Project Memory, and audit evidence only.
- PR #82 (`60deb6f9ede7f873eec10eb5934cebe5a483548e)): bootstrap Termux/CA/private-prefix symlink/Gallery hardening; post-merge Engine Tests `48438322817` SUCCESS.
- PR #83 (`cf49ce60088f1a51779977d253939fca0102af23`): render manifest persistence and recovery; exact-head runs `48439033387` / `48439390932`, post-merge `48439674485` SUCCESS.
- PR #84 / AUD-149 (`3eb51fc600014ccd663871d01c16d4b82d943f29`): strict no-follow reads and atomic durable writes for Channel DNA, Living Patterns, and global/project Memory; exact-head runs `48441781072` / `48441790946`, post-merge `48442216146` SUCCESS.
- PR #85 / AUD-150 (`fdf42fd38b2fdc7a0d4de143983613d34c476726`): adds Compose instrumentation from Home prompt composer through Chat UI, ChatController, Bridge, and Python engine using a loopback OpenAI-compatible SSE server. Provider fallback is disabled; no real key or external request; test verifies streamed response and reloaded persisted user/assistant messages. Exact-head run `48446744629` and post-merge run `48447135519` SUCCESS.
- PR #86 (`7ddcc126ecb65c751bbf6c8d7d08733cab521426`): preserves pre-existing active workspace/session, asserts Home creates a new QA session, deletes only the QA session, and restores prior selection. Exact-head PR run `48447268158` and post-merge run `48447928987`: SUCCESS. Push run `48447246978` separately failed due Maven Central HTTP 429 during dependency resolution; exact-head PR and post-merge checks passed.
- No release APK was built or packaged. Engine Tests compile instrumentation source but do not execute the Chat UI test on a physical Android device.
- Physical Android acceptance remains unverified. Firebase Test Lab attempts `48394353849` and `48395932272` were rejected before device allocation with `TEST_QUOTA_EXCEEDED`. Do not claim updated bootstrap PIP CA, Gallery/MediaStore, playback/delete, app/Bridge restart, or Chat UI instrumentation passed on a device without a new ARM64 JUnit/logcat artifact.
- The loopback mock test is deterministic UI/Bridge/engine evidence only; it does not replace a live zero-cost provider request. The complete production flow prompt → script/scenes → assets → TTS/audio → FFmpeg render → FFprobe → Gallery remains OPEN.
- One OpenRouter free request `48310129918` proves a single zero-cost provider transaction only; it does not prove the full product flow.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; APK release deferred; numeric progress/readiness scores retired.
- Next: verify post-merge run `48447928987` reaches terminal SUCCESS; run the full instrumentation suite on ARM64 when Test Lab quota or a local QA device is available; separately execute live free-provider and full content-to-video acceptance; inspect raw artifacts before closing Phase 0.



## Continuation checkpoint — 10 December 2026 (PR #82–#87 merged)

- Product source baseline: `main@654b7eda6fba0c82d6c428f8dc7dc414f53b4ec7`. PR #82–#87 are merged; no open PR was found. Documentation commits after this source SHA update README, Branch Guide, Project Memory, and audit evidence only.
- PR #82 (`60deb6f9ede7f873eec10eb5934cebe5a483548e)): bootstrap Termux/CA/private-prefix symlink/Gallery hardening; post-merge Engine Tests `48438322817` SUCCESS.
- PR #83 (`cf49ce60088f1a51779977d253939fca0102af23`): render manifest persistence and recovery; exact-head runs `48439033387` / `48439390932`, post-merge `48439674485` SUCCESS.
- PR #84 / AUD-149 (`3eb51fc600014ccd663871d01c16d4b82d943f29`): strict no-follow reads and atomic durable writes for Channel DNA, Living Patterns, and global/project Memory; exact-head runs `48441781072` / `48441790946`, post-merge `48442216146` SUCCESS.
- PR #85 / AUD-150 (`fdf42fd38b2fdc7a0d4de143983613d34c476726`): Compose instrumentation from Home prompt through Chat UI, ChatController, Bridge, and engine using a loopback OpenAI-compatible SSE server. Provider fallback disabled; no real key or external request; test verifies streamed response and persisted user/assistant history. Exact-head run `48446744629`, post-merge `48447135519` SUCCESS.
- PR #86 (`7ddcc126ecb65c751bbf6c8d7d08733cab521426`): preserves pre-existing active workspace/session, asserts Home creates a new QA session, deletes only the QA session, and restores prior selection. Exact-head run `48447268158`, post-merge `48447928987` SUCCESS.
- PR #87 / AUD-151 (`654b7eda6fba0c82d6c428f8dc7dc414f53b4ec7`): adds separate ARM64 instrumentation for free Edge neural TTS → MP3 FFprobe → real Bridge/FFmpeg render with local visual → non-silent audio verification via `volumedetect` → Gallery indexing. Exact-head Engine Tests run `48448948955` and post-merge run `48449296374`: SUCCESS (Python/unit, Kotlin production compile, JVM tests, instrumentation-source compile).
- CI runs compile instrumentation source; they do not execute the Chat UI or TTS test on a physical Android device. No release APK was built or packaged.
- Edge TTS has no paid provider API key, but requires network and installs `edge-tts` through pip if absent; it is not offline and depends on an external service.
- Physical Android acceptance remains unverified. Firebase Test Lab attempts `48394353849` and `48395932272` were rejected before device allocation with `TEST_QUOTA_EXCEEDED`. Do not claim updated bootstrap PIP CA, Chat UI, neural TTS, FFmpeg muxing, Gallery/MediaStore, playback/delete, or app/Bridge restart passed on a device without a new ARM64 JUnit/logcat artifact.
- The loopback mock test is deterministic UI/Bridge/engine evidence only; it does not replace a live zero-cost AI provider request. The TTS test uses a local visual fixture and does not prove AI script/scenes/assets generation. The complete production flow prompt → script/scenes → assets → TTS → FFmpeg render → FFprobe → Gallery remains OPEN.
- One OpenRouter free request `48310129918` proves a single zero-cost provider transaction only; it does not prove the full product flow.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; APK release deferred; numeric progress/readiness scores retired.
- Next: verify post-merge run `48449296374` reaches terminal SUCCESS; execute the full instrumentation suite on ARM64 when Test Lab quota or a local QA device is available; separately execute live free-provider and full script/scenes/assets/TTS/render/Gallery acceptance; inspect raw artifacts before acceptance.



## Continuation checkpoint — 10 December 2026 (PR #82–#88 merged)

- Product source baseline: `main@7e30be117aa277507a2a000bdf20fdb959d42351`. PR #82–#88 are merged; no open PR was found. Documentation commits after this source SHA update README, Branch Guide, Project Memory, and audit evidence only.
- PR #82 (`60deb6f9ede7f873eec10eb5934cebe5a483548e`): bootstrap Termux/CA/private-prefix symlink/Gallery hardening; post-merge Engine Tests `48438322817` SUCCESS.
- PR #83 (`cf49ce60088f1a51779977d253939fca0102af23`): render manifest persistence and recovery; exact-head runs `48439033387` / `48439390932`, post-merge `48439674485` SUCCESS.
- PR #84 / AUD-149 (`3eb51fc600014ccd663871d01c16d4b82d943f29`): strict no-follow reads and atomic durable writes for Channel DNA, Living Patterns, and global/project Memory; exact-head runs `48441781072` / `48441790946`, post-merge `48442216146` SUCCESS.
- PR #85 / AUD-150 (`fdf42fd38b2fdc7a0d4de143983613d34c476726`): Compose instrumentation from Home prompt through Chat UI, ChatController, Bridge, and engine using a loopback OpenAI-compatible SSE server. Provider fallback disabled; no real key or external request; test verifies streamed response and persisted user/assistant history. Exact-head run `48446744629`, post-merge `48447135519` SUCCESS.
- PR #86 (`7ddcc126ecb65c751bbf6c8d7d08733cab521426`): preserves pre-existing active workspace/session, asserts Home creates a new QA session, deletes only the QA session, and restores prior selection. Exact-head run `48447268158`, post-merge `48447928987` SUCCESS.
- PR #87 / AUD-151 (`654b7eda6fba0c82d6c428f8dc7dc414f53b4ec7`): separate ARM64 instrumentation for free Edge neural TTS → MP3 FFprobe → real Bridge/FFmpeg render with local visual → non-silent audio verification via `volumedetect` → Gallery indexing. Exact-head run `48448948955`, post-merge `48449296374` SUCCESS.
- PR #88 / AUD-152 (`7e30be117aa277507a2a000bdf20fdb959d42351`): pins Edge TTS to `7.4.2`, verifies installed distribution version, and returns HTTP 503 before spawn if installation/version check fails. Exact-head push runs `48449912214` / `48449894983` and post-merge run `48450347383`: SUCCESS; Python 285/285, Node 91/91, Android production Kotlin compile, JVM tests, instrumentation-source compile passed.
- CI runs compile instrumentation source; they do not execute Chat UI/TTS tests on a physical Android device. No release APK was built or packaged.
- Edge TTS is an online third-party client for Microsoft Edge neural voices. No paid API key is required, but it needs network access and is not offline TTS.
- Physical Android acceptance remains unverified. Firebase Test Lab attempts `48394353849` and `48395932272` were rejected before device allocation with `TEST_QUOTA_EXCEEDED`. Do not claim updated bootstrap PIP CA, Chat UI, neural TTS, FFmpeg muxing, Gallery/MediaStore, playback/delete, or app/Bridge restart passed on a device without a new ARM64 JUnit/logcat artifact.
- The loopback mock test is deterministic UI/Bridge/engine evidence only; it does not replace a live zero-cost AI provider request. The TTS test uses a local visual fixture and does not prove AI script/scenes/assets generation. The complete production flow prompt → script/scenes → assets → TTS → FFmpeg render → FFprobe → Gallery remains OPEN.
- One OpenRouter free request `48310129918` proves a single zero-cost provider transaction only; it does not prove the full product flow.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; APK release deferred; numeric progress/readiness scores retired.
- Next: verify post-merge run `48450347383` reaches terminal SUCCESS; execute the full instrumentation suite on ARM64 when Test Lab quota or a local QA device is available; separately execute live free-provider and full script/scenes/assets/TTS/render/Gallery acceptance; inspect raw artifacts before acceptance.



## Continuation checkpoint — 10 December 2026 (PR #82–#89 merged)

- Product source baseline: `main@35804bc4236236661de77fddc7106bd82edc3aab`. PR #82–#89 are merged; no open PR was found. Documentation commits after this source SHA update README, Branch Guide, Project Memory, and audit evidence only.
- PR #82 (`60deb6f9ede7f873eec10eb5934cebe5a483548e`): bootstrap Termux/CA/private-prefix symlink/Gallery hardening; post-merge Engine Tests `48438322817` SUCCESS.
- PR #83 (`cf49ce60088f1a51779977d253939fca0102af23`): render manifest persistence and recovery; exact-head runs `48439033387` / `48439390932`, post-merge `48439674485` SUCCESS.
- PR #84 / AUD-149 (`3eb51fc600014ccd663871d01c16d4b82d943f29`): strict no-follow reads and atomic durable writes for Channel DNA, Living Patterns, and global/project Memory; exact-head runs `48441781072` / `48441790946`, post-merge `48442216146` SUCCESS.
- PR #85 / AUD-150 (`fdf42fd38b2fdc7a0d4de143983613d34c476726`): Compose instrumentation from Home prompt through Chat UI, ChatController, Bridge, and engine using a loopback OpenAI-compatible SSE server. Provider fallback disabled; no real key or external request; test verifies streamed response and persisted user/assistant history. Exact-head run `48446744629`, post-merge `48447135519` SUCCESS.
- PR #86 (`7ddcc126ecb65c751bbf6c8d7d08733cab521426`): preserves pre-existing active workspace/session, asserts Home creates a new QA session, deletes only the QA session, and restores prior selection. Exact-head run `48447268158`, post-merge `48447928987` SUCCESS.
- PR #87 / AUD-151 (`654b7eda6fba0c82d6c428f8dc7dc414f53b4ec7`): separate ARM64 instrumentation for free Edge neural TTS → MP3 FFprobe → real Bridge/FFmpeg render with local visual → non-silent audio verification via `volumedetect` → Gallery indexing. Exact-head run `48448948955`, post-merge `48449296374` SUCCESS.
- PR #88 / AUD-152 (`7e30be117aa277507a2a000bdf20fdb959d42351`): pins Edge TTS to `7.4.2`, verifies installed distribution version, and returns HTTP 503 before spawn if installation/version check fails. Exact-head runs `48449912214` / `48449894983`, post-merge `48450347383` SUCCESS.
- PR #89 / AUD-153 (`35804bc4236236661de77fddc7106bd82edc3aab`): extends Chat UI local-provider instrumentation with three Master CLI tool calls (project create, script set, split-scenes), then verifies tool results, persisted script, project stage/aspect ratio, three scene narrations, and Bridge session. Exact-head PR run `48451206333` and push run `48451147979`: SUCCESS. Post-merge run `48451567941`: SUCCESS for Python 285/285, Node/Bridge 91/91, Android Kotlin production compile, JVM tests, and instrumentation-source compile.
- CI runs compile instrumentation source; they do not execute Chat UI/TTS tests on a physical Android device. No release APK was built or packaged.
- Edge TTS is an online third-party client for Microsoft Edge neural voices. No paid API key is required, but it needs network access and is not offline TTS.
- Physical Android acceptance remains unverified. Firebase Test Lab attempts `48394353849` and `48395932272` were rejected before device allocation with `TEST_QUOTA_EXCEEDED`. Do not claim updated bootstrap PIP CA, Chat UI tool execution, neural TTS, FFmpeg muxing, Gallery/MediaStore, playback/delete, or app/Bridge restart passed on a device without a new ARM64 JUnit/logcat artifact.
- The loopback mock test is deterministic UI/Bridge/engine/CLI evidence only; it does not replace a live zero-cost AI provider request. The TTS test uses a local visual fixture and does not prove stock asset search/download. The complete production flow prompt → script/scenes → asset search/download/assignment → TTS → FFmpeg render → FFprobe → Gallery remains OPEN.
- One OpenRouter free request `48310129918` proves a single zero-cost provider transaction only; it does not prove the full product flow.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; APK release deferred; numeric progress/readiness scores retired.
- Next: verify post-merge run `48451567941` reaches terminal SUCCESS; execute the full instrumentation suite on ARM64 when Test Lab quota or a local QA device is available; separately execute live free-provider and stock asset → scene assignment → TTS → render/Gallery acceptance; inspect raw artifacts before acceptance.



## Checkpoint — 10 December 2026 (PR #90; crash-resilient continuation)

- Product baseline at branch creation: `main@ce067d4e411948d68f4706f663eed83d253958a3`. Active work branch: `test/phase0-live-provider-ui-acceptance-20261210`. Latest verified branch checkpoint before this handoff update: `69bb22092d486a35b496bc4e5316ff6abb30ea14`.
- PR #90: https://github.com/vinzhy80/Ghjs/pull/90 — open, not merged. Scope: connect the live zero-cost provider preflight to a physical Android instrumentation test that drives Home Chat UI → real OpenRouter free model → Master CLI project creation/script save/three-scene split → streamed response → persisted Bridge session.
- Added `OpenRouterFreeChatUiAcceptanceTest.kt`. The test selects the exact model returned by the live preflight, disables external fallback, sends the prompt via the Home UI, verifies project metadata/script/scene output and persisted chat history, and restores provider settings plus removes QA workspace/session afterward.
- Updated `verify_openrouter_free_live.py` to select only models with explicit catalog evidence of both zero prompt/completion prices and `tools` capability. Added regression coverage for missing/unsupported capability, paid model rejection, nonzero actual cost, and provider HTTP 402 behavior.
- Updated `.github/workflows/android-device-acceptance.yml` so it validates Firebase and OpenRouter credentials, runs live zero-cost verification before Firebase Test Lab, and passes the exact verified free model plus credential to instrumentation. Added a deterministic workflow contract test.
- Exact-head CI on `69bb22092d486a35b496bc4e5316ff6abb30ea14`: push run [48453131342](https://github.com/vinzhy80/Ghjs/actions/runs/48453131342) **SUCCESS** and pull-request run [48453139381](https://github.com/vinzhy80/Ghjs/actions/runs/48453139381) **SUCCESS**. Both Python/Node regression and Android Kotlin/JVM/instrumentation-source compilation jobs completed successfully. This is source/CI evidence only; no device execution occurred in these runs.
- Prior independent live OpenRouter proof: [run 48310129918](https://github.com/vinzhy80/Ghjs/actions/runs/48310129918) returned non-empty output at actual cost USD 0, selected a `:free` model, and used an alternative from the supplied free fallback chain. It was a provider API check, not a Chat UI test. The new tool-capability filter must be exercised again by the integrated Android workflow before claiming current provider acceptance.
- Physical Android test remains NOT RUN / NOT ACCEPTED. Last recorded Firebase failure was `TEST_QUOTA_EXCEEDED` before device allocation. Therefore no current evidence yet for ARM64 bootstrap execution, Android FFmpeg/FFprobe, full video production, MediaStore/Gallery playback, app/Bridge restart, or live provider UI execution.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Phase 1 remains unauthorized. Release APK packaging remains deferred.
- Communication/resumption rule requested by the owner: provide a visible update before and after every meaningful batch; record durable checkpoints in this file during the work, not only at session end. On any resumed session, verify this checkpoint against current GitHub state before continuing.
- Next executable action: inspect whether the exact-head CI remains green on the latest documentation-updated PR head; then resolve/execute the physical ARM64 acceptance lane using Firebase when quota permits. If Firebase is still unavailable, use an actual local ARM64 Android device if one is connected; never treat CI compilation or Test Lab quota refusal as a device test result.


## 10 December 2026 — Cloud Android Emulator acceptance lane (PR #90)

- Branch checkpoint before this handoff append: `0895cccd982b02652f097f6e25c57ae73132b0fd`; PR #90 remains open and unmerged.
- Added `.github/workflows/android-emulator-acceptance.yml`: pull-request and manual workflow for Android API 35 / x86_64 cloud emulator. It downloads the pinned x86_64 Termux bootstrap through the repository checksum-verifying script, builds test-only debug/instrumentation APKs, and runs the shared Android instrumentation suite without Firebase Test Lab.
- Added an opt-in Gradle property `contentStudioEnableX86_64EmulatorAbi`. Default builds retain `arm64-v8a` only; x86_64 is included only when the emulator workflow explicitly sets the property. No release APK was produced.
- Updated `DeviceAcceptanceTest` to validate the expected Termux architecture supplied through instrumentation arguments. Emulator run expects `x86_64`; Firebase physical-device workflow now explicitly passes `aarch64`. This keeps the physical lane's ARM64 requirement intact.
- Added deterministic Python tests for the emulator workflow, optional live-provider gate, ABI isolation, and architecture assertion. Corrected one overly broad string assertion after the first pre-fix run.
- Exact current-head Engine Tests run `48455560708`: Python syntax/unit + Node/Bridge checks SUCCESS; Kotlin/JVM/instrumentation-source job was still IN PROGRESS at this checkpoint.
- Exact current-head Android Emulator Acceptance run `48455560743`: Java/Python setup, Android SDK install, and x86_64 bootstrap download/checksum SUCCESS; emulator-only APK build was IN PROGRESS. No Android emulator instrumentation result was available yet. Earlier run `48455520521` was automatically cancelled when the branch advanced; it is not a test failure.
- The live OpenRouter Chat UI test is an explicit manual opt-in in the emulator workflow to avoid consuming free-provider quota on every PR. Standard PR automation excludes only that external-provider test while running deterministic Chat UI/CLI, Android runtime, FFmpeg/render, Gallery, TTS, and restart instrumentation.
- Emulator x86_64 results are supplemental. Physical POCO F3 / ARM64 runtime acceptance remains OPEN and cannot be inferred from emulator or compile evidence.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Phase 1 remains unauthorized. Release APK packaging remains deferred.
- Next action: inspect the exact-head Kotlin and emulator build results; execute and repair the emulator instrumentation failures, then use the manual live-provider gate where appropriate. Keep physical ARM64 acceptance separate.


### 10 December 2026 — Emulator lane CI correction and compile verification

- Updated the emulator-runner script to invoke the Gradle wrapper at `./android/gradlew` from repository root. Added a static regression assertion that both instrumentation invocations use this path. Commits: workflow fix `a46a11faa2a9f840ca04538caf196332222925e2`; test guard `4520578bee7c1a072afa2d6ee8d0320589a8c57e`.
- Exact current code head `4520578bee7c1a072afa2d6ee8d0320589a8c57e`; PR #90 remains open/unmerged and mergeable at the last metadata check.
- Exact-head Engine Tests PR run `48455820507`: **SUCCESS**. Python syntax/unit tests and Node/Bridge checks passed; Android Kotlin production compile, JVM unit tests, and instrumentation-source compile also passed. No release APK packaging.
- Exact-head Android Emulator Acceptance run `48455820449`: Android SDK setup and x86_64 Termux bootstrap checksum verification **SUCCESS**; emulator-only debug/instrumentation APK assembly remained **IN PROGRESS** at this checkpoint. The emulator itself had not started the instrumentation suite yet, so no emulator runtime result is claimed.
- Earlier run `48455560743` was cancelled automatically when the branch advanced during APK assembly; it is not a test failure and did not execute instrumentation.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Emulator evidence will not substitute for physical POCO F3 ARM64 acceptance. Phase 1 remains unauthorized; release APK packaging remains deferred.
- Next: inspect completion of run `48455820449`; repair any build/bootstrap/instrumentation failure with a focused regression, and preserve the physical-device ARM64 gate separately.


### 10 December 2026 — PR #90 exact-head emulator evidence verified

- Current PR #90 head at verification: `f550aee87085e88977e58f5dc801c4cab9edee37`; base: `main@ce067d4e411948d68f4706f663eed83d253958a3`; PR remains OPEN, UNMERGED, and GitHub reports it mergeable. PR: https://github.com/vinzhy80/Ghjs/pull/90.
- Exact-head Engine Tests pull-request run `48490273070` and push run `48490266101`: SUCCESS. Python/unit, Node/Bridge, Kotlin production/JVM and instrumentation-source compile jobs completed successfully.
- Exact-head Android Emulator Acceptance run `48490273106`: SUCCESS on Android API 35 x86_64 emulator. Build, bootstrap checksum verification, and instrumentation completed. JUnit artifact `16375176797` contains 7 test cases, 0 failures, 0 errors, 0 skipped; all seven are individually PASSED: local-provider Chat UI/session persistence; cleartext policy; bootstrap + FFmpeg/FFprobe render + Gallery publish; Gallery/file persistence after app restart; Bridge restart recovery; Edge neural TTS muxed into FFmpeg render and Gallery; yt-dlp + stock scraper asset/Gallery acceptance.
- Emulator artifact records ABI `x86_64` and SDK 35. The standard PR lane skipped the optional live OpenRouter preflight; `OpenRouterFreeChatUiAcceptanceTest` did not execute. Local-provider Chat UI is deterministic mock-provider evidence, not external AI-provider evidence.
- Media acquisition test passed on emulator; do not overstate it as a successful YouTube media-file download. Current coverage performs yt-dlp update/version and YouTube metadata/extractor search, downloads a controlled W3C sample media URL, and validates stock-scraper acquisition/Gallery visibility.
- Physical ARM64 acceptance remains NOT RUN on this exact PR head. Historical Test Lab attempts `48394353849` and `48395932272` were rejected before device allocation with `TEST_QUOTA_EXCEEDED`; these are quota blockers, not product test failures. Physical workflow is manual (`workflow_dispatch`) and requires repository secret `FIREBASE_SERVICE_ACCOUNT_JSON`, repository variable `FIREBASE_PROJECT_ID`, and secret `OPENROUTER_API_KEY`. It verifies a real zero-priced `:free` model with tool support before running physical Android instrumentation.
- PR #90's own acceptance boundary requires a physical ARM64 Firebase Test Lab run and JUnit/log proof of live Chat UI + tool execution. Do not merge or mark PR #90 accepted while that boundary remains unproven, even though all current exact-head automated checks are green.
- No release APK built. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 remains unauthorized.
- Next action: start the manual **Android Physical Device Acceptance** workflow on PR #90's branch (default device `akita`, Android `35`) once required repository configuration is present and Test Lab quota permits allocation. Inspect JUnit/logcat, repair genuine failures, then rerun exact-head CI after source changes. GitHub connector here does not expose workflow dispatch; start that workflow from the Actions UI. No claim of physical ARM64 or live OpenRouter Chat UI success until its artifact proves it.


### 10 December 2026 — PR #90 native-crash guard and egress relay lifecycle hardening

- PR #90 remains OPEN / UNMERGED. Base is current `main@ce067d4e411948d68f4706f663eed83d253958a3`; the branch is `test/phase0-live-provider-ui-acceptance-20261210`. Exact head before this documentation checkpoint: `2c7e2264c165b6cc798d3ac7e09482b091027056`. PR: https://github.com/vinzhy80/Ghjs/pull/90.
- Investigated the prior x86_64 emulator artifact `16375176797` from run `48490273106`: the media-acquisition path encountered a YouTube bot challenge and also emitted native Scudo allocator corruption / SIGABRT in the Python/yt-dlp process. The old instrumentation test incorrectly treated the bot-challenge text as a recoverable upstream restriction without rejecting the native process abort. The earlier 7/7 test PASS therefore does not prove this crash-free path.
- Added Kotlin helper `YtDlpSearchOutcome.kt` and JVM tests `YtDlpSearchOutcomeTest.kt`: only a normal upstream bot-challenge diagnostic is considered unverified environment restriction; signal-style exit codes and native allocator/fatal-signal markers are hard failures. The helper handles the media-fetcher's source-error wrapper, which may return an empty JSON array with process exit code 0 while still writing the upstream challenge to captured stderr.
- Updated `MediaAcquisitionAcceptanceTest.kt` to use the strict classifier and include exit/output details when failing. YouTube search/media-file extraction must not be reported as passed when blocked. The controlled W3C sample download remains separate from YouTube video-file download and must not be described as proof of a YouTube media download.
- Hardened `engine/egress_proxy.py`: handler threads are non-daemon and joined on close; active client/upstream sockets are tracked and closed; relay loops poll a shutdown event and stop promptly after context exit. Added `tests/test_egress_proxy_lifecycle.py` to test socket closure and idle CONNECT relay termination.
- Python validation: Engine Tests run `48498960734` (exact predecessor head `331e8d7fdc3f6f51c5b324f6ab54d7c538aa0b25`) SUCCESS; deterministic test suite reported **298 tests OK**, including actual idle CONNECT relay shutdown and registered-socket closure tests. An earlier iteration of the newly added relay integration test failed due to incorrect CRLF escaping in the test harness; corrected in commit `331e8d7fdc3f6f51c5b324f6ab54d7c538aa0b25`, after which the 298-test suite passed.
- Exact PR-head Engine Tests run `48499277604` for `2c7e2264c165b6cc798d3ac7e09482b091027056`: SUCCESS. Python syntax/unit job and Android Kotlin/JVM/instrumentation-source job both SUCCESS. Kotlin compile lane ran production Kotlin compile, JVM unit tests and Android instrumentation-source compilation; no release APK packaging.
- Exact PR-head Android Emulator Acceptance run `48499277608`: at checkpoint time still IN PROGRESS in `Run instrumentation suite on Android Emulator`; Android SDK setup, x86_64 runtime bootstrap verification and emulator-only debug/instrumentation APK assembly succeeded. The optional live OpenRouter preflight was SKIPPED by normal PR trigger. No terminal result, JUnit/logcat artifact, or crash-free rerun is claimed at this checkpoint.
- Physical ARM64 acceptance and live OpenRouter Chat UI/tool invocation remain NOT RUN. The manual workflow `.github/workflows/android-device-acceptance.yml` requires repository secret `FIREBASE_SERVICE_ACCOUNT_JSON`, secret `OPENROUTER_API_KEY`, and repository variable `FIREBASE_PROJECT_ID`; default device `akita`, Android `35`. Earlier Test Lab attempts `48394353849` and `48395932272` were rejected before device allocation with `TEST_QUOTA_EXCEEDED`. The available GitHub connector does not expose `workflow_dispatch`; owner must launch it from GitHub Actions UI after verifying configuration and quota. Never paste secret values into chat.
- PR #90's declared acceptance boundary still requires a successful physical ARM64 Test Lab run and JUnit/log proof that live free-provider Chat UI invokes tools. Do not merge or mark this PR accepted until that evidence is recorded. The PR itself does not establish the complete stock asset → scene assignment → TTS → FFmpeg render → Gallery user workflow or full Phase 0 completion.
- No release APK built. Phase 0 remains IN PROGRESS / NOT ACCEPTED. Phase 1 remains unauthorized.
- Next actions: (1) retrieve terminal result and JUnit/logcat from emulator run `48499277608`; investigate any repeat Scudo/native crash instead of skipping it; (2) run Android Physical Device Acceptance on this branch using the configured secrets/variable and Firebase capacity; (3) verify JUnit evidence for ARM64 live Chat UI + Master CLI tool round-trip; then rerun exact-head checks and close PR only if its explicit acceptance boundary passes.


### 10 December 2026 — PR #90 exact-head emulator proof: TLS import isolation verified, native crash absent

- Current source tested: `f560e731398c0c144b621e282ad264c9f5610e67`; PR #90 remains OPEN and UNMERGED on branch `test/phase0-live-provider-ui-acceptance-20261210`, base `main@ce067d4e411948d68f4706f663eed83d253958a3`. PR: https://github.com/vinzhy80/Ghjs/pull/90.
- Engine Tests PR run `48501849221`: SUCCESS. Python syntax/unit suite: **299 tests OK**; Android production Kotlin compile, JVM tests and instrumentation-source compile: SUCCESS. Push-side Engine Tests run `48501839409`: SUCCESS.
- Android Emulator Acceptance run `48501849008`: SUCCESS on API 35 x86_64 emulator. Artifact `16380917483` (`android-emulator-acceptance-evidence`) contains JUnit and full logcat. JUnit suite: **7 tests, 0 failures, 0 errors, 0 skipped**, duration 234.867s. Included: local-provider Chat UI/session persistence; cleartext policy; bootstrap + FFmpeg/FFprobe render + Gallery publish; file/Gallery persistence after app restart; Bridge restart recovery; Edge neural TTS mux/render/Gallery; and media-acquisition acceptance.
- Media-acquisition Android evidence: logcat explicitly records `SSL_MODULE_LOADED=False` and `ENGINE_FETCH_MODULE_LOADED=False` before yt-dlp search. The YouTube extractor search received a bot challenge from public CI egress and is expressly recorded as `[NOT-VERIFIED]`; do not claim YouTube search/extraction passed. The test then exercised yt-dlp download of the controlled W3C Sintel sample URL (not a YouTube media URL), FFprobe QA, copy into isolated project assets + media library, Wikimedia stock search/download, and Gallery indexing. The JUnit test passed this bounded acceptance path.
- Full logcat was scanned: no `Scudo ERROR`, `corrupted chunk header`, `SIGABRT`, `SIGSEGV`, or fatal-signal marker. This is runtime evidence that the earlier libcrypto finalizer crash was not reproduced after removing `engine.fetch`/Python SSL from the yt-dlp parent import path and making urllib network imports lazy. Do not generalize this x86_64 emulator evidence to physical ARM64 without the physical run.
- The live OpenRouter free-provider preflight and `OpenRouterFreeChatUiAcceptanceTest` remain SKIPPED on standard PR trigger (manual opt-in only). Deterministic local-provider Chat UI test passed, but this is not external provider proof.
- Physical ARM64 Firebase Test Lab acceptance remains NOT RUN. Manual workflow `.github/workflows/android-device-acceptance.yml` requires repository secrets `FIREBASE_SERVICE_ACCOUNT_JSON` and `OPENROUTER_API_KEY`, plus repository variable `FIREBASE_PROJECT_ID`; default device `akita`, Android `35`. Earlier attempts `48394353849` and `48395932272` were rejected before device allocation with `TEST_QUOTA_EXCEEDED`. The available GitHub connector exposes no workflow-dispatch action; repo owner must start **Android Physical Device Acceptance** in the Actions UI on this branch after verifying those settings and Firebase quota. Do not share secret values in chat.
- PR #90's explicit acceptance boundary still requires physical ARM64 JUnit/log proof and live free-provider Chat UI + tool round-trip. Therefore keep PR OPEN; do not merge or mark PR #90/Fase 0 accepted yet. This PR's test scope also does not alone prove the complete real user workflow from AI-generated scenes through asset assignment, TTS, final render and Gallery.
- No release APK built. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 remains unauthorized.
- Next: launch the manual physical ARM64 + live OpenRouter workflow; inspect uploaded JUnit/logcat, repair any genuine device/provider failure, then rerun exact-head checks and only then consider squash-merging PR #90.
 
 
## Continuation checkpoint — 10 December 2026 (PR #90 emulator regression repair)
 
- Product baseline: `main@ce067d4e411948d68f4706f663eed83d253958a3`. Branch: `test/phase0-live-provider-ui-acceptance-20261210`. PR #90 remains open and unmerged. Exact code head: `40a36eaf0f4981977626eb5be11ccb615e3f60bc`.
- Inspected PR #90 Android emulator run `48503590287`, artifact `16382186388`. Five `DeviceAcceptanceTest` methods passed on x86_64/API 35. Chat UI test crashed the app with Compose LazyList `measure is called on a deactivated node`. Media acquisition test failed because the Python 3.14 process running `engine/media_fetcher.py search` hit Scudo `corrupted chunk header` → SIGABRT / exit 134 after the YouTube bot-challenge response. This was not a normal network skip.
- Code remediation:
  - Commit `f5b0cc51d6e77c9e551e5096f2491456d278c18c`: Chat `LazyColumn` remains mounted when the conversation is empty; guided empty state moves into a full-parent lazy item; message scroll indices include the leading spacer offset.
  - Commit `40a36eaf0f4981977626eb5be11ccb615e3f60bc`: proxy shutdown signals active sockets but leaves their final close to owning handler threads; lifecycle unit test asserts no cross-thread close.
- Test status at checkpoint: exact-head Engine Tests push `48505987387` and PR `48505995180` have Python syntax/unit + Node/Bridge jobs SUCCESS; Android compile job still IN PROGRESS. Exact-head Android Emulator Acceptance run `48505995134` still IN PROGRESS. No terminal pass is claimed yet.
- Not run/proven: live OpenRouter Chat UI path (standard PR workflow skips manual opt-in); physical ARM64 Test Lab acceptance; complete live prompt → AI script/scenes → stock/generation assets and scene assignment → TTS/audio → FFmpeg/FFprobe → Gallery/MediaStore workflow. No APK release packaging.
- Phase 0 IN PROGRESS / NOT ACCEPTED. Phase 1 unauthorized. APK packaging deferred. Numeric progress and readiness metrics retired.
- Next: inspect terminal exact-head run results and artifact for `40a36eaf0f4981977626eb5be11ccb615e3f60bc`; continue from the resulting evidence, not from prior status. Keep this PR as the single active acceptance/remediation stream; do not create overlapping branches.

 
## 10 December 2026 — latest session resume checkpoint (PR #90)

- Current product baseline: `main@ce067d4e411948d68f4706f663eed83d253958a3`. Active branch: `test/phase0-live-provider-ui-acceptance-20261210`. PR #90 is OPEN / UNMERGED; verified PR head at this checkpoint: `0f5ed08c2c97f3c6224cf07915aab21fde519b5e`.
- Latest exact-head Engine Tests PR run `48506169405`: SUCCESS. Latest Android Emulator Acceptance run `48506169394`: still IN PROGRESS at instrumentation when checked. Android SDK setup, x86_64 Termux bootstrap checksum validation, and emulator-only test APK assembly succeeded; optional OpenRouter live preflight was skipped by the standard PR event.
- Previous exact-head runtime run `48503590287` exposed two real failures: (1) Chat Compose LazyList deactivated-node crash; (2) Python/yt-dlp process Scudo allocator corruption and SIGABRT/134. Not environment-only failures.
- Same-branch fixes already committed: `f5b0cc51d6e77c9e551e5096f2491456d278c18c` keeps Chat LazyColumn mounted and fixes scroll indexing; `40a36eaf0f4981977626eb5be11ccb615e3f60bc` changes egress-proxy shutdown ownership to avoid cross-thread socket close and adds lifecycle coverage. Do not call either runtime-verified until run `48506169394` JUnit/logcat is inspected.
- Not proven: physical ARM64 Android acceptance; live OpenRouter Chat UI + Master CLI tool invocation; full AI prompt-to-final-video production route including generated scenes, real asset acquisition/assignment, TTS, FFmpeg/FFprobe, Gallery/MediaStore, playback/delete/retry, and app/Bridge restart. x86_64 emulator and compile-only evidence do not satisfy physical ARM64 acceptance.
- Physical workflow configuration: secret `FIREBASE_SERVICE_ACCOUNT_JSON`, secret `OPENROUTER_API_KEY`, variable `FIREBASE_PROJECT_ID`, with actual Test Lab device allocation required. This session's GitHub connector does not expose workflow_dispatch; do not claim the physical run was triggered.
- Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; release APK deferred; numeric progress/readiness metrics retired.
- Next executable step: retrieve terminal state and JUnit/logcat artifact of `48506169394`, diagnose any genuine failure, and continue on this one branch. Update `PROJECT_MEMORY.md` and this handoff immediately after each durable batch.


## 10 December 2026 — verified PR #90 emulator runtime results and CI cancellation fix

- Product baseline: `main@ce067d4e411948d68f4706f663eed83d253958a3`. Active branch: `test/phase0-live-provider-ui-acceptance-20261210`; PR #90 remains OPEN / UNMERGED. Product source/test head verified: `1cf212e504ba2b30f20942cc9101ae0739e49bbc`.
- Engine Tests PR run `48507168298`: SUCCESS. Python suite **299 tests OK**, Node/Bridge **91 passed / 0 failed**, Android production Kotlin compile, JVM unit tests and instrumentation-source compilation/build passed. Normal Engine Tests did not package a release APK.
- Android Emulator Acceptance run `48507168209`: SUCCESS. Artifact `16385402489`; JUnit **7/7 passed, 0 failures/errors/skips**, Android API 35 x86_64. Tests cover local-provider Home Chat UI/session persistence, cleartext policy, bootstrap + real FFmpeg/FFprobe render/Gallery, app restart persistence, Bridge restart recovery, Edge neural TTS + FFmpeg render/Gallery, and yt-dlp + stock-scraper acquisition/Gallery assertions.
- Inspected the actual JUnit XML and full logcat. No Scudo ERROR, corrupted chunk header, SIGABRT, SIGSEGV, fatal signal, Compose deactivated-node measure error, FATAL EXCEPTION, or ANR marker. Prior Compose and egress-proxy/native teardown crash signatures did not reproduce on this emulator. This is not physical ARM64 proof.
- Important partial result: yt-dlp `2026.12.06` was installed. YouTube extractor search hit a public-CI bot/sign-in challenge and is expressly `[NOT-VERIFIED]`; do not claim YouTube search/media extraction success. Controlled W3C sample-media download, FFprobe QA/project copy, Wikimedia stock search/download and Gallery assertions passed in this test.
- Live-provider and device boundaries: local-provider Chat UI test passed, but the optional OpenRouter live preflight/test was SKIPPED on normal PR trigger. No physical ARM64 Firebase Test Lab acceptance occurred. Manual Firebase workflow still needs `FIREBASE_SERVICE_ACCOUNT_JSON`, `OPENROUTER_API_KEY`, `FIREBASE_PROJECT_ID`, and real device allocation; current GitHub connector has no workflow_dispatch action.
- Remaining integrated acceptance gap: real prompt → free external AI → script/scenes → per-scene assets and media acquisition → TTS/audio → FFmpeg/FFprobe → Gallery/MediaStore → playback/delete/retry → app/Bridge restart/recovery is not yet proven as one complete user journey. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; release APK deferred; numeric progress metrics retired.
- CI fix committed with this checkpoint: emulator workflow concurrency now has `cancel-in-progress: false`. Earlier run `48506169394` was canceled during instrumentation after a docs-only PR sync, so it has no valid test outcome; replacement `48507168209` is the valid runtime result. Newer PR syncs will queue rather than cancel an active emulator test.
- Next action: continue on this same PR from the physical ARM64 + live-provider acceptance gate and the remaining complete user-flow defects; change source only against reproducible failures. Do not create overlapping branches or prioritize release APK packaging.

## Verified continuation checkpoint — 10 December 2026 (PR #90 emulator run #51)

- Main baseline: `ce067d4e411948d68f4706f663eed83d253958a3`. Active branch: `test/phase0-live-provider-ui-acceptance-20261210`; PR #90 remains OPEN / UNMERGED. Tested source/test head: `33d5dbe0f87114d0f4b32f8d1c5e62f8e05f45d4`. This handoff update is documentation-only and does not alter tested product code.
- Engine Tests PR run `48509102673` (#1433): terminal SUCCESS — Python **299/299 OK**, Node/Bridge **91/91 passed / 0 failed**, Android production Kotlin compile, JVM unit tests, and instrumentation-source compile/build passed. No release APK packaging.
- Android Emulator Acceptance run `48509102499` (#51): terminal SUCCESS. Evidence artifact `16386295364` (`android-emulator-acceptance-evidence.zip`, 1,918,550 bytes). Actual JUnit XML: **7 tests, 0 failures, 0 errors, 0 skipped**, Android API 35, ABI `x86_64`.
- Passing tests: configured local-provider Home Chat UI/session persistence; local-Bridge-only cleartext policy; Termux bootstrap + FFmpeg/FFprobe render + Gallery publish; rendered output/Gallery after app restart; Bridge-process restart recovery; Edge neural TTS muxed into FFmpeg render + Gallery; yt-dlp + stock scraper acquisition/Gallery assertions.
- Inspected full run #51 logcat: no `Scudo ERROR`, corrupted chunk header, SIGABRT, SIGSEGV, fatal signal, Compose deactivated-node measure error, FATAL EXCEPTION, or ANR marker. Prior Compose LazyList and egress-proxy teardown crash signatures did not reproduce on this API 35 x86_64 emulator. Physical ARM64 is a separate acceptance class.
- Media boundary: yt-dlp `2026.12.06` install succeeded. YouTube search returned a public-egress bot/sign-in challenge and was explicitly logged `[NOT-VERIFIED]`; do not claim YouTube extraction/download passed. Controlled W3C Sintel sample download + FFprobe QA + project/library copy passed; Wikimedia stock search/download + Gallery checks passed.
- Provider boundary: Home→Chat test used a configured local/mock provider. Optional live OpenRouter preflight and `OpenRouterFreeChatUiAcceptanceTest` were SKIPPED on this pull_request run. No live external-provider Chat UI + Master CLI tool round-trip is accepted from this run.
- Device boundary: this run used x86_64 emulator, not physical ARM64. Firebase physical workflow remains manual and requires `FIREBASE_SERVICE_ACCOUNT_JSON`, `OPENROUTER_API_KEY`, `FIREBASE_PROJECT_ID`, and actual Test Lab device allocation. Current GitHub connector does not expose workflow_dispatch; this run did not launch the physical lane.
- Full product E2E remains OPEN: one uninterrupted user flow from real free AI prompt/tool execution → script/scenes → per-scene asset discovery/download/assignment → TTS → FFmpeg/FFprobe → Gallery/MediaStore → playback/delete/retry → app and Bridge restart/recovery has not been demonstrated. Current instrumentation validates bounded sections separately.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; APK release deferred; numeric progress/readiness metrics retired.
- Next action: continue on PR #90 only; arrange an authorized ARM64 device/Test Lab allocation and run the manual physical workflow including live OpenRouter Chat UI + Master CLI. Then close the single-flow production E2E gaps with verifiable artifacts. Do not merge/close the PR or claim Phase 0 acceptance from emulator/compile-only results.

## Verified continuation checkpoint — 10 December 2026 (media assignment + proxy shutdown remediation)

- Main baseline: `ce067d4e411948d68f4706f663eed83d253958a3`. Active branch/PR: `test/phase0-live-provider-ui-acceptance-20261210` / #90. Product source at checkpoint: `8d329bd90f39d3945802569ee443055b64676ec2`. Documentation-only update.
- Confirmed Master CLI `media assign` contract defect: downloader outputs `projectFile`, while CLI read only obsolete aliases. Commit `29bed47d3b692f65dd1cb76dedbcfcb0fb918c19` fixes field compatibility, validates scene index before download, canonicalizes and confines the result to the target workspace, checks regular file, and revalidates the scene before persisting. Four new Python regressions pass.
- Commit `6c06d64a9f0bbe593c2fb702988d669a2a36b02a` expands local and live provider Chat UI instrumentation to issue a fourth `media assign` tool call using the controlled W3C sample and assert the file is attached to scene 0. Live-provider test includes the same operation; no live-provider test is yet claimed.
- Exact-head Engine Tests for `8d329bd90f39d3945802569ee443055b64676ec2`: PR run `48576501945` and push run `48576516343` both SUCCESS. Python **303/303**, Node/Bridge **91/91**, Kotlin production compile, JVM unit tests, instrumentation-source compile/build all pass.
- Prior emulator run `48574412163` on `f7c9552` failed with an actual Scudo corrupted-chunk-header / SIGABRT in the Python 3.14 parent while yt-dlp search was unwinding from YouTube bot challenge. This is a real runtime failure, not a skip. The test's guard correctly keeps exit 134 fatal.
- Commit `8d329bd90f39d3945802569ee443055b64676ec2` removes cross-thread socket.shutdown() from the proxy coordinator: it sets a shutdown event only; handlers observe event and own their socket/file wrapper teardown. New lifecycle test verifies no coordinator-side shutdown/close and preserves idle-relay termination test. Python regression suite passes. Scudo repair remains UNVERIFIED until a subsequent emulator run's JUnit and full logcat show no Scudo/SIGABRT.
- At this checkpoint, Android Emulator Acceptance for head `8d329bd` was pending, and earlier run `48575401607` for `29bed47` remained in progress. No terminal outcome is claimed.
- New source finding for next batch: Master CLI `cmd_voice_generate()` directly spawns `python -m edge_tts`, bypassing Bridge `/tts`'s pinned `7.4.2` install/version verification. Align this command with the Bridge contract and test it. Do not call TTS via the CLI reliable until that correction is verified.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; physical ARM64, live OpenRouter Chat UI + Master CLI, and full uninterrupted production flow remain open. Phase 1 unauthorized; release APK deferred; no numeric progress/readiness score.
- Next action: inspect terminal emulator artifacts for `8d329bd`, then verify the four-operation Chat UI media-assignment acceptance and remediate CLI TTS before extending integrated render/Gallery coverage. Keep all changes on this one PR branch.


## 11 December 2026 (Jakarta) — latest PR #90 checkpoint, scene-contract batch

- Active PR #90 remains OPEN / UNMERGED; baseline `main@ce067d4e411948d68f4706f663eed83d253958a3`; one working branch `test/phase0-live-provider-ui-acceptance-20261210`; current head `b1a387d8e1ab7029833c2c3eb4e75291fce7cc7a`.
- Prior emulator run `48581335371` on head `7a008659` failed because two Chat UI test assertions still searched for pre-expansion prompt text after the local-provider test had changed to an eight-operation Master CLI prompt. Not a product crash. Commit `3667a648` fixes the request-body and persisted-session assertions to match the current prompt; all other assertions remain.
- Head `7a008659` expanded local-provider Chat into three streamed provider turns/eight Master CLI tool calls on one project, covering project creation, script, scene split, controlled W3C media download/assignment, remaining scene visuals, Edge neural TTS and render start, followed by render job/FFprobe/Gallery/MediaStore checks. Await valid emulator evidence after the assertion repair.
- Head `b1a387d8` adds complete deterministic scene contracts in `cmd_script_split_scenes`: source type from Reference DNA, visual goal, derived search keywords, style anchor, deterministic seed, and long-form chapter metadata. Empty script fails safely. Default source priority is free stock first then generate, clip, graphic and local; configured priorities are retained. Android local-provider Chat test checks the persisted scene contract.
- Exact-head push Engine Tests run `48675500663`: SUCCESS; logs show Python **310 tests OK**, Node/Bridge **91 passed / 0 failed**, Android Kotlin production compile, JVM tests and instrumentation source compile/build succeeded. No release APK packaging.
- Exact-head PR Engine Tests `48675511002`: IN PROGRESS at last query. Exact-head PR emulator run `48675511055`: PENDING. Earlier emulator run `48675273503` at `3667a648`: still in build stage at last query. No new-head Android runtime PASS is claimed.
- Workflow policy `cancel-in-progress: false` remains active so documentation updates do not cancel a running emulator acceptance.
- CLI TTS is already Bridge-backed through authenticated `POST /tts`; pinned `edge-tts==7.4.2` check/install/version policy stays in Bridge, and CLI validates returned MP3 metadata/path/size. Existing tests are `tests/test_studio_cli_tts_bridge.py`.
- Outstanding gates: live external zero-cost provider UI/Master CLI; physical ARM64 Firebase Test Lab; automatic `resolve-assets` across all scene metadata within the same integrated prompt flow; final render/gallery/playback/delete/retry/restart in one continuous acceptance. YouTube extractor still NOT VERIFIED under CI bot challenge.
- Phase 0 NOT ACCEPTED; Phase 1 unauthorized; release APK deferred; no numeric progress claim.
- Next: inspect terminal PR Engine and emulator acceptance for `b1a387d8` JUnit/logcat; fix only evidenced failures, then close the automatic stock-router integration gap on the same branch and update this memory/handoff immediately after that batch.


## 11 December 2026 (Jakarta) — Python regression batch for generated scene contracts

- Current PR #90 branch head: `7505f8715a81a2a79cfa43682540560102ee6149`; PR remains open/unmerged. Main baseline: `ce067d4e411948d68f4706f663eed83d253958a3`.
- Commit `7505f871` adds `tests/test_studio_cli_scene_contract.py` with three direct Master CLI regressions using isolated workspaces: complete short-form metadata + deterministic seed; long-form chapters + explicit Reference DNA source priority; empty script rejection with no project mutation. Tests have not yet been run on this new head.
- Engine run `48675500663` on parent product head `b1a387d8` passed 310 Python and 91 Node/Bridge tests plus Kotlin/JVM and instrumentation source compile. Its count predates the 3 new scene CLI tests.
- Existing emulator local-provider workflow was expanded to 8 tool calls across 3 streaming rounds and continues to render/Gallery on one project. Two stale prompt-string assertions were repaired at `3667a648`; previous run `48581335371` therefore remains a FAIL, not acceptance. The run `48675273503` at `3667a648` was still in instrumentation; its log endpoint was not yet readable and it has no published JUnit artifact at the last check.
- Product scene change on `b1a387d8` fills source_type, visual_goal, keywords, style_anchor, stable seed and long-form chapter, with free stock first by default but configurable via Reference DNA. Android test checks those fields, but runtime proof remains pending.
- Current task: inspect exact-head Engine Tests and Android Emulator Acceptance for `7505f871`; read JUnit/logcat before claiming the integrated path. Keep Phase 0 IN PROGRESS / NOT ACCEPTED; no external-provider/ARM64 proof, no YouTube extraction pass, no APK release.
- Always append durable checkpoint to both memory and handoff immediately after a test/source batch.


## 11 December 2026 (Jakarta) — 313 tests and SHA-isolated emulator queue

- Current parent: PR #90 branch `test/phase0-live-provider-ui-acceptance-20261210`, head `562a0a473f3462b3b86f337ab9a29bac087a61ca`; main baseline `ce067d4e411948d68f4706f663eed83d253958a3`; PR remains open/unmerged.
- New Python test file `tests/test_studio_cli_scene_contract.py` was committed at `7505f8715a81a2a79cfa43682540560102ee6149`. Direct Master CLI checks cover short-form source/goal/keywords/style/seed consistency, long-form chapters and explicit source-priority, and empty-script fail-closed behavior.
- Engine PR `48676006329` and push `48675998744` at source head `7505f871`: both Python jobs reported **313 tests OK** and Node/Bridge **91 passed, 0 failed**. Kotlin compile remained in progress at last query; no full workflow terminal status yet.
- Emulator run `48675273503` at older head `3667a648` was still in instrumentation and had no available JUnit artifact/log. The next emulator run at head `7505f871` was canceled while pending due GitHub's one-pending-run-per-concurrency-group behavior, even though `cancel-in-progress: false`.
- Workflow fix in this checkpoint adds `github.sha` to emulator concurrency group, preserving each commit's queued acceptance and preventing newer PR syncs from replacing it. Avoid further commits while the next emulator job is queued.
- Previous UI integrated test at `7a008659` failed two stale prompt-phrase assertions; corrected at `3667a648`. It covers local provider, eight tool operations, controlled W3C sample assignment, neural TTS, render start, and final render/Gallery/MediaStore assertions, but this full route still awaits emulator JUnit/logcat success.
- Remaining: stock-router `resolve-assets` inside the same Chat journey; actual live external free provider; physical ARM64 device; YouTube extractor in a non-bot-challenged network; playback/delete/retry + app/Bridge restart integrated in one continuous path. Phase 0 NOT ACCEPTED; APK release deferred.
- Next action: verify Engine terminal status and obtain a queued emulator run at the latest head; inspect JUnit/logcat before acceptance. Keep checkpoint/memory updates synchronized after each durable batch.


## 11 December 2026 (Jakarta) — automatic asset-router end-to-end test

- Parent head `25cc798f81700d0f0f9937fa1c4b0dc7bd11b5cb`; PR #90 open/unmerged on one active branch.
- Parent Engine Tests `48676271312` (PR) and `48676264118` (push) SUCCESS; Python 313, Node/Bridge 91, Kotlin/JVM/instrumentation compile all passed.
- Emulator parent run `48676271217` and older run `48675273503` still in instrumentation at last query; no JUnit result claimed.
- Updated local-provider Chat UI test calls `resolve-assets` for all three Chat-created scenes instead of setting the same sample clip on scenes 1 and 2. It verifies 3 resolved, 0 failed, write-back updated, then runs neural TTS and render start, with FFprobe, Gallery, MediaStore and playback checks. Controlled sample-download/manual assignment coverage remains in separate acquisition tests.
- Scene keyword extraction filters generic story-beat labels from generated stock queries; direct Python regression covers this.
- This batch awaits CI/runtime proof. Remaining: live external zero-cost provider, physical ARM64, YouTube extraction with non-bot-challenged egress, playback/delete/retry and restart. Phase 0 not accepted; APK release deferred.
- Keep memory and handoff updated after every durable batch.


## 11 December 2026 (Jakarta) — emulator integrated Chat UI PASS and media boundaries

- PR #90 current head `1600227b4af2b63a65cd4674c903b472efa39e35`; baseline `main@ce067d4e411948d68f4706f663eed83d253958a3`; PR open/unmerged.
- Earlier head `3667a648` emulator run `48675273503` terminal SUCCESS. Artifact `16468583900`; Android API 35 x86_64. JUnit: **7/7 passed, 0 failure/error/skip**. Chat UI local-provider test passed in 154.117s and proved eight Master CLI calls on one project, session persistence, sample media assignment to all scenes, neural TTS, render job, FFprobe, Gallery, MediaStore and playback stream.
- Other passes: local cleartext policy, bootstrap/FFmpeg/FFprobe/Gallery, app-process restart, Bridge-process restart, free Edge neural TTS, and yt-dlp/stock acquisition Gallery assertions.
- Full logcat contained no Scudo allocator corruption, corrupted chunk, SIGABRT, SIGSEGV, fatal signal, Compose deactivated-node crash, FATAL EXCEPTION or ANR marker. This validates the earlier crash remediations on this x86_64 emulator only, not physical ARM64.
- Media acquisition: yt-dlp 2026.12.06 install succeeded; YouTube search was logged `[NOT-VERIFIED]` due CI bot/sign-in challenge and is not a pass. Wikimedia returned 5 stock candidates; a stock download + QA ran and the media-acquisition JUnit passed.
- Latest head `1600227b` changes the local-provider Chat flow to run automatic `resolve-assets` for all three scenes, then TTS and render. Its exact-head Engine/Emulator workflows `48676942557`, `48676934403`, `48676942465` are still running/pending at this checkpoint. Do not claim this new automatic stock-router journey passes until JUnit/logcat is read.
- Parent `25cc798f` Engine tests: PR and push both SUCCESS; Python 313, Node 91, Kotlin/JVM/instrumentation source compile pass.
- Remaining blockers: live external free-provider Chat UI, physical ARM64, YouTube extraction, automatic router run proof, playback/delete/retry and app/Bridge restart in one uninterrupted generated-project flow. Phase 0 not accepted; release APK deferred.
- Update this handoff and project memory with each durable test/source batch.


## LOG checkpoint — 11 December 2026 — Python TLS native crash remediation

- PR #90 current parent: `f2e4e86829e3229e602ea48619052d10d105edb1`; baseline main `ce067d4e411948d68f4706f663eed83d253958a3`; branch `test/phase0-live-provider-ui-acceptance-20261210`; open/unmerged.
- Failed emulator run `48676065764` (head `562a0a`), artifact `16470635705`: JUnit 5 passed / 2 failed. Chat assertion was stale. Two separate Python 3.14 media acquisition paths aborted with Scudo corrupted chunk/SIGABRT 134 in libcrypto/libssl/_ssl.
- New source patch removes direct Python urllib/_ssl use from media_fetcher and stock_worker, including the hidden TLS import through URL validation. Network calls now use curl via the public-IP-pinning proxy; initial URL and redirects are checked, API redirects disabled, downloads size-capped and atomically staged, yt-dlp SHA-256 verification preserved.
- Regression updates/addition: curl transport policy, updater metadata, Wikimedia, stock worker and URL validator tests. Current exact-head execution pending.
- Next: run Engine Tests and emulator acceptance on new commit, confirm Termux curl exists, read JUnit + full logcat. Scudo is not closed until the updated device test demonstrates no recurrence.
- Previous emulator pass 7/7 at head `3667a648` is valid for that older test head only. Automatic stock-router change at `1600227b` still awaits its own emulator evidence. Phase 0 NOT ACCEPTED, no APK release.


## Checkpoint addendum — minimum-size atomicity

- Stock-worker now forwards min_bytes=1024 into the shared curl staging transport. The minimum-size check occurs before os.replace, so short media cannot overwrite a previous valid file.
- New regressions verify max_bytes/min_bytes propagation and that a too-short staged download is removed while the previous target is preserved.
- This corrective patch awaits exact-head Engine and emulator verification. See LOG_CHECKPOINT.md for this batch's current gate.

## CI failure diagnosis and repair — 11 December 2026

- Push Engine run 48679822163 for commit 83a6c3fa: Android Kotlin/JVM/instrumentation-source compile SUCCESS; Python suite ran 317 tests with 11 errors.
- Traceback established the source replacement range had accidentally removed existing _search_ytdlp, CLI search, _stock_media_keys_path and search_media along with the intended provider function replacement. This caused stock-key loader and yt-dlp proxy-search errors. Those original non-TLS functions are restored from parent f2e4e868; the new curl-backed Wikimedia/Pexels/Pixabay functions remain.
- Stock worker passed Path(dest) without importing pathlib.Path; delegation now passes the string path to media_fetcher. The min_bytes=1024 check still runs before atomic publication.
- Exact-head retest pending; 11-error run is a FAIL and is not counted as pass.


## 11 December 2026 — runtime network and curl dependency checkpoint

- Emulator run 48679830014 on source head 83a6c3fa failed before product acceptance: logcat proves apt DNS resolution failure for packages-cf.termux.dev, then nodejs-lts/npm/python/python-pip/python-ensurepip-wheels could not be located (apt exit 100). Android emulator had no working public DNS for this apt request; this run did not reach Chat UI or the new curl transport.
- Official Termux mirror documentation identifies packages.termux.dev as the primary package host and packages-cf.termux.dev as its Cloudflare CDN endpoint. The app-private bootstrap source rewrite now replaces the CDN host with the official primary host over HTTPS. Test coverage locks this mapping.
- Runtime setup now explicitly downloads/extracts the Termux curl package along with Node.js, npm, Python, pip, CA certificates and libc++. Device acceptance asserts `command -v curl` and `curl --version` before media tests.
- Exact-head Engine Tests at 716295d0: SUCCESS; Python 318/318, Node/Bridge 91/91, Kotlin production/JVM/instrumentation-source compile SUCCESS. Exact-head emulator run 48680386113 remains in instrumentation at last query; do not claim runtime curl or apt mirror succeeds until its device JUnit/logcat is reviewed.
- Keep Phase 0 IN PROGRESS / NOT ACCEPTED; no release APK. Current active PR #90 branch remains the only work branch.


## 11 December 2026 (Jakarta) — c520e481 exact-head emulator failed at FFmpeg setup

- PR #90 branch head before this batch: c520e481d2e367444459f3689ae32bf2b461ba2b; PR open/unmerged; main baseline ce067d4e411948d68f4706f663eed83d253958a3.
- Engine PR/push runs 48681485730 and 48681475872: both terminal SUCCESS; Python 318/318, Node/Bridge 91/91, Kotlin/JVM/instrumentation-source compile pass.
- Android emulator run 48681485632 failed; artifact 16471632773; Android API 35 x86_64. JUnit 7 total, 6 failures, 0 errors, 0 skips. Six failures all stem from bootstrap reporting `Verifikasi executable gagal: .../usr/bin/ffmpeg`; only loopback cleartext-policy test passed. It did not reach the Chat UI/media acquisition workflow.
- Root diagnostics were hidden by bootstrap's `>/dev/null 2>&1` around `ffmpeg -version`. This source batch adds saved stderr and ldd output and makes existing-but-unusable FFmpeg/FFprobe trigger a repair extraction. New Kotlin unit tests cover diagnostics and safe executable paths. The fix itself must wait for exact-head Android proof.
- Latest failed emulator logcat: no Scudo corrupted chunk, SIGABRT, SIGSEGV or fatal exception. But the new `SSL_MODULE_LOADED=False` check in MediaAcquisitionAcceptanceTest was not reached because runtime setup failed first; do not claim Python TLS crash resolved on device.
- Next: inspect exact loader stderr/ldd output, install/fix the missing dependency or bad path, rerun emulator to prove FFmpeg/FFprobe plus actual render/Gallery, then resume integrated stock resolve/TTS/render/delete/retry/restart.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. APK release deferred.


## 11 December 2026 — verifier test assertion correction

- Follow-up to commit 5078bad3: corrected the new Kotlin command-builder test so it asserts the generated command captures and prints executable failure diagnostics, rather than looking for the runtime-only loader word `CANNOT` in the command text itself.
- This is a test assertion correction only; no product behavior changed. Exact-head CI will validate the corrected test and FFmpeg diagnostics path.


## 11 December 2026 — Kotlin shell-command assertion corrected

- Follow-up to commit 35cafe03: the generated verifier stores the diagnostic path in shell variable `verify_log`; its `cat` command therefore references `"$verify_log"`, not the expanded prefix path. The unit assertion now checks the actual generated shell command. Product logic unchanged.


## 11 December 2026 — BootstrapInstaller verifier source repair

- Kotlin compile run 48682801554 on head 35cafe03 exposed a malformed replacement boundary: the executable-verifier declaration had been truncated and package-extraction parameters were inserted inside its character literal. This caused Kotlin syntax errors and unresolved packageNames/stageName. This batch is a FAIL and no runtime test from it is accepted.
- Replaced the full malformed region with complete, separate verifier and package-extraction declarations. The verifier no longer suppresses FFmpeg/FFprobe stderr; on failure it prints the loader error and ldd output. Existing-binary revalidation/repair logic remains in LinuxRuntimeManager.
- Updated the Kotlin unit assertion to check the emitted executable failure diagnostic. Exact-head Engine/Kotlin and Android emulator validation are pending. Do not claim FFmpeg fixed from source alone.

## 11 December 2026 — restore clean BootstrapInstaller baseline and reapply diagnostic verifier

- The previous attempts left duplicate fragments in BootstrapInstaller.kt: two package-extraction helpers, two apt-source rewrite functions and duplicate BootstrapInstaller object bodies, including literal placeholder text. Commit ff333b8a therefore is not accepted; the first declarations alone looked valid but stale fragments remained in the same source file.
- Restored the entire BootstrapInstaller.kt from the last known clean source at c520e481 (single object/function set), then added one focused buildTermuxExecutableVerificationCommand helper and replaced only the original inline executable verifier. The helper prints stderr and ldd details when FFmpeg/FFprobe fail. Existing package extraction implementation is otherwise preserved.
- Kotlin regression tests were simplified to assert the command uses -version with failure diagnostics and ldd for both binaries. The package bootstrap test no longer expects the removed temporary-log-file path.
- This source restoration is not yet validated. Exact-head Engine Tests must prove Kotlin compile and JVM tests; Android emulator must then reach runtime and reveal FFmpeg loader details. Prior c520 runtime result remains 6/7 JUnit failures due FFmpeg executable setup, with no Scudo/SIGABRT markers in that run's logcat.
- Keep Phase 0 IN PROGRESS / NOT ACCEPTED. No release APK. Continue checkpointing this file, PROJECT_MEMORY.md and SESSION_HANDOFF.md on every source/test batch.
## 11 December 2026 — FFmpeg loader ABI repair checkpoint

- Current PR #90 branch: `test/phase0-live-provider-ui-acceptance-20261210`; latest source commit `3a94c1e33bbfcd63c8955c30ff634f798757c428`, parent `f35d7b3dfe4081d7828aba052798f5d02180d961`. Main baseline remains `ce067d4e411948d68f4706f663eed83d253958a3`.
- Physical runtime proof is still absent. The last x86_64 emulator artifact `16471632773` contains the precise error: `libcurl.so` requires `ngtcp2_crypto_get_path_challenge_data2_cb`; the installed ngtcp2 library does not export it. The previous emulator failure cascaded from this one runtime setup defect; it did not test Chat UI, live model, media, or rendering.
- `BootstrapInstaller.kt` was restored to a single coherent source structure in `f35d7b3d...`; malformed/duplicate attempts were rejected by CI and must not be reused. Source fix `3a94c1e...` removes global `LD_LIBRARY_PATH` and forces a matched libcurl/HTTP3 dependency refresh with FFmpeg.
- Regressions now cover the exact package transaction and absence of the global linker override. Exact-head CI for `3a94c1e...` was not yet visible when this checkpoint was recorded.
- Next: verify Engine/Kotlin/JVM/instrumentation compile and x86_64 emulator JUnit/logcat for the latest head; only then proceed to physical ARM64 Firebase Test Lab and the live OpenRouter Chat UI → Master CLI tool workflow. Do not merge PR #90 or accept Phase 0 on source-only evidence. No release APK packaging.

## 11 December 2026 — path-safety CI follow-up

- Current code head: `31b5d6e9947f46c869ec583ab80320d5270c9083` on the existing PR #90 branch.
- `3a94c1e` compiles production Kotlin, but one of 109 JVM tests failed: `rejectsUnsafeExecutableVerificationPaths` expected a semicolon-containing absolute prefix to be rejected. `31b5d6e` centralizes prefix validation using a safe absolute-path allowlist and rejects `.` and `..` path segments; it applies to symlink relocation, executable verification, and package extraction.
- New exact-head CI currently running: PR Engine `48684255382`, PR Emulator `48684255355`, push Engine `48684249507`. Python deterministic tests were complete/pass on PR Engine; Kotlin/JVM and emulator result still pending.
- Previous x86_64 emulator attempt on `3a94c1e` built successfully and started instrumentation; its outcome must be retrieved before claiming the FFmpeg dependency repair worked. No physical ARM64 Firebase evidence is available from this batch.
- Continue from latest PR head; do not repeat the already confirmed libcurl/ngtcp2 ABI diagnosis. Keep Phase 0 IN PROGRESS / NOT ACCEPTED and release APK deferred.

## 11 December 2026 — Termux linker environment correction

- Current source head `81dab378fb5fedec0043eb0c832f1b6052e2e6de` on the single active PR #90 branch.
- Engine run `48684255382` for source `31b5d6e` is **SUCCESS**, including Kotlin compile, Android JVM suite and instrumentation-source compile. The path validation fix (semicolon/metacharacter and parent traversal rejection) is now covered by a green exact-head CI run.
- Important correction: removing `LD_LIBRARY_PATH=$PREFIX/lib` globally caused the emulator bootstrap to fail earlier than FFmpeg: Termux `apt-get` could not load `libandroid-glob.so` and `rm` could not load `libandroid-support.so`. This confirms the runtime requires the app-private Termux library path. Do not repeat the blanket removal.
- `81dab378` restores the Termux library search path and keeps the matched FFmpeg/libcurl/HTTP3 dependency refresh. Exact-head workflows are push Engine `48684751255`, PR Engine `48684762494`, PR Emulator `48684762181`. Python tests are complete/pass; Android compile and emulator results are pending.
- Prior run `48683837608` is a failed bootstrap attempt caused by the missing Termux library search path; it did not test the FFmpeg/ngtcp2 repair. Await the latest emulator's JUnit/logcat before any FFmpeg acceptance statement.
- Physical ARM64, live provider Chat UI/Master CLI and full production workflow remain outstanding. Phase 0 IN PROGRESS / NOT ACCEPTED; no APK release packaging.

## 11 December 2026 — latest Termux runtime acceptance status

- Source `81dab378fb5fedec0043eb0c832f1b6052e2e6de` is the current code fix: restore required Termux `LD_LIBRARY_PATH=$PREFIX/lib`, retain the matched FFmpeg/libcurl/HTTP3 dependency refresh, and assert the runtime env contract in JVM tests.
- Push Engine `48684751255` and PR Engine `48684762494` are both **SUCCESS**: Python and Node contracts, Kotlin production compile, JVM suite and instrumentation-source compile all passed.
- Emulator run `48684255355` for the superseded no-LD-path source `31b5d6e` is **FAIL**, 6/7 tests, all cascading from Node/Python bootstrap install failure before FFmpeg. The missing library evidence is `apt-get`/libandroid-glob and `rm`/libandroid-support; it is not a test of FFmpeg ABI or user flow.
- Latest emulator run `48684762181` for the corrected source `81dab378` has built the test APKs and reached instrumentation; final JUnit/logcat remains pending. Inspect this result before further FFmpeg claims or edits.
- Continue from the same PR #90 branch. No physical ARM64 Firebase Test Lab or real OpenRouter provider Chat UI/Master CLI run is claimed. Phase 0 remains IN PROGRESS / NOT ACCEPTED; no release APK packaging.

## 11 December 2026 — stock worker download-contract correction

- Current source head `4dd08b7b0a073ba0ab9254d6982d903a99e380b9` on the existing PR #90 branch.
- Confirmed production bug: stock worker passed `min_bytes=1024` into `media_fetcher._download_file`, whose signature omitted that argument. Real stock asset downloads failed with `TypeError`; prior mocked tests accepted arbitrary kwargs and missed it.
- Fix adds `min_bytes=1` to the helper API and forwards the value to atomic curl transport. Added a regression test covering all wrapper argument forwarding.
- Exact-head CI launched: push Engine `48685951845`, PR Engine `48685958360`, PR Emulator `48685958408`; results pending. Do not repeat or cherry-pick the fix.
- Previous emulator run `48684762181` tests the source before this stock-worker fix. Continue from latest head and inspect JUnit/logcat of the new run.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. No physical ARM64 run, live OpenRouter acceptance, or complete production prompt-to-video pass is claimed. No release APK packaging.

## 11 December 2026 — stock-media and TTS mastering follow-up

- Current source head: `2ee1b770644eb2f487512e0e78bef72d21d51d0f` on the existing PR #90 branch.
- Stock download wrapper defect fixed in `4dd08b7`: `stock_worker._download()` passed `min_bytes=1024` but `media_fetcher._download_file` omitted the parameter; the helper now forwards it to atomic curl transport. Exact-head push Engine `48685951845` and PR Engine `48685958360` both **SUCCESS**.
- TTS mastering defect fixed in `2ee1b77`: Bridge generates timestamped `audio/tts_*.mp3`, while the old CLI mastered hard-coded `audio/vo.mp3`. New code masters from project metadata, retains the original source path in `vo_source_file`, checks path confinement/no symlinks, allowlists presets, verifies temp output and atomically publishes.
- Exact-head CI for `2ee1b77`: push Engine `48686323518`, PR Engine `48686333446`, PR Emulator `48686333431` are in progress; no result is claimed yet.
- Physical ARM64, live OpenRouter provider Chat UI/Master CLI and complete production render/gallery acceptance still outstanding. Phase 0 NOT ACCEPTED; no release APK packaging.


## 11 December 2026 — checkpoint exact-head stock worker CI and emulator status

- Baseline `main@ce067d4e411948d68f4706f663eed83d253958a3`; satu branch kerja `test/phase0-live-provider-ui-acceptance-20261210`; PR #90 tetap OPEN / UNMERGED.
- Source fix `4dd08b7b0a073ba0ab9254d6982d903a99e380b9` memperbaiki kontrak `stock_worker._download()` → `media_fetcher._download_file()`: `min_bytes=1024` sekarang diterima helper dan diterapkan sebelum publish atomik. Regresi menguji forwarding parameter dan mempertahankan last-good asset ketika file terlalu kecil.
- Engine push `48685951845` dan PR `48685958360` pada source head tersebut **SUCCESS**: 319 Python, 91 Node/Bridge, Kotlin production compile, JVM tests, serta instrumentation-source compile lulus.
- Checkpoint commit `ea2941ed4b760a194d2aecdd0336597531f3b605` hanya memperbarui dokumentasi setelah source fix. Exact-head Engine PR run `48686071733` **SUCCESS**: 319 Python, 91 Node/Bridge, Kotlin production compile, JVM tests, instrumentation-source compile lulus.
- Exact source emulator run `48685958408` (`4dd08b7`) dan docs-head emulator run `48686071675` (`ea2941e`) masih **IN_PROGRESS** pada langkah instrumentasi x86_64 saat checkpoint ini dibuat. JUnit/logcat belum dapat diambil ketika job berjalan; tidak ada klaim emulator pass/fail untuk kedua run ini.
- Live OpenRouter step dilewati karena workflow tidak dijalankan dengan opt-in live provider. Tidak ada provider eksternal yang diuji pada batch ini. Tidak ada physical ARM64 Firebase Test Lab result yang diklaim.
- Run lama `48684762181` memakai `81dab378`, sebelum stock-worker minimum-size fix; hasilnya bukan verifikasi kontrak terbaru.
- Fase 0 IN PROGRESS / NOT ACCEPTED; Fase 1 unauthorized; release APK packaging deferred.
- Next: ambil JUnit/logcat setelah kedua emulator run terminal; perbaiki hanya blocker yang terbukti; lanjutkan ARM64 physical + live-provider Chat UI/Master CLI + full production prompt-to-video acceptance. Jangan merge #90 atau menandai Phase 0 accepted dari Engine CI saja.

## 11 December 2026 — TTS source refresh CI checkpoint

- Current code commit 03c55dc182e0fa5567bfed797f9d257c91888670 is the latest source fix (docs-only commits follow).
- The TTS regeneration path now refreshes both audio.vo_file and audio.vo_source_file, preventing mastering from using an old generated voiceover after a new TTS generation. The test starts with an old vo_master_podcast.mp3 and stale tts_old.mp3, then asserts the new tts_123.mp3 is canonical.
- Exact-head Engine push 48686717228 and PR 48686724651 are SUCCESS. Python/Node/shell, Kotlin production compile, JVM tests and instrumentation-source compile all passed.
- Exact-head Emulator PR run 48686724692 has passed bootstrap download and emulator APK assembly and remains in Android instrumentation. Final JUnit/logcat pending.
- Earlier Engine-green fixes on same branch: stock downloader min_bytes contract 4dd08b7 and TTS master metadata/source confinement 2ee1b77.
- Live OpenRouter remains not run (manual opt-in skipped); physical ARM64 Firebase acceptance is outstanding. Phase 0 remains IN PROGRESS / NOT ACCEPTED. No release APK packaging.


## 11 December 2026 — stock ledger fail-closed regression and checkpoint (Asia/Jakarta)

- Product baseline remains `main@ce067d4e411948d68f4706f663eed83d253958a3`. All active remediation remains consolidated in PR #90 on branch `test/phase0-live-provider-ui-acceptance-20261210`; PR is OPEN / UNMERGED. Current working head: `e3c44ad1520a7e212320dcf549f6824a8cd3e7a3`.
- Inspection of exact-head Engine runs `48687473010` (PR) and `48687466212` (push) for previous source `1af637fba1d4a3273178ce1eb7655808be14c921` found two Python test errors (326 tests ran): (1) the successful ledger round-trip assertion called `load_used()` after the mocked workspace path had been restored; (2) `O_NOFOLLOW` rejection of a symlink raised raw `OSError(ELOOP)` rather than the ledger's documented `ValueError`. These were real exact-head CI failures, not product acceptance passes.
- Source commit `48ca4ccd601b860f3214720315225a04bb459eba` updates `engine/assets/stock_worker.py::_read_used_unlocked()` to preserve the missing-file case and normalize other open failures (including symlink/ELOOP) into the explicit fail-closed ledger error. The existing data and symlink target remain untouched.
- Test commit `e3c44ad1520a7e212320dcf549f6824a8cd3e7a3` keeps the round-trip assertion inside the workspace mock scope and adds concurrent distinct-asset writes to verify flock serialization does not lose ledger entries. Duplicate selection, corrupt ledger preservation, symlink rejection, symlinked lock rejection, and atomic write failure remain covered.
- Exact-head Engine push run `48687809339` and PR run `48687816490`, plus Android Emulator Acceptance PR run `48687816525`, were created for `e3c44ad` and were QUEUED at checkpoint time. No result is claimed. Earlier run `48687794523` tested source-only commit `48ca4ccd` before the test-fixture correction; do not use it as validation for `e3c44ad`.
- Prior Engine run failures on `1af637f` are recorded at `48687473010` and `48687466212`. Emulator run `48687473120` for `1af637f` was still executing instrumentation at the last status query; its result cannot validate the newer head. Other emulator runs are on superseded SHAs and must not be attributed to current source.
- The emulator workflow is x86_64 supplemental acceptance. Physical ARM64 Firebase Test Lab has not been proven on this head. Live OpenRouter `:free` Chat UI → Master CLI tool execution remains an acceptance gate; manual opt-in/live provider step was skipped on earlier emulator runs. The production path stock asset → TTS → FFmpeg/FFprobe → Gallery/MediaStore → playback/delete → restart/recovery is not accepted until exact-head JUnit/logcat and artifacts prove it.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Phase 1 remains unauthorized. Release APK packaging remains deferred. No numeric progress score is used.
- Next: inspect terminal Engine runs `48687809339` and `48687816490` and Emulator run `48687816525` for exact SHA `e3c44ad`; repair only failures proven by logs; then execute the live-provider and physical ARM64 acceptance workflows when the required workflow inputs/credentials and device quota are available. Continue the same PR branch; do not open a parallel branch or merge before all gates pass.


## 11 December 2026 — live Chat tool-chain and acceptance hardening

- Single integration path remains PR #90 on `test/phase0-live-provider-ui-acceptance-20261210`; PR is OPEN / UNMERGED and `main` baseline is `ce067d4e411948d68f4706f663eed83d253958a3`. Latest branch head at checkpoint: `dfe7cb0c5a7f628e9965d36223bcc0c6cff7b18c`.
- Ledger fixes remain in history: source commit `48ca4ccd601b860f3214720315225a04bb459eba` normalizes non-missing ledger open failures (including symlink/ELOOP) into fail-closed ValueError; test commit `e3c44ad1520a7e212320dcf549f6824a8cd3e7a3` fixes workspace mock scope and adds concurrent distinct-asset write coverage. Exact Engine push/PR runs `48687809339` / `48687816490` both passed; Python unit suite reported 329 tests, Kotlin/JVM/instrumentation-source compile passed.
- Commit `4fa7f50c2dea29130c31a0aa7339f7a1bc80ccab` changes Android media-acquisition acceptance so any `environmentSkips` (e.g. YouTube bot challenge) makes acceptance fail/incomplete rather than silently passing. Engine push/PR `48688157310` / `48688166688` both passed; emulator runtime result for this SHA was still in progress at last check.
- Commit `8e91ca46688efdf3a8afd775e7caca68f03e84e1` extends live OpenRouter Chat UI scenario to nine ordered CLI operations: create project, save/split script, assign media, set visuals, generate TTS, master voice, then start render. Assertions check original `audio/tts_*.mp3`, mastered `audio/vo_master_*.mp3`, and an FFprobe audio stream. Engine push/PR `48688285021` / `48688291562` both passed; live-provider instrumentation remains manual opt-in and has not been executed by ordinary PR CI.
- Commit `0775318291f24dde104854fb7ad6b5fb44cd0a75` fixes direct-model tool discoverability: `llm_hub.TOOL_SCHEMAS` now describes voice generate/master, audio/BGM and media assignment. Regression added in `tests/test_llm_hub_routing.py`. Engine push/PR `48688477638` / `48688483916` both passed.
- Commit `e4fb202b10f0e396ad9a01456021098dd16b2a84` raises the still-bounded direct-chat tool loop from 8 to 12 rounds so a 9-command sequential production flow can complete and receive its final model response. Non-streaming regression test covers nine sequential CLI tool calls. Engine push/PR `48688702307` / `48688708194` both passed; the Python log confirms 331 tests and Android Kotlin/JVM/instrumentation-source compile succeeded.
- Commit `ebef75eca8b08b7cc4953ca4807e84bd94723ebc` makes that tool-loop regression fully self-contained by supplying an explicit non-empty test config. Commit `99644d04699dce34d5e3c1356b6a2ce94377d239` adds equivalent nine-round coverage for the streaming path used by Chat UI. These latest tests have not completed CI yet.
- Commit `dfe7cb0c5a7f628e9965d36223bcc0c6cff7b18c` updates emulator workflow concurrency to one run per PR with `cancel-in-progress: true`, preventing obsolete emulator runs on earlier commits from accumulating. This is a workflow/queue correction; current-head tests are still pending.
- Latest-head workflow runs queued at checkpoint: Engine push `48689066040`, Engine PR `48689073392`, Android Emulator PR `48689073448`. Previous Android emulator runs were still in progress/queued on older SHAs at last status query; do not attribute any of their results to `dfe7cb0`. The new concurrency policy should cancel stale runs when the current PR job starts.
- The free-provider preflight requires explicit catalog proof of a `:free` model, input/output pricing exactly zero, advertised `tools`, a real completion, a generation ID and actual generation cost zero. Real Chat UI tool execution is a separate test; PR emulator runs skip it unless manually opted in. It uses the free-tier quota and must never silently fall back to a paid model.
- Remaining unaccepted gates: exact-head emulator instrumentation with JUnit/logcat evidence; live OpenRouter `:free` Chat UI tool-call test; physical ARM64 Firebase Test Lab acceptance; public YouTube/yt-dlp search must be genuinely verified (environment skip is a failure); end-to-end real media acquisition through scene assignment, TTS/mastering, FFmpeg/FFprobe render, Gallery/MediaStore, playback, delete and app/Bridge restart/recovery. Physical workflow requires working Firebase project/service-account access and device quota plus OpenRouter API key.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Phase 1 is not authorized. Release APK packaging stays deferred. No numeric readiness score is used.

## Next continuation

1. Inspect exact-head Engine runs `48689066040` and `48689073392`; ensure the streaming nine-round test passes and Kotlin/JVM compile passes.
2. Inspect only the emulator run for `dfe7cb0` after the latest concurrency group starts; capture JUnit/logcat and diagnose any real failures. Do not rely on older SHAs.
3. Run live OpenRouter Chat UI and physical ARM64 workflows only when their explicit credentials/permissions/quota are available; report blockers rather than waiving them.
4. Keep all work in PR #90. Do not merge or create a release APK until every Phase 0 gate is proven.


## 11 December 2026 — remove redundant CI and validate real YouTube download

- User explicitly flagged PR #90 as stalled and asked that checkpoint/log updates be maintained instead of repeating audits. Work in this continuation is limited to concrete blockers, test evidence, and same-branch checkpointing.
- Single integration path: PR #90, branch `test/phase0-live-provider-ui-acceptance-20261210`, OPEN / UNMERGED / mergeable. Main baseline `ce067d4e411948d68f4706f663eed83d253958a3`. Head at checkpoint: `fe1c9640986bbf27095444831f06133bacaaaa0f`.
- Commit `7b8621fd33d831d6d25617a449c80c974d9ab078` closes a test-quality gap in media acceptance: the test now captures the validated YouTube ID from yt-dlp search, enforces the 11-character YouTube ID format, then downloads `https://www.youtube.com/watch?v=<id>` and checks FFprobe QA, project-assets copy and media-library copy. It no longer downloads an unrelated media.w3.org MP4 while claiming YouTube extraction success. A deterministic URL-guard test for YouTube watch URLs was added.
- Exact 7b Engine Python run output: 333 tests passed, including `test_accepts_youtube_watch_url_with_public_dns`; push run `48690200707` and PR run `48690207333` both have Python/unit SUCCESS. Kotlin compile was still running when this checkpoint was prepared; do not claim Android compile success for 7b from this status.
- Commit `176ee0cab2174ca7ccea53f4fde86f548d9ed5f2` fixes the Kotlin triple-quoted shell command delimiter in the new YouTube download test. It follows the 7b source change; its compile evidence is covered by the newer head, not the 7b run.
- Commit `fe1c9640986bbf27095444831f06133bacaaaa0f` limits `engine-tests.yml` push-triggered runs to `main`. PR branches remain covered by the unchanged `pull_request` trigger. This removes the duplicate push + pull_request Engine suite that was consuming runner capacity for every PR commit. Regression test: `tests/test_engine_workflow_scope.py`.
- Current-head CI on fe1c: Engine PR run `48690369685` and Emulator PR run `48690369711`; both IN_PROGRESS at checkpoint. Engine Python test step and Kotlin compile were running; emulator was in environment setup. No current-head pass is claimed yet. The old 7b emulator run `48690207236` was cancelled when a newer PR revision superseded it.
- Prior confirmed results retained: stock-ledger Engine tests passed on e3c44ad (runs `48687809339`, `48687816490`); non-stream + streaming 9-round tool-loop tests passed on 99644d0 (Engine runs `48688887861`, `48688891386`); local-provider and OpenRouter test changes compile only when exact-head Kotlin/Android CI proves them. Do not mix results across SHAs.
- Remaining acceptance gates: exact-head Kotlin/JVM/instrumentation-source compile and x86_64 runtime JUnit/logcat; real YouTube search + same-video download without bot-challenge/unverified state; real live OpenRouter `:free` Chat UI tool execution (manual opt-in, quota-protected); physical ARM64 Firebase Test Lab; complete real media → scene assignment → TTS/mastering → FFmpeg/FFprobe render → Gallery/MediaStore → playback/delete → process restart/recovery.
- The emulator workflow is supplemental x86_64 only. Physical ARM64 is not proven. Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Phase 1 is not authorized. Release APK remains deferred. No numeric progress score is used.

## Next action

1. Read the exact-head results for Engine run `48690369685` and emulator run `48690369711`; repair only a concrete failing step.
2. Require the emulator test to show both a verified YouTube search result and a download using that same video ID; a bot challenge remains a failure, never a skip/pass.
3. Run live provider and physical ARM64 only through their explicit opt-in/credentialed workflows; report unavailable credentials/quota as blockers.
4. Continue only in PR #90. Do not merge, build a release APK, or claim Phase 0 complete before all gates pass.


## 11 December 2026 — keep emulator runtime jobs alive across checkpoint commits

- Root cause of a fresh wasted emulator run: every checkpoint commit changes the PR head and re-triggers PR workflows because the PR already contains Android/engine/test changes. Emulator concurrency was configured with `cancel-in-progress: true`, so a documentation checkpoint commit cancelled the active emulator job while it was still building QA APKs. Run `48690369711` at code head `fe1c964` ended CANCELLED before instrumentation; it is not runtime evidence.
- Corrective commit prepared from `c20c3b87af5a3cbabe09a325388521b86fb08e8c`: set the emulator workflow concurrency to one group per PR with `cancel-in-progress: false`. This preserves an active emulator run while the latest revision is queued. Regression assertion updated in `tests/test_android_emulator_workflow.py`.
- This change is bundled with this checkpoint commit to avoid creating a separate log-only push immediately afterward. The next emulator run must complete against the new PR head; do not claim pass from the cancelled run.
- Engine workflow already limits push-triggered runs to `main`; feature PR checks remain on `pull_request`, avoiding duplicate Engine runs.
- Current code changes remain: YouTube acceptance downloads the exact video ID returned from yt-dlp search; 333 Python tests passed on `7b8621f`; Kotlin source compile fix is in `176ee0c`. Current-head code is `fe1c964`; Engine PR Python job passed, Kotlin compile was still in progress at last check.
- Next: inspect exact-head Engine and Emulator runs after this combined commit; confirm emulator runtime progresses beyond APK build through instrumentation and uploads JUnit/logcat. Continue on PR #90 only.


## 11 December 2026 — exact-head Engine pass and Android runtime in progress

- User requested direct progress on PR #90 and checkpoint maintenance, not repeated status-only audits. Keep one integration path: PR #90, branch `test/phase0-live-provider-ui-acceptance-20261210`; OPEN / UNMERGED / mergeable. Main baseline remains `ce067d4e411948d68f4706f663eed83d253958a3`. Latest branch head: `f6474f086c903786734f867f85a7402e6c299cbb`.
- Current-head Engine PR run `48690707816` on `f6474f0` is **SUCCESS**. Python/unit job `149665058561`: **334 tests passed**; compileall, shell checks and Node bridge tests passed. Kotlin/JVM/instrumentation-source compile job `149665059672`: **SUCCESS**. The exact-head commit only changes emulator workflow concurrency plus documentation relative to the preceding functional code; product source under test is the same as `c20c3b8`.
- Emulator run `48690477872` on `c20c3b87af5a3cbabe09a325388521b86fb08e8c` is **IN PROGRESS** at `Run instrumentation suite on Android Emulator`. It has completed: Java/Python setup, Android SDK, KVM/TCG setup, x86_64 Termux runtime download+verification, and QA debug/instrumentation APK build. Live-provider preflight is skipped by normal PR workflow because it is manual opt-in. JUnit/logcat upload has not happened yet; no instrumentation result is claimed.
- Current head's emulator check `48690707917` is pending behind the active per-PR emulator concurrency group. This is expected with `cancel-in-progress: false`; do not advance workflow YAML or make code commits while the active runtime test is in progress unless fixing a real blocker. Root cause of earlier wasted runs was `cancel-in-progress: true`; latest commit `f6474f0` correctly keeps the current test alive and queues the successor.
- YouTube media test now uses the exact 11-character ID returned by yt-dlp search and downloads `https://www.youtube.com/watch?v=<id>`; then checks FFprobe QA and copies into project assets and library. Bot challenge remains an acceptance failure/unverified outcome, never a pass. Python tests cover URL safety and the source change is in the CI-validated history.
- Live OpenRouter `:free` Chat UI + real Master CLI workflow is still not run: the workflow is manual opt-in to protect the free quota and requires repository secret `OPENROUTER_API_KEY`. Physical ARM64 Firebase Test Lab remains manual and needs `FIREBASE_SERVICE_ACCOUNT_JSON`, `FIREBASE_PROJECT_ID`, OpenRouter secret, device quota. No evidence these have been exercised in this run.
- Still open after emulator completion: inspect JUnit/logcat; if instrumentation passes, run explicit live-provider Chat UI and physical ARM64 acceptance; verify real YouTube search/download has no environment challenge; verify end-to-end TTS/master/render/Gallery/MediaStore/playback/delete/restart/recovery. Emulator x86_64 is supplemental, not physical ARM64 evidence.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Phase 1 unauthorized. Release APK remains deferred. No numeric percentage.

### Next actions

1. Read terminal JUnit/logcat from emulator run `48690477872`; repair only the failing test/product behavior proven by its evidence.
2. Allow queued latest-head emulator check `48690707917` to run only if needed for exact head; avoid new workflow edits until the active run is done.
3. Run live OpenRouter and physical ARM64 only with explicit workflow dispatch and configured secrets/quota; never infer PASS from skipped jobs.
4. Keep all functional integration on PR #90; no merge or release APK before Phase 0 gates are evidenced.


## 11 Desember 2026 — perbaikan SSE fixture Chat UI lokal (PR #90)

- Repository: `vinzhy80/Ghjs`; baseline `main@ce067d4e411948d68f4706f663eed83d253958a3`; satu branch integrasi `test/phase0-live-provider-ui-acceptance-20261210`; PR #90 tetap OPEN / UNMERGED.
- Branch head sebelum patch ini: `2de750521fb5c0df9a4509094000d87c44129e62`.
- Temuan terverifikasi pada `ChatUiLocalProviderAcceptanceTest.kt`: dua frame SSE yang mengirim tool-call memakai escape ganda `\\n`, sehingga payload mengandung karakter backslash+n literal, bukan pemisah baris SSE. Frame respons akhir menggunakan newline sebenarnya. Ketidakkonsistenan ini dapat membuat parser streaming tidak menerima tool-call dan tes tertahan sebelum rangkaian Master CLI.
- Perbaikan pada commit `df0efc3f074eca5c6cdea14d06bd3f502b4efdd0`: satu helper `eventStream` membangun ketiga respons menggunakan karakter newline aktual; helper ditempatkan di luar `when` agar berlaku pada seluruh giliran provider. Hanya fixture tes Android yang berubah; tidak ada klaim perubahan perilaku produksi dari patch ini.
- Verifikasi source setelah push: tiga jalur respons memakai helper yang sama; source file SHA `83b7f9e00424cf8b3e2db00e5a5a4ddc03daf632`.
- Hasil tes saat checkpoint: belum ada hasil kompilasi/instrumentasi exact-head `df0efc3`. Engine run `48691653698` berjalan pada head sebelumnya `2de7505`; job Python SUCCESS, job Kotlin compile sudah menyelesaikan step kompilasi tetapi run belum terminal pada query terakhir. Emulator run `48690477872` pada `c20c3b8` masih di instrumentation; emulator run `48691653704` pada `2de7505` masih pending. Hasil-hasil tersebut tidak membuktikan patch `df0efc3`.
- Gate tetap terbuka: exact-head Engine/Kotlin/JVM, hasil JUnit/logcat emulator x86_64, live OpenRouter `:free` melalui Chat UI, dan Firebase Test Lab ARM64 fisik. Emulator x86_64 tidak menggantikan ARM64. Fase 0 tetap IN PROGRESS / NOT ACCEPTED; Fase 1 belum diotorisasi; APK rilis tetap ditunda.
- Langkah berikut: verifikasi workflow exact-head setelah checkpoint commit, baca JUnit/logcat lengkap, lalu perbaiki hanya kegagalan yang punya bukti. Jalankan workflow fisik hanya melalui dispatch manual yang memiliki kredensial dan kuota Firebase/OpenRouter yang sesuai.


## 11 Desember 2026 — exact-head CI membuktikan perbaikan SSE fixture (PR #90)

- Perbaikan source tes pada `df0efc3f074eca5c6cdea14d06bd3f502b4efdd0` telah mencapai hasil terminal **Engine Tests SUCCESS** melalui run `48692083512`.
- Job Python `149669781846`: **334 Python tests PASS**, compileall/shell contract checks dan Node/Bridge **91/91 PASS**.
- Job Android `149669781437`: **SUCCESS**; log Gradle menunjukkan `BUILD SUCCESSFUL` untuk Android production Kotlin, JVM tests dan Android instrumentation-source compilation. Build ini bukan APK rilis dan tidak mengklaim pengujian perangkat.
- Patch fixture yang diuji mengubah ketiga balasan provider lokal agar memakai `eventStream(event)`, dengan newline aktual pada tiap frame SSE. Root cause dan source SHA tetap dijelaskan pada checkpoint sebelumnya.
- Head branch berikutnya `50d95fae38eeba49939a0621c40e8a6b204b28dd` hanya menambahkan checkpoint dokumentasi di atas source code `df0efc3`. Pada head dokumentasi itu, Python job `149670095750` juga **SUCCESS** dengan 334 tests; Kotlin job `149670096174` masih IN_PROGRESS pada query terakhir. Tidak ada kegagalan source Kotlin yang dilaporkan.
- Android Emulator run `48690477872` pada source lama `c20c3b87af5a3cbabe09a325388521b86fb08e8c` masih IN_PROGRESS di instrumentation; JUnit/logcat belum tersedia. Run tersebut tidak memuat perbaikan SSE dan tidak boleh dipakai untuk memvalidasi commit baru.
- Emulator run pada head `50d95fa` (workflow `48692173965`) masih PENDING di belakang run lama. Run emulator pada intermediate heads `5a0f9d9` dan `df0efc3` dibatalkan karena antrean PR digeser oleh head yang lebih baru; status CANCELLED bukan hasil tes.
- Sisa acceptance tidak berubah: emulator x86_64 JUnit/logcat exact head, live OpenRouter `:free` melalui Home → Chat UI → Master CLI, real YouTube search/download tanpa bot challenge, physical ARM64 Firebase Test Lab, dan end-to-end stok aset → scene → TTS/master → FFmpeg/FFprobe → Gallery/MediaStore → playback/delete → restart/recovery.
- Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**; Fase 1 belum diotorisasi; APK rilis tetap ditunda. Satu branch integrasi PR #90 dipertahankan.


## 11 Desember 2026 — hasil emulator YouTube dan jalur cookies privat

- PR #90 tetap satu-satunya jalur integrasi: branch `test/phase0-live-provider-ui-acceptance-20261210`, OPEN / UNMERGED. Baseline `main@ce067d4e411948d68f4706f663eed83d253958a3`.
- Artefak emulator run `48694384561`, source `552b5fd1682487a28a52f7cb9bc7a04c42549442`, diperiksa langsung dari JUnit/logcat: 7 test keseluruhan, 1 gagal (media acquisition YouTube), 0 error, 0 skipped. Home Chat UI lokal PASS. Lima DeviceAcceptance PASS: cleartext policy, FFmpeg/FFprobe render, Gallery persist setelah app restart, Bridge restart recovery, dan Free neural TTS dimux ke render/Gallery.
- Logcat menunjukkan yt-dlp versi `2026.12.06` terpasang dan dapat dieksekusi. YouTube search ditolak dengan pesan autentikasi bot challenge; exit code 0 tidak dihitung sebagai hasil. YouTube download tidak dijalankan karena tidak ada video ID terverifikasi. Wikimedia stock scrape mengunduh file gambar nyata. Gate YouTube tetap FAIL/NOT VERIFIED.
- Commit `5b32002` tanpa sengaja mengembalikan eksekusi zipapp bersarang di proses updater dan menghilangkan patch anti-Scudo `552b5fd`. Patch dipulihkan pada `2e1e433754ee23042bdcf41236e7433decd04a2a`: update memvalidasi URL release, size, SHA-256 dan shebang, lalu Bridge mengeksekusi `yt-dlp --version` setelah proses updater selesai.
- Jalur cookies opsional ditambahkan: pengguna memilih file Netscape dari document picker; Android menyalinnya atomik ke `$HOME/.config/contentstudio/yt-dlp-cookies.txt` dengan mode 0600. Ukuran dibatasi 2 MiB; format dan record domain YouTube divalidasi. File hanya dipakai pada proses lokal yt-dlp search/download, tidak masuk Git/Bridge payload/log dan dapat dihapus dari Settings.
- Tes Python/Kotlin memeriksa format Netscape, domain YouTube, permission 0600, symlink rejection, anonymous mode tanpa file, serta injeksi argumen `--cookies` untuk search dan download. Exact-head Engine/Kotlin dan emulator wajib selesai sebelum perubahan ini dianggap lulus.
- Fase 0 **IN PROGRESS / NOT ACCEPTED**. Physical ARM64 Firebase Test Lab dan live OpenRouter `:free` Chat UI/tool run belum terbukti. Fase 1 belum diotorisasi; release APK tetap ditunda.


## 11 Desember 2026 — cegah update yt-dlp bersarang dari pencarian/unduhan

- Review lanjutan setelah pemulihan updater menemukan jalur lain: `_search_ytdlp()` dan `download()` masih memanggil `update_ytdlp()` dari proses Python yang sama ketika binary belum ada. Itu berpotensi mengulang masalah nested interpreter pada pemakaian pertama.
- Perbaikan: Bridge kini memanggil `ensureYtDlpReady()` sebelum endpoint pencarian YouTube atau download; proses installer dijalankan terpisah, Bridge memverifikasi `--version`, lalu Python search/download hanya dapat berjalan dengan binary executable yang sudah tersedia. Python engine menolak binary hilang secara eksplisit dan tidak menjalankan updater sendiri.
- Tes baru memastikan updater tidak dipanggil dari proses Python search/download, serta Bridge meng-update sekali ketika binary belum ada dan melewati update saat binary sudah tersedia. Tes existing memeriksa argumen cookies tetap dikirim ke search dan download tanpa mengekspos nilai cookie.
- Status fase tetap IN PROGRESS / NOT ACCEPTED sampai exact-head CI + emulator membuktikan implementasi, dan YouTube search/download tetap wajib menghasilkan video ID serta file nyata tanpa status challenge.


## 11 Desember 2026 — agent-tool yt-dlp bootstrap terhubung ke Bridge

- Audit pemanggilan menemukan tool `search_stock_media` di `engine/llm_hub.py` menjalankan `search_media()` langsung dalam proses Agent Hub, tidak melalui endpoint media Bridge UI. Tanpa jembatan tambahan, pencarian video pertama dapat gagal jika yt-dlp belum terpasang.
- Commit `8c0c968` menambahkan `_ensure_agent_ytdlp_ready()`: memeriksa binary lokal; bila belum ada, mengambil token satu-kali melalui reader yang sama di modul `__main__` operator, lalu POST ke `127.0.0.1:<BRIDGE_PORT>/media/update-ytdlp` memakai header Bearer. Bridge menjalankan updater di proses terpisah, memverifikasi versi, dan menyimpan executable. Token tetap di pipe/cache modul, bukan environment, argv, log atau yt-dlp.
- Commit `e3a4431` memperbaiki regex validasi versi setelah uji mengungkap escape berlebih. Tes selanjutnya mengungkap fixture sukses Bridge harus mensimulasikan pemasangan file executable; pemeriksaan runtime yang menolak sukses tanpa binary tetap dipertahankan.
- Fase 0 masih **IN PROGRESS / NOT ACCEPTED**. YouTube search/download tetap belum lulus karena CI egress menerima bot challenge; opsi cookie pengguna masih harus diuji pada exact-head emulator.


## Checkpoint — 11 Desember 2026 — perbaikan fixture Bridge yt-dlp

- Baseline integrasi: `main@ce067d4e411948d68f4706f663eed83d253958a3`.
- Branch kerja tetap satu: `test/phase0-live-provider-ui-acceptance-20261210`; PR #90 tetap OPEN. Tidak membuat branch paralel.
- Commit perbaikan: `1d7ad9ba7c03c079405f5c6cc5a1fd73c68e058f` (`test(agent): capture Bridge bootstrap connection timeout in fixture`).
- Diagnosis terverifikasi dari Engine Tests run `48702395539`, commit sebelumnya `a83fe1b8`: dari 351 unit tests, satu gagal pada `tests/test_llm_hub_bridge_media_bootstrap.py:82`. Implementasi memanggil factory dengan `timeout=100`, tetapi fixture mengembalikan `FakeConnection` yang dibuat terpisah dengan nilai default `timeout=0`; mock mengabaikan parameter yang sedang diuji.
- Perbaikan hanya pada fixture test: factory sekarang membuat `FakeConnection(host, port, timeout=timeout)`, koneksi yang benar-benar diterima diperiksa, dan executable stub ditulis sebagai skrip shell dengan newline sungguhan. Tidak ada perubahan perilaku produksi pada batch koreksi ini.
- Validasi exact-head commit `1d7ad9ba7c03c079405f5c6cc5a1fd73c68e058f`: Engine Tests run `48702573397` sudah checkout dan compile engine modules SUCCESS; job Python unit tests dan Android Kotlin/JVM/instrumentation-source compile masih IN PROGRESS saat checkpoint dicatat. Android Emulator Acceptance run `48702573405` masih PENDING. Jangan klaim keduanya lulus sebelum status terminal dan log diperiksa.
- Uji langsung perangkat ARM64/Firebase Test Lab masih merupakan gate terpisah; run emulator x86_64 tidak menggantikannya. Tidak ada APK rilis yang dibangun.
- Status Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**.
- Tindakan berikutnya: periksa hasil run `48702573397` dan `48702573405` pada exact head; perbaiki hanya kegagalan yang ditunjukkan log; setelah itu lanjutkan validasi YouTube/yt-dlp, media nyata, serta flow produksi prompt → script/scenes → asset → TTS → render → Gallery.



## Follow-up checkpoint — 11 Desember 2026 — isolasi environment fixture

- Run Engine Tests `48702573397` pada commit `1d7ad9ba7c03c079405f5c6cc5a1fd73c68e058f` mengonfirmasi timeout fixture sudah benar, tetapi membuka assertion berikutnya: `patch.dict` memulihkan environment ke keadaan awal sesudah blok `with`, sehingga pemeriksaan token kosong di luar blok membaca `None`.
- Assertion bahwa `CONTENT_STUDIO_BRIDGE_TOKEN` tetap kosong dipindahkan ke dalam blok `patch.dict`, tepat setelah panggilan helper. Dengan demikian pemeriksaan benar-benar terjadi ketika environment sementara aktif dan membuktikan token tidak diekspor. Tidak ada perubahan pada kode runtime produksi.
- Commit koreksi: `73d361d85d3f1753fa21b004159bc975b56cd096` (`test(agent): assert Bridge token isolation inside patched environment`).
- Validasi exact-head sedang berjalan: Engine Tests run `48702741718`; Android Emulator Acceptance run `48702741654` berstatus PENDING. Hasil terminal belum tersedia dan tidak boleh diklaim lulus.
- Tindakan berikutnya: baca traceback exact-head `48702741718`; jika Python lulus, lanjutkan pemeriksaan Android compile dan emulator acceptance; setelah itu inspeksi hasil YouTube/media nyata. Tetap jangan membangun APK rilis.



## Checkpoint — 11 Desember 2026 — stabilisasi transisi Chat UI

- Branch tunggal: `test/phase0-live-provider-ui-acceptance-20261210`, PR #90 tetap OPEN / belum merge. Baseline `main` tetap `ce067d4e411948d68f4706f663eed83d253958a3`.
- Perbaikan fixture bootstrap yt-dlp sebelumnya tervalidasi di Engine Tests run `48702741718`: Python syntax/unit tests SUCCESS, 351 tes. Run `48702808729` juga SUCCESS untuk Engine Tests lengkap, termasuk kompilasi Kotlin, JVM, dan sumber instrumentation pada kode sebelum perbaikan UI terakhir.
- Bukti crash UI: artifact emulator run `48701066113`, JUnit `TEST-emulator-5554 - 15-_app-.xml`, test `ChatUiLocalProviderAcceptanceTest#homePromptStreamsFromConfiguredLocalProviderAndPersistsSession` crash pada 11 Desember 2026 sekitar 02:57:30 UTC / 09:57:30 WIB. Logcat: `IllegalArgumentException: measure is called on a deactivated node` saat Compose mengukur `LazyColumn`. Kode sebelumnya mengganti item `guided_empty_state` dengan kumpulan item chat tepat saat pesan pertama masuk.
- Perbaikan kode pada commit `aa24001fe9d139ccf09e35ef1030bb2af6d84c44`: empty-state dipindah ke overlay Box yang terpisah dari LazyColumn; LazyColumn tetap terpasang sepanjang transisi. Spacer atas/bawah diberi key stabil. Ini hipotesis perbaikan berdasarkan stack trace dan diff sumber; belum dianggap lulus sebelum emulator mengulang dan lolos.
- Validasi exact-head commit `aa24001fe9d139ccf09e35ef1030bb2af6d84c44`: Engine Tests run `48703137419` — Python unit tests SUCCESS; Kotlin/JVM/instrumentation-source compile IN PROGRESS ketika checkpoint dibuat. Android Emulator Acceptance run `48703137525` masih PENDING/queued saat checkpoint dibuat.
- Media acquisition pada artifact `48701066113`: yt-dlp terpasang dan versi terdeteksi, tetapi YouTube search ditantang bot-protection dari public CI egress; tidak ada video ID terverifikasi, sehingga download YouTube memang tidak dijalankan. Stock scraper dan Gallery tidak mencatat failure terpisah pada test yang sama; keberhasilan itu hanya bukti emulator x86_64, bukan pengganti validasi YouTube.
- Tidak ada bukti ARM64 fisik baru. Firebase Test Lab/physical acceptance tetap gate terbuka. Fase 0 masih **IN PROGRESS / NOT ACCEPTED**; APK rilis tidak dibangun.
- Tindakan berikutnya: baca hasil terminal run `48703137419` dan `48703137525`; bila crash UI hilang, tetap periksa semua tes dan artefak. Untuk YouTube, butuh jalur pengujian sah dengan akses/cookie pengguna, tanpa menyamarkan bot challenge sebagai sukses. Lanjutkan validasi full prompt → script/scenes → asset → TTS → render → FFprobe → Gallery.



## Checkpoint — 11 Desember 2026 — hasil Chat UI dan konfigurasi DNS emulator

- Baseline `main`: `ce067d4e411948d68f4706f663eed83d253958a3`. Tetap satu branch kerja `test/phase0-live-provider-ui-acceptance-20261210`; PR #90 masih OPEN. Tidak ada merge atau APK rilis.
- Engine Tests run `48703288092` pada head `95c2693f3228b295859a333168957a71e8750255` selesai **SUCCESS**: Python syntax/unit suite (351 tests) dan Android Kotlin/JVM/instrumentation-source compile semuanya lulus.
- Android Emulator Acceptance run `48703288079` pada head yang sama selesai **FAILURE** pada satu test dari tujuh. `ChatUiLocalProviderAcceptanceTest#homePromptStreamsFromConfiguredLocalProviderAndPersistsSession` kini **PASS** (164.018 detik), membuktikan perbaikan LazyColumn/empty-state di commit `aa24001fe9d139ccf09e35ef1030bb2af6d84c44` menutup crash sebelumnya. Tes cleartext policy, bootstrap→render→FFprobe→Gallery, persistensi Gallery setelah app process restart, pemulihan Bridge setelah restart, dan neural TTS→render→Gallery juga **PASS**.
- Kegagalan tersisa di run `48703288079` adalah `MediaAcquisitionAcceptanceTest#liveYtDlpAndStockScraperAssetsAreVisibleInGallery`. Traceback berhenti sebelum binary yt-dlp terpasang: `_get_ytdlp_release_asset → _curl_request → resolve_public_http_target` menolak jawaban DNS untuk `api.github.com` dengan pesan IP non-publik. Karena installer berhenti di sini, run ini belum menguji YouTube search/download dan tidak boleh dilabeli sebagai bot-challenge YouTube. Run emulator sebelumnya `48701066113` berhasil memasang yt-dlp tetapi pencarian YouTube mendapat bot challenge; tidak ada video ID sehingga unduhan tidak dijalankan.
- Pemeriksaan membuktikan `engine/public_network.py` memakai kebijakan fail-closed bila *salah satu* jawaban DNS non-global, dan `engine/egress_proxy.py` menggunakan IP publik hasil resolusi yang dipin untuk koneksi. Kebijakan itu dipertahankan; tidak dilonggarkan untuk membuat tes hijau.
- Perubahan konfigurasi tes pada commit `f3566f0dc6f3f91db5ff47af0cf4b50b62f47e36`: Android emulator runner sekarang dijalankan dengan `-dns-server 8.8.8.8,8.8.4.4`. Tujuannya menghindari resolver bawaan emulator yang menghasilkan jawaban non-publik untuk metadata GitHub, tanpa mengubah kebijakan SSRF aplikasi.
- Validasi exact-head `f3566f0dc6f3f91db5ff47af0cf4b50b62f47e36` saat checkpoint:
  - Engine Tests run `48704836034`: Python syntax/unit suite **SUCCESS**; Kotlin/JVM/instrumentation-source compile masih **IN PROGRESS**.
  - Android Emulator Acceptance run `48704836029`: setup emulator dan unduhan runtime x86_64 sukses; build APK khusus emulator/instrumentation masih **IN PROGRESS**. Belum ada hasil terminal atau bukti bahwa DNS override mengatasi kegagalan.
- Physical ARM64/Firebase Test Lab masih gate terpisah dan belum dijalankan pada head ini. Emulator x86_64 bukan pengganti perangkat fisik.
- Status Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**. Next: periksa hasil terminal kedua run `48704836034` dan `48704836029`; bila emulator berlanjut, pastikan yt-dlp metadata/install lulus, lalu bedakan lagi bot-challenge search dari bootstrap. Setelah itu validasi media nyata, tool-use, pipeline penuh, dan uji perangkat ARM64. Jangan merge PR atau bangun APK rilis sebelum semua gate lulus.



## Handoff — 11 Desember 2026 — lanjutkan ARM64/yt-dlp pada PR #90

- Current branch: test/phase0-live-provider-ui-acceptance-20261210; current head at handoff: 9f1185f83ead4f9c1491dac1c78a2d8958006bac; PR #90 OPEN / UNMERGED. Do not start another branch or merge.
- New patch dd7d276 makes OpenRouter live preflight non-blocking for physical runtime/media suite; 9f1185f fixes local USB ADB runner contract/portability. Read latest LOG_CHECKPOINT.md before editing.
- Exact head Engine run 48712852915: Python 355 tests and shell/Bridge checks SUCCESS; Kotlin/JVM/instrumentation compile in progress at last read. Exact-head emulator run 48712852989 pending. Query run/job status and read final logs; do not infer pass from compile.
- Physical Test Lab run 48712733775 checks Firebase secrets, OpenRouter preflight, Android SDK, and Termux ARM64 bootstrap successfully; debug/test APK build in progress. Continue until Firebase allocation/matrix produces terminal status. If it reports quota/allocation failure, use local no-cost script bash android/scripts/run-physical-device-acceptance.sh on a workstation with one real USB-debug-enabled ARM64 device (API 29+). This session has not executed a real attached phone.
- Re-test live provider only when the preflight selected a verified zero-priced :free tool-capable model; if 429, record live Chat UI test as SKIPPED/NOT VERIFIED, not pass.
- YouTube gap: do not treat yt-dlp version/install or stock image scrape as YouTube pass. Need actual search result ID, download same video, ffprobe QA, media library/workspace copy and Gallery visibility. User-selected app-private Netscape cookie file is read by Python for both search/download. Historical CI bot challenge remains not verified.
- Never create release APK. Debug APK is allowed only as QA input. Phase 0 still IN PROGRESS / NOT ACCEPTED; full production prompt-to-video/restart acceptance also remains open.

## Handoff — 11 Desember 2026 — YouTube cookie probe + physical ARM64 status

- Current single branch / PR: test/phase0-live-provider-ui-acceptance-20261210 / PR #90 OPEN, UNMERGED. Head at handoff c03329c89f910b5c924aca30c982df0b5fc7d28e; main baseline ce067d4e411948d68f4706f663eed83d253958a3.
- Emulator artifact for run 48712737663, artifact ID 16486783370, confirms 6/7 tests passed. FFmpeg/FFprobe/render, TTS, Gallery persistence, Bridge restart and Chat UI pass. Media acquisition test fails only because YouTube returns a sign-in/bot challenge before it can return a validated ID; no YouTube download occurred. Stock scrape/gallery succeeded.
- c03329c adds a safe boolean probe for whether the private YouTube cookie jar is configured, and more accurate diagnostics. It prints no cookie values/path. Exact-head Engine run 48714009411 had Python job SUCCESS; Kotlin compile was still in progress. Emulator run 48714009444 was pending when last checked.
- Firebase run 48712733775 (workflow on dd7d276) passed Firebase credential validation, OpenRouter preflight, SDK, ARM64 bootstrap, debug/test APK build, Google auth and gcloud. Its physical Test Lab command is still IN PROGRESS; no terminal result/quota failure or artifacts. Poll before deciding fallback.
- Local no-cost alternative exists: bash android/scripts/run-physical-device-acceptance.sh. Needs one authorized physical arm64-v8a phone, API >=29, exactly one ADB device, workstation with Java 17/Android SDK. It rejects emulator and collects logcat/JUnit. Current session has no adb/attached handset, so it hasn't been run here.
- To verify YouTube on real hardware, import a Netscape cookies.txt in installed app Settings → Akses YouTube (opsional) → IMPOR COOKIES.TXT. Keep app data when applying debug test update. Never put cookies in repo/log/chat. Then run USB acceptance. Pass requires actual video ID, download of same ID, FFprobe QA and project/library/Gallery verification. If challenge persists even with cookie probe true, treat as upstream rejection, not pass.
- Release APK remains deferred. Fase 0 IN PROGRESS / NOT ACCEPTED; don't merge until all acceptance gates have evidence.

## 11 Desember 2026 — perbaikan fragmen duplikat pada tes akuisisi YouTube (PR #90)

- Exact-head Engine run `48714009411` pada commit `c03329c89f910b5c924aca30c982df0b5fc7d28e` berakhir FAILURE pada `:app:compileDebugAndroidTestKotlin`; tes Python/Bridge/shell di run yang sama SUCCESS.
- Diagnostik compiler menunjuk `MediaAcquisitionAcceptanceTest.kt:442-465` dengan `Expecting a top level declaration`. Pemeriksaan sumber membuktikan class sudah tertutup secara valid pada baris 300, tetapi fragmen kedua dari tes yang sama tertempel mulai baris 301 (` }HOME/ContentStudio...`) sampai akhir file. Ini kesalahan struktur sumber, bukan kegagalan YouTube runtime.
- Commit perbaikan `797e6d4019b7207215a3ca689dbf82563c36bc01` (`fix(test): remove duplicated yt-dlp acceptance fragment`) memangkas file ke satu implementasi lengkap, memverifikasi ulang isi file berakhir pada penutupan class tanpa fragmen yatim; blob baru `84711347986145ac85fd7e3a9440a0ebd6fa6f52`.
- Exact-head validasi commit `797e6d4`: Engine run `48714381259` IN PROGRESS; Emulator Acceptance run `48714381241` PENDING saat checkpoint dibuat. Jangan klaim lulus sebelum hasil terminal dan log diperiksa.
- Physical Firebase run `48712733775` masih pada langkah `Run acceptance suite on a physical Android device`; seluruh prasyarat, bootstrap ARM64, build debug/instrumentation APK, autentikasi Google Cloud, dan setup gcloud sudah SUCCESS. Belum tersedia hasil matrix/JUnit/artifact; tidak ada error Firebase quota yang terkonfirmasi. Run ini memakai source workflow `dd7d276`, bukan head PR terbaru.
- Bukti YouTube aktual masih NOT VERIFIED: emulator lama berhasil memasang yt-dlp, tetapi YouTube menampilkan bot/sign-in challenge dan tidak menghasilkan video ID; karena itu unduhan ID yang sama belum berjalan. Stock scraper, FFmpeg/FFprobe, TTS, Gallery, render, dan restart sudah lulus pada run emulator sebelumnya, namun bukan bukti YouTube PASS atau ARM64 fisik.
- Firebase fallback tanpa biaya tetap `android/scripts/run-physical-device-acceptance.sh`: satu handset fisik ADB-otorisasi, ABI `arm64-v8a`, bukan emulator, API >=29. Script dan shell contract telah lolos CI; eksekusi handset lokal belum tersedia dari runner sesi ini. Bila Firebase gagal alokasi/kuota, gunakan jalur USB ini pada workstation dengan handset nyata.
- Fase 0 tetap **IN PROGRESS / NOT ACCEPTED**; PR #90 OPEN / UNMERGED; branch kerja tunggal dipertahankan; tidak membuat APK rilis, tidak merge.

### Next actions
1. Periksa terminal Engine run `48714381259` dan Emulator run `48714381241` untuk exact head `797e6d4`; perbaiki hanya error yang muncul.
2. Pantau Firebase run `48712733775` hingga terminal; simpan JUnit/logcat/artifact. Jika gagal quota/alokasi, aktifkan runner USB fisik.
3. Lanjutkan YouTube pada jaringan sah yang tidak terkena challenge: impor cookie Netscape hanya lewat Settings (jangan upload ke repo/chat/log), verifikasi search menghasilkan ID 11 karakter, unduh URL ID yang sama, FFprobe QA, project assets, Library, dan Gallery. Jangan mengubah challenge/skip menjadi PASS.
4. Setelah ada bukti ARM64, ulangi pengujian akuisisi YouTube di ARM64 fisik; emulator x86_64 tidak menggantikannya.


## 11 December 2026 — exact-head CI and physical ARM64 continuation (PR #90)

- Repository: `vinzhy80/Ghjs`; product baseline remains `main@ce067d4e411948d68f4706f663eed83d253958a3`. The only active integration branch is `test/phase0-live-provider-ui-acceptance-20261210`; PR #90 remains OPEN / UNMERGED. Current head for this checkpoint: `d9dbf3822839187102148da09b3e54de1a64f360`.
- Exact-head Engine Tests run `48715024146` completed SUCCESS. Python syntax/unit tests: **356 passed**; Node/Bridge contract tests: **97/97 passed**; Android production Kotlin compile, JVM unit tests, and instrumentation-source compilation: **SUCCESS**. This is source/compile evidence, not execution on a handset and not a release build.
- Physical workflow `48715016647` on the same head: Firebase credentials/target validation, zero-cost provider availability preflight, Android SDK setup, and Termux ARM64 bootstrap download completed SUCCESS. At checkpoint time, only the QA debug + instrumentation APK build was IN PROGRESS; Google Cloud authentication, gcloud setup, and physical Test Lab execution had not started. No ARM64 device has yet been allocated and there is no physical JUnit/logcat result from this run.
- Emulator run `48714542346` is still executing its x86_64 instrumentation suite on an earlier source head; its live-provider test was a manual-opt-in skip. The exact-head emulator run `48715024240` is queued/PENDING behind the active run. Neither status is an exact-head runtime pass.
- YouTube acceptance remains strict: yt-dlp must return a valid 11-character video ID; the test must download that same ID, pass FFprobe QA, retain the output in the project assets and media library, and show it in Gallery. The previously inspected emulator evidence `48712737663` passed 6 of 7 tests but failed YouTube search because YouTube returned a bot/sign-in challenge; no video ID was returned, so no video download was attempted. This remains NOT VERIFIED/FAILED, not a pass.
- The Settings cookie import path is present and connected: Settings → Akses YouTube (opsional) → IMPOR COOKIES.TXT. It accepts a user-selected Netscape file, validates a bounded format, stores it under the private Termux HOME with owner-only permissions, and does not log or upload cookie values. No user cookie has been provisioned into the CI/Firebase run. Never request or transmit cookie contents through chat, GitHub, or logs.
- The previous Termux Python Scudo abort is treated as a runtime defect, not a YouTube challenge. The current proxy teardown change lets handler threads own their sockets and adds lifecycle regressions; exact-head Engine Tests pass, but the new runtime mitigation is still awaiting emulator/device instrumentation evidence.
- No-cost local alternative remains `bash android/scripts/run-physical-device-acceptance.sh`. It requires a workstation with Android SDK/Platform Tools, Java 17, one authorized physical `arm64-v8a` handset (API 29+), and preserves app data when run as documented. This ChatGPT-hosted session has no attached handset/ADB device, so it cannot truthfully claim to have executed that USB lane.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Phase 1 is not authorized. PR #90 is not merged. No release APK has been built or signed.

### Next actions

1. Continue run `48715016647` to terminal; capture the Firebase matrix outcome and inspect archived raw JUnit/logcat/video artifacts. If Firebase reports quota/allocation failure, stop retrying that service and use the documented USB ARM64 lane on a workstation with a real handset.
2. Allow the queued exact-head emulator run `48715024240` to execute after the prior instrumentation run; inspect the complete JUnit/logcat rather than relying on workflow status alone.
3. On a retained-data physical test app, import the user's own Netscape cookie file through Settings (never send it to CI or GitHub), then rerun YouTube search → same-ID download → FFprobe → project/library/Gallery. A challenge or missing video ID remains failure.
4. Continue the end-to-end user flow acceptance across Chat UI, sequential Master CLI calls, scene/assets assignment, TTS mastering, FFmpeg/FFprobe, Gallery, playback/delete, and restart recovery. Do not merge or package a release APK until each remaining gate has evidence.


## Handoff — 11 Desember 2026 — Firebase collector c774317

- Current PR #90 branch test/phase0-live-provider-ui-acceptance-20261210, head c774317e3543ff9d7fe1251932e78fcc0ea59e4b; OPEN / UNMERGED. Main unchanged at ce067d4e411948d68f4706f663eed83d253958a3.
- Commit c774317 fixes the raw Firebase GCS collector: mkdir -p artifacts/firebase-test-lab-results before gcloud storage cp. Python contract asserts ordering.
- Previous Firebase run 48715016647 allocated a real akita Android 35 and ended 6 pass, 1 fail, 1 skipped (not quota limit). Collector failed due missing destination directory; artifact 16487907162 contains the exact copy error plus Firebase matrix ID matrix-34ozloclftg9j and raw GCS URI.
- New physical run 48716464778 is running on c774317 and will collect JUnit/raw GCS evidence. At checkpoint, Engine Tests 48716472364 passed; Emulator 48716472375 still running.
- Emulator run 48714542346 shows 6/7 pass, one media failure. Diagnostic: YTDLP_COOKIES_AVAILABLE=no. YouTube search bot/sign-in challenge, no video ID/download. Wikimedia stock and Gallery pass.
- Physical acceptance test test01 explicitly checks Android arm64-v8a and Termux uname/dpkg aarch64. Confirm its JUnit result in the new Firebase artifact.
- For YouTube with user session, use own Netscape cookies through Settings → Akses YouTube (opsional) → IMPOR COOKIES.TXT. Never send cookies through chat/GitHub/logs. Same signing debug install and clearPackageData=false preserve the cookie store.
- Local free ARM64 path: bash android/scripts/run-physical-device-acceptance.sh. Needs one authorized physical arm64-v8a phone, API >=29, exactly one ADB device, workstation with Java 17/Android SDK. Current session has no adb/attached handset.
- Firebase Spark allows up to 5 physical executions/day; avoid rerunning Test Lab after c774 unless raw result collection or an actual code fix warrants it. Developer Device Platform is paid and preview, Firebase Test Lab shutdown scheduled 2027-09-30.
- No release APK, no merge, Fase 0 NOT ACCEPTED. After c774 JUnit, use local USB for cookie-backed YouTube test and verify search → same ID download → FFprobe → workspace/library/Gallery.

## Handoff update — 11 December 2026 — after Firebase evidence archive repair

- PR #90 remains the only active integration branch: `test/phase0-live-provider-ui-acceptance-20261210`, OPEN / UNMERGED. Current source head at handoff: `135ef014bc01017fb192f2c097c4d73078fac7a8`; main baseline remains `ce067d4e411948d68f4706f663eed83d253958a3`.
- Emulator run `48717199102` on c4802965: 6/7 passed; sole failure was YouTube bot challenge with no app-private cookie, no valid video ID, and no download. Wikimedia stock/Gallery, TTS, FFmpeg/FFprobe, Chat local-provider and restart acceptance passed in that emulator run only.
- Physical Firebase run `48716464778` allocated real akita-35 and reported Application crashed (matrix `matrix-2biyicrbnm1x1`, exit 10). Raw GCS copy succeeded; GitHub artifact upload failed because the timestamp directory contains a colon. The JUnit/logcat exist in GCS/runner evidence but were not uploaded as an artifact, so the physical crash root cause is not known yet.
- Fix commit `884807a79235bb0eec1b30a636a45ee38e609819`: archive raw Firebase evidence into one safe-named `artifacts/firebase-test-lab-results.tar.gz` and record archive exit. Test commit `135ef014bc01017fb192f2c097c4d73078fac7a8`: contract test ensures the safe archive is uploaded and raw colon-containing directory is excluded.
- Post-fix workflows to inspect: physical Firebase push run `48722531633`; Engine PR run `48722554216`; emulator run `48722536816`. Python/unit/shell/Bridge checks in Engine PR run passed; Android Kotlin/JVM source compile still running at last query. Physical Firebase run passed credentials/provider preflight/SDK/ARM64 bootstrap and was building QA APKs; actual device invocation not yet reached. Emulator was building. Do not assume terminal success.
- User's YouTube cookies remain private and user-owned. Import only through Settings → Akses YouTube (opsional) → IMPOR COOKIES.TXT on the retained-data handset; never transmit to chat, repository, GitHub secrets or logs. YouTube gate must prove search ID → download same ID → FFprobe QA → project/workspace → library → Gallery on ARM64.
- No ADB-connected phone is available in this session. For no-cost ARM64: run `bash android/scripts/run-physical-device-acceptance.sh` from a workstation with exactly one authorized real ARM64 phone, Android API >=29, Java17 and Android SDK.
- Current status: Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 blocked; no release APK; no merge. Continue with physical run artifact/JUnit diagnosis, exact-head CI, cookie-backed YouTube test, then complete consumer workflow including Chat/tool loop, project/scripts/scenes, stock assets, TTS, render, Gallery/playback/delete and restart recovery.

## Handoff — 11 December 2026 — ARM64 crash is now evidenced

- Current PR #90 remains OPEN / UNMERGED. Single branch `test/phase0-live-provider-ui-acceptance-20261210`; current head before this handoff append: `2f23dcb5f333505cc53c0c21dde7a48b603729c0`; main baseline `ce067d4e411948d68f4706f663eed83d253958a3`. No merge, no release APK.
- Physical Firebase run `48722531633` on Pixel 9 / akita Android 15 / ARM64. Artifact `16491940855` uploaded successfully after safe archive fix; Firebase raw result copy and tar archive exit 0. JUnit 8 tests, 1 failure, 1 skipped, 0 errors (six pass).
- Physical passes: local Chat UI + Master CLI workflow/persisted session; loopback cleartext security policy; ARM64 bootstrap + real render/FFmpeg/FFprobe + Gallery and MediaStore publish; app restart persistence; Bridge restart recovery; neural TTS muxed into real render and Gallery.
- Physical failing test: YouTube/media acquisition. Exact device logcat confirms Termux `python3` process PID 4386 running `python3 engine/media_fetcher.py search ... --source ytdlp` emitted Scudo corrupted chunk header followed by SIGABRT 6 at 21:52:20.945; exit 134. Backtrace native frames #06–#11 point into app-private `libpython3.14.so`, with bionic Scudo reporting the allocator corruption. Immediately beforehand yt-dlp's output logged YouTube's bot/sign-in challenge. Do not assume upstream challenge caused the heap corruption; root cause remains to be isolated.
- Because search did not produce a verified YouTube ID, no YouTube same-ID download, FFprobe QA, project copy or library/Gallery validation occurred.
- OpenRouter live test is skipped: physical preflight JSON status `RATE_LIMITED`, reason `OpenRouter HTTP 429: Provider returned error`. Local mock-provider Chat UI pass does not prove remote OpenRouter works or that a free tool-capable model remains usable.
- Emulator run `48723294770`: 6/7 tests pass; sole failure is YouTube bot challenge due to no private cookie file in CI. No Scudo/SIGABRT marker in emulator logcat. Engine run `48723294749`: Python/unit/shell/Bridge and Kotlin/JVM/instrumentation-source compile SUCCESS. 357 Python tests passed on the earlier exact test head.
- Cookie support was code-audited: Settings stores a validated Netscape jar in private Termux HOME with 0600 permissions; engine process uses the same HOME. Never upload cookies to CI, repository, issue, logs, or chat. Actual cookie-backed acquisition requires retained-data ARM64 handset and user-owned private import.
- No locally attached ADB handset exists in this work session. Free local ARM64 runner: `android/scripts/run-physical-device-acceptance.sh`.
- Remaining gates in order: (1) reproduce/fix Python3.14 Scudo corruption in yt-dlp search/proxy/teardown; (2) rerun exact Engine/Kotlin + one Firebase ARM64 and inspect new tombstone/JUnit; (3) cookie-backed YouTube valid-ID → same-ID download → FFprobe → project/library/Gallery on retained-data device; (4) recover OpenRouter free provider after 429 and pass real Home/Chat/tool UI test; (5) broaden production UI regression for settings/provider errors, uploads, asset replacement/deletion, render retry/cancel/recovery, Gallery playback/export/delete, restart, multiple OEM/API levels and long renders.
- Phase 0 **IN PROGRESS / NOT ACCEPTED**; Phase 1 unauthorized; PR merge/release APK deferred.
