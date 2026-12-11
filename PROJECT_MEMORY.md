# Content Studio — Shared Project Memory

> Canonical cross-session context for AI agents working on this repository. Read this before planning, editing, reviewing, or reporting progress.

## Project identity and objective

- Repository: `vinzhy80/Ghjs`
- Product: **Content Studio**. Do not conflate it with NCS, NDS, or JDS; those are separate projects unless the owner explicitly links them.
- Goal: make Content Studio a reliable, usable AI content-creation platform with complete, coherent workflows—not merely a collection of screens or a successful APK build.
- Product readiness means the important user journeys work end to end, failures are handled honestly, data persists correctly, and regression/security checks pass.
- Scope is content creation across formats (video, images, text) and workflows. Do not narrow the product to documentary production.
- Free-first is a core requirement: no mandatory paid API dependency and no automatic fallback that can incur charges. Any free provider/model claim must be verified and have limits documented.
- Never expose API keys or secrets in source, APK assets, URLs, commits, or logs.
- Mobile-first usability is required, including mid-range Android devices. Do not require a local LLM on the phone.
- APK build is not a priority or a readiness metric. Do not start or prioritize packaging while core workflows remain unreliable; do not build an APK unless explicitly authorized after readiness gates.
- Prefer open-source, portable components and avoid unnecessary vendor lock-in.

## Active owner authorization — 9 December 2026

- The owner has explicitly superseded the previous audit-only instruction: Phase 0 now includes autonomous source-code remediation, regression tests, CI validation, PR review/merge, and durable documentation updates.
- This authorization is limited to Phase 0 and its existing acceptance criteria. Phase 1 remains unauthorized.
- Do not prioritize APK packaging while core workflows and physical-device acceptance remain open.
- Owner direction (9 December 2026): retire all numeric phase-progress, audit-completion, and product-readiness scores. Never calculate, repeat, or replace them with another percentage. Report only phase state, verified changes, exact test outcomes, and open acceptance gates.
- Do not repeat audits or report invented progress percentages. Continue from the latest mainline checkpoint and use concrete commit/test/acceptance evidence.

## Non-negotiable execution rules

1. Start every session by reading this file, `SESSION_HANDOFF.md`, root `AGENTS.md`, the current `ROADMAP.md` branch, and the latest Phase 0 audit report. Then inspect GitHub's current branch heads/commits; never assume a remembered SHA is still current.
2. Work only in Phase 0 until its acceptance criteria pass. The owner explicitly authorized Phase 0 implementation/remediation, regression tests, CI, and integration of verified fixes; proceed autonomously within that scope. Do not begin Phase 1 until Phase 0 is accepted and the owner explicitly confirms separately.
3. Phase 0 is not audit-only anymore: fix confirmed blockers in product source, add targeted regression tests, run exact-head CI, and integrate one non-overlapping remediation stream at a time. Record evidence and remaining runtime/device limitations. Do not re-audit already verified code without a concrete reason.
4. Push durable progress to GitHub. A progress claim is not complete until the corresponding evidence/documentation is committed and verified on the intended branch.
5. Update roadmap status only when a deliverable has actually been completed and verified. Do not use numeric progress or scorecards.
6. Distinguish static source review, automated tests, runtime/device tests, provider/API tests, and end-to-end tests. Never imply one proves another.
7. Do not mark a finding fixed until the relevant regression test and workflow verification pass. Do not mark a phase complete until all acceptance criteria pass and the owner approves closure.
8. Preserve work on divergent branches and open PRs. Compare unique commits and changed files before merge or deletion. A branch name does not grant phase authorization.
9. Avoid repeated audits of already-covered code. Read the current audit report and append only new evidence, corrections, or newly inspected workflows. Keep finding IDs unique and cross-reference duplicates.
10. Do not use numeric percentages or scorecards for progress, audit completion, or product readiness. Report concrete commits, merged fixes, exact test results, acceptance gates, and blockers.
11. No fabricated test results, source references, provider availability, completed work, or successful operations.
12. Keep the user informed in Indonesian with concise, factual updates. Do the work rather than sending status-only replies.

## Product constraints and baseline preferences

- No paid API as a required dependency; free access paths must be real and verified.
- No API keys embedded in app/source or printed in logs.
- Mid-range Android compatibility; avoid heavy on-device processing and local LLM requirements.
- Current remembered architecture baseline from project specifications: TypeScript/Next.js PWA direction; Supabase PostgreSQL/Auth/RLS; Cloudflare Pages or Vercel; Python + FFmpeg render worker; Gemini free tier as a candidate primary provider with compatible free alternatives; Edge TTS; free stock sources such as Pexels/Pixabay. Treat these as historical design preferences, not proof that the current repository implements or verifies them. Recheck actual files and current provider terms before relying on them.
- AI provider routing must be capability-aware and fail closed when price, quota, model capability, or provider status is unknown.
- Workflow quality matters more than adding features: UI → Bridge/API → engine/backend → provider/worker → validated output → persistence.

## Current repository governance — revalidated 2026-12-09

- `main` is the sole product baseline. Latest verified product-source merge: PR #78, `0cdf14e6f444caaba49cd32bf9d40b256b89222b`; subsequent main commits in this checkpoint are documentation-only.
- Official roadmap: branch `docs/content-studio-roadmap`, file `ROADMAP.md`.
- Phase 0 audit evidence: branch `phase-0/audit-progress`, file `docs/audit/PHASE-0-AUDIT-PROGRESS-2026-12-07.md`.
- PR #69–#78 are merged. Current PR search reports 0 open PRs. The repository has numerous archived/stacked refs; do not delete or merge them wholesale. Reconcile unique patches, dependencies, and evidence first.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Phase 1 remains unauthorized. APK packaging remains deferred.
- Numeric progress, audit-completion, and readiness scorecards are retired. The only valid status is evidence-based acceptance state.

## Confirmed audit finding range and key open risks (source review only)

The audit report is authoritative for details, code evidence, and all finding IDs. The latest integrated source-remediation record is AUD-145; physical-device and provider-live acceptance remain open. Earlier recorded risks include:
- Workspace/path containment: copy-to-workspace target directory and audio mastering input path require canonical containment checks.
- Bootstrap archive extraction: path/symlink containment, ZIP entry count and expanded-size limits, and fail-closed required symlink handling.
- Media QA/download: QA can report success with incomplete probe results; concurrent downloads can select another job's file or report success without an artifact.
- Provider routing/quota: unknown quota/provider state must not be treated as available; model capabilities and free eligibility need evidence.
- Persistence: settings, memory, and other state mutations must not report success when durable storage failed.
- Render/TTS: final outputs need media-type-specific FFprobe validation before success.
- Uploads: extension allowlisting alone is not content validation.
These are audit leads, not proof that each remains present on the latest main. Revalidate against the current baseline before proposing fixes. No runtime PoC should be claimed unless actually performed.

## Definition of done for a user workflow

For every core workflow, document and verify:
1. User entry point and UI state transitions.
2. Request contract and validation.
3. Bridge/API handler and authentication/authorization.
4. Engine/backend function and dependencies.
5. Provider/worker call, timeout, retry, cancellation, and error handling.
6. Output existence, type, integrity, and quality validation.
7. Persistence, history, and restart recovery.
8. User-visible success/error/empty/loading states.
9. Unit/integration/regression tests and runtime/E2E evidence where applicable.

## Required session closeout

Before ending a work session, update `SESSION_HANDOFF.md` with:
- Date and exact baseline/working branch + commit SHA.
- What was inspected or changed (and what was not changed).
- Findings added/updated, with IDs and evidence location.
- Tests actually run and exact results; list tests not run.
- Current phase status and concrete acceptance evidence; do not report percentages or scores.
- Remaining blockers and the next concrete action.
- Commit SHA(s) for all pushed changes.

Do not overwrite history: append dated entries to the session log section of `SESSION_HANDOFF.md`.

## Current verified checkpoint — 2026-12-08 07:xx WIB

- Current `main` HEAD: `3878a15c1f8590dc5a6ae7cd0aecd6f02f5b9c80`. Its parent chain after the latest code-bearing baseline contains documentation-only commits; compare `a3c24864851aad70155d4c580ac560daf840bb52..3878a15c1f8590dc5a6ae7cd0aecd6f02f5b9c80` reports 9 commits and only `AGENTS.md`, `PROJECT_MEMORY.md`, `README.md`, and `SESSION_HANDOFF.md` changed.
- Latest code-bearing main baseline used by CI: `a3c24864851aad70155d4c580ac560daf840bb52`. GitHub Actions `Engine Tests` run `47639290315` completed successfully: Python compile + unittest discovery, Bridge/auth JS syntax + node test, and Android Kotlin compile (`:app:compileDebugKotlin`, no APK). This is CI evidence, not device/E2E/provider-live proof.
- Official roadmap branch `docs/content-studio-roadmap`, latest commit `4ff16ffc46f8d5603c988f22100ef7d207f28c78`; Phase 0 remains IN PROGRESS at **retired numeric progress tracking**. The scorecard's UI mapping credit is 12/12; test inventory remains 7/8. Phase 1–7 remain NOT STARTED; Phase 1 is not authorized.
- Phase 0 audit branch `phase-0/audit-progress`, latest commit `fa59f1e6c604c79ba6ab4ed235d4c2bffb04ab7f`. Findings through AUD-115 remain recorded; AUD-116 is the OpenRouter refresh bug where live refresh checks prompt price but not completion price. Evidence for OpenRouter capability claims is cross-referenced to AUD-100; evidence for Extensions AUD-96/AUD-97 remains separate. Avoid duplicate finding IDs.
- Latest work in this session was documentation/source audit only. No product source was changed, no test was executed from this session, no provider live request or credential was used, no PR was merged, and no APK was built. CI result above is a previously completed GitHub Actions run.
- Next audit action: continue reconciling project metadata save/load and render artifact validation against the current source baseline, then complete end-to-end route-to-output-to-persistence maps and remaining Phase 0 acceptance criteria. Do not start Phase 1 until the owner approves after Phase 0 review.

## Latest verified checkpoint — 2026-12-08

- Current product baseline `main` HEAD before this checkpoint update: `4b8bbefb082f6623f086907cc5069f05e810edd9`; no product source changes were made during the audit work recorded below.
- Latest Phase 0 audit report: `phase-0/audit-progress:docs/audit/PHASE-0-AUDIT-PROGRESS-2026-12-07.md`, commit `c759e08b56fc2dcbf4372e2e8feebad423035a50`, report Sections 55–59. Latest additional finding IDs: AUD-113 (render job state not durable across Bridge restart), AUD-114 (Android render polling ignores request failures and can remain stuck), AUD-115 (corrupt/unreadable project.json silently falls back to empty project state). P0-062, P0-065, and P0-066 received evidence addenda rather than duplicate IDs.
- Earlier findings AUD-110–AUD-112 remain in the same report.
- Latest handoff update: commit `9a2c56cc14c91db0571df25514f4fc16291c8146` on `main`; read its latest dated session log for detailed work, evidence, and next steps.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED and is not complete. Phase 1 remains NOT STARTED and unauthorized. No production source changes, runtime/device/E2E tests, or APK build were performed in this audit continuation.
- Draft PR #1 and #2 remain open/draft at last recheck; no merge or branch deletion was performed.

## Cross-session reconciliation addendum — 2026-12-08 07:25 WIB

- Latest main HEAD at start of this addendum: `9177c26f70bed71eebc33f4ada087814437bf38e`; compare from code-bearing `a3c24864851aad70155d4c580ac560daf840bb52` showed only documentation files changed after the CI baseline. Do not treat documentation-only HEAD commits as source-code validation.
- Latest handoff commit: `f75abee7b1155125095bab0bf82b6356caa265a4` on `main`.
- Latest audit branch head: `c759e08b56fc2dcbf4372e2e8feebad423035a50` (Sections 55–59, including render/TTS final artifact gaps, render polling/recovery, project metadata corruption, and test inventory). Latest roadmap branch head: `4ff16ffc46f8d5603c988f22100ef7d207f28c78`.
- Provider audit: unique new finding AUD-116 concerns OpenRouter refresh checking prompt price but not completion price. OpenRouter Free Router capability evidence is part of existing AUD-100; do not duplicate it. Extensions AUD-96 and AUD-97 are separate UI error-state findings.
- CI run `47639290315` on source tree `a3c24864851aad70155d4c580ac560daf840bb52` passed the configured Python/unit, Bridge/auth JavaScript, and Kotlin compile jobs. It does not prove device runtime, provider live, media validation, or E2E.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED weighted audit deliverables**, IN PROGRESS. Phase 1–7 remain NOT STARTED; Phase 1 unauthorized. No source code changed, no test was executed by this session, no provider credential/live call was used, no PR merged, and no APK built.
### Final cross-reference refresh — 2026-12-08
- Latest official roadmap commit: `3cbda9f10a44436bf838dac7274ba483b4cfe908` on `docs/content-studio-roadmap`; it now references the latest audit Sections 58–59 and report commit `c759e08b56fc2dcbf4372e2e8feebad423035a50`.
- Latest handoff commit: `a2d776871e41a75f2f6f6c48377374da9e165e6e` on `main`.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED, IN PROGRESS; Phase 1 remains NOT STARTED and unauthorized. CI run `47639290315` is the latest verified baseline evidence recorded here; it does not close runtime/device/provider/E2E gaps.

## Latest audit checkpoint — 2026-12-08

- Phase 0 status: IN PROGRESS / NOT ACCEPTED (retired numeric progress tracking)**, measured only as weighted audit deliverable completion. This is not a product readiness score.
- New finding AUD-117 (P1): CLI project metadata mutators ignore the boolean persistence result from `write_project_json()` and may return success / emit UI sync after a failed write. Source-level only; no fault injection or tests executed.
- Evidence: `docs/audit/PHASE-0-PERSISTENCE-RENDER-CONTRACT-2026-12-08.md` on branch `phase-0/audit-progress`, commit `15f1423c44861726aa0528c24195e75b5f759dc5`.
- Roadmap updated on `docs/content-studio-roadmap`, commit `c4cff48c4df5fe7b04c14d73b2e274898664b00c`.
- Session handoff updated on `main`, commit `9b069a33a570a44d62a355aebba257dd5f288d5b`.
- No production code change, no tests run, no live provider call, no PR merge, and no APK build. Phase 1 remains NOT STARTED pending Phase 0 completion and explicit owner approval.

## Latest audit checkpoint — 2026-12-08 (render artifact isolation)

- Phase 0 remains IN PROGRESS / NOT ACCEPTED (retired numeric progress tracking)**, weighted audit deliverable completion only; not product readiness.
- New source-level finding **AUD-118 (P1)**: Bridge render writes directly to final MP4 in `renders/`; failed FFmpeg mux can leave a partial MP4 because failure cleanup removes only `.tmp_render`. Gallery scans `renders/` as finished output based on directory/extension, without job-status or FFprobe validation.
- Audit report Section 61 commit: `ff7704012e9a630750e0d89b50f3b30f0416026e` on `phase-0/audit-progress`.
- Supplemental evidence commit: `1682558678fc3de49bf6cd94a569e41d10ad0997`. Roadmap commit: `7dac80e13707fbdc3febd2d2b443b2540847e65d`.
- Session handoff commit: `d10d81ac31151b0f6d8e5f9df9d40054ffaeb617`.
- No production source changed; no tests or runtime fault injection executed; no PR merge, provider live call, or APK build. Continue Phase 0 only; do not begin Phase 1 without explicit approval.

## Continuation checkpoint — 2026-12-08 (workspace/render audit)

- Phase 0 audit Section 62 was appended at `phase-0/audit-progress` commit `3dc1196df16ce95a0ace624f3c07335890696ed7`; it adds source evidence for existing AUD-115, AUD-117, AUD-118, and AUD-113. No duplicate finding IDs.
- Official roadmap update: `docs/content-studio-roadmap` commit `7a6029343518b42dc9b3e178a071c92d94300696`.
- Session handoff update on `main`: commit `dbdfb6a77a13cc94007837206d07524cbfd4d886`.
- Source blobs inspected: `engine/studio_cli.py` `5640dd7e0d43e2e7e4459e3b578a558b2fadba7a`; `android/app/src/main/assets/studio-bridge.js` `6ff7fd27cef1996a8b4deb08276536047c804fff`.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED (audit deliverable completion only). No production source changes, tests, fault injection, device/E2E, provider live call, PR merge, or APK build. Phase 1 remains NOT STARTED and unauthorized.
- Next action: consolidate Phase 0 acceptance matrix and identify deterministic audit-only tests that can be run without changing production behavior.
## 2026-12-08 checkpoint — CI PR review
- Recorded Section 63 in audit report commit 05acc0ff375b2c1fb03de4f60c666ad6698065c0 on `phase-0/audit-progress`.
- Roadmap update commit 21409ccdedea2e7371d7e8c99ad39cedad847f00 on `docs/content-studio-roadmap`; handoff update commit f03b578570c94cffcf49520dc6bf2eaa707f9108 on `main`.
- PR #2 Quality Gates pass on stale head `359462d329720ab262c7825b908d7168f27c2657` (runs 47605371491 and 47605368582), but PR is DRAFT and diverged from current main 120 ahead / 153 behind. Main HEAD `311b2b40a08cac541e2e6d0dc0e7f7d5bc743032` has no detected CI run/status. Do not merge PR #2 or count its tests as main acceptance.
- Remaining acceptance: fault injection for corrupt project JSON/atomic write; render partial-output, FFprobe and metadata failures; Android Kotlin compile on current candidate SHA; Android device/UI and full render E2E; provider live verification.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; no production source change, merge, or APK build. Phase 1 remains NOT STARTED.
## Main baseline CI checkpoint — 2026-12-08
- Audit Section 64 commit 51273ece312588d922a26ea2ebf1b77bc140984f on `phase-0/audit-progress`; roadmap commit 1bdb2fbf50ade46b54a35b446d2f98ff9ad9901b; handoff commit e86d6555f5faaf4a6398f6b1c4c2e3c4496216ab.
- Main CI trigger commit `249da70c23a58d6528d88b9940d4d7cb9c164992`, run `47957563895`. Python compile/unit tests and Bridge/auth Node checks PASS. Android Kotlin compile remains IN_PROGRESS at checkpoint.
- No APK packaging; Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 remains NOT STARTED.
## 2026-12-08 — Main CI baseline complete
- Audit Section 65 commit 9f861d10320aefa728229d3775245e2796d4eba7 on `phase-0/audit-progress`; roadmap commit 9113ba161371b0a853ce0393a5de77bc48d8e266; handoff commit 367982dfc3db838c2927916245d11a80941c3270.
- Run `47957563895` SUCCESS on main SHA `249da70c23a58d6528d88b9940d4d7cb9c164992`: Python compile/unit tests, Node Bridge syntax/auth tests, Android Kotlin compile all PASS. No APK packaging.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; outstanding: Android device/UI and full E2E, FFmpeg/FFprobe and persistence fault injection, provider live verification, full acceptance closure. Phase 1 NOT STARTED.
## 2026-12-08 — Phase 0 candidate: workspace persistence and render publication
- Created clean candidate branch `phase-0/fix-project-json-fail-closed` from main and opened Draft PR #3 targeting main: https://github.com/vinzhy80/Ghjs/pull/3. Do not merge until all required checks and Phase 0 acceptance gates are complete.
- Candidate head at checkpoint: `1a127b1c48a9daabf0b60c62fec8fc2c6cdea791`.
- Python CLI now fails closed on malformed/non-object existing project metadata and refuses to overwrite it. Android Bridge uses strict JSON object validation and atomic temp-file + fsync + rename writes. Workspace listing initializes genuinely missing legacy metadata but reports corrupt metadata as `project_error` rather than fabricating an empty project.
- Render output is written inside `.tmp_render`, validated with FFprobe for a video stream, positive duration, and exact target dimensions, then renamed atomically into `renders/`. If metadata persistence fails after publication, the final MP4 is removed. No partial final MP4 should be exposed as a completed render.
- Added 5 Python project metadata tests and 14 Node Bridge/render tests; expanded CI to run all Node test suites. On CI run `47959469078` at candidate head, Python compile + 54 Python tests + Node syntax/auth + 14 Node tests PASS. Android Kotlin compile is still IN_PROGRESS; do not claim full CI success until it completes.
- PR #3 is DRAFT and not merged. No production changes have landed on main. Phase 0 remains IN PROGRESS / NOT ACCEPTED until merge/acceptance evidence; Phase 1 NOT STARTED. No APK packaging.
- Still outstanding: Android device/UI and full workflow E2E; real Android FFmpeg/FFprobe validation (current tests use deterministic fake binaries); durable render-job state/recovery after Bridge restart; free-provider live availability and end-to-end AI flow; remaining Phase 0 acceptance closure.

## 2026-12-08 — Phase 0 continuation: durable render job recovery
- Extended Draft PR #3 on `phase-0/fix-project-json-fail-closed`; latest candidate head at checkpoint: `a641fe70a83f4508cf5d9c4846f93fa66d703dda`.
- Bridge now persists render job snapshots to `.contentstudio/render-jobs.json` using a unique temporary file, fsync, and atomic rename. Progress/status changes are persisted through a tracked job object. On Bridge startup, any job left in `running` is restored as `interrupted` with a clear message; completed/error job state remains available to the status endpoint.
- Added regression coverage for progress persistence and restart recovery. Latest CI run `47959973952`: Python job SUCCESS (compile + 54 tests; Node syntax/auth + 15 Node tests), Android Kotlin compile still IN_PROGRESS at checkpoint.
- PR #3 remains DRAFT and unmerged; current branch is a candidate only. Phase 0 remains IN PROGRESS / NOT ACCEPTED until complete acceptance evidence. Phase 1 NOT STARTED. No APK packaging.
- Remaining: confirm Kotlin compile on latest head; review and update PR #3; real Android FFmpeg/FFprobe integration; Android device/UI and complete workflow E2E; live free-provider verification; full Phase 0 acceptance closure.

## 2026-12-08 — Phase 0 PR synchronized with main
- Merged latest main into candidate branch using a two-parent merge commit (candidate remains unmerged into main): PR #3 head `f414ee8308b4c6d9bb894cc69a5ab127255e8fcd`; compare main..head is ahead 25 / behind 0.
- PR #3 remains DRAFT. Prior source parent `a641fe70a83f4508cf5d9c4846f93fa66d703dda` had PR CI run `47959983171` SUCCESS, including Kotlin compile. The new merge head `f414ee8308b4c6d9bb894cc69a5ab127255e8fcd` has a fresh PR CI run `47960242574`: Python/Node job SUCCESS; Kotlin compile IN_PROGRESS at checkpoint.
- Durable render-job persistence/recovery and tests are included in this candidate. No merge to main, no APK packaging. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED.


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


## Verified continuation checkpoint — 2026-12-08
- Main HEAD after session handoff update: `0ffef527e249b1b06ec98484b1f119575ad3d831` (documentation-only update).
- PR #3 remains OPEN/DRAFT, unmerged; candidate branch is 46 commits ahead / 0 behind main at review. Candidate source/test SHA `24d5c501352f1415c76a208167dc6df2c1f881b2` has CI run `47963861347` SUCCESS: Python compile + 56 tests, Node syntax + 20 tests, Android Kotlin compile all PASS. No APK packaging.
- Audit Section 68 commit: `14cc1fa091e1b4bc4e05a3740ffba3a5127e5c49`; roadmap commit: `680f036289dd86d113cd13c4b0035696af35b0f7`; session handoff commit: `0ffef527e249b1b06ec98484b1f119575ad3d831`.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED and IN PROGRESS. CI is candidate-branch evidence only; real Android device/UI, real FFmpeg/FFprobe, complete UI→AI→scene→render→Gallery→restart E2E, and live free-provider verification remain open. Phase 1 remains NOT STARTED/unauthorized. No source change, merge, or APK build in this continuation.


## 2026-12-08 — Test discovery correction checkpoint
- Candidate branch commit `ddd6cda274d4100738db1972869cbf5e1aa2da6c` fixes two Android runtime/provider regression methods accidentally nested after `unittest.main()`, making them discoverable by CI's `unittest discover`. Expected +2 Python tests; CI confirmation pending (no run visible for exact commit at checkpoint).
- PR #3 remains OPEN/DRAFT/unmerged. Candidate 47 ahead / 2 behind main; reverse comparison shows the two main-only changes are docs-only (`PROJECT_MEMORY.md`, `SESSION_HANDOFF.md`). Reconcile docs before any merge.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. This does not close real Android device/FFmpeg, full E2E/restart, or live free-provider gates. Phase 1 NOT STARTED; no APK build.


## 2026-12-08 — CI partial result for test-discovery correction
- Commit `ddd6cda274d4100738db1972869cbf5e1aa2da6c`: Python compile + 58 tests PASS; Node syntax/authentication + 20 tests PASS. CI run `47966396467` logs verified exact counts.
- Android Kotlin compile was still IN_PROGRESS at checkpoint; overall workflow success is pending. No runtime/device or E2E claim.
- PR #3 remains OPEN/DRAFT/unmerged; candidate 47 ahead / 4 behind main (main-only diff docs-only). Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED; no APK packaging.


## 2026-12-08 — Full CI verification of test-discovery correction
- Candidate commit `ddd6cda274d4100738db1972869cbf5e1aa2da6c`: push run `47966396467` and PR run `47966405098` SUCCESS. Python compile + 58 tests PASS; Node syntax/authentication + 20 tests PASS; Android Kotlin compile PASS. No APK packaging.
- Previously undiscovered Android runtime/provider tests are now included and pass.
- PR #3 remains OPEN/DRAFT/unmerged; candidate 47 ahead / 6 behind main. Reverse comparison confirms main-only commits are docs-only. Reconcile before merge.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; physical Android/device UI, real FFmpeg/FFprobe, full E2E/restart and live free-provider gates remain open. Phase 1 NOT STARTED.


## 2026-12-08 — TTS validation checkpoint
- Candidate PR #3 head d40ed1bbcd4d4422dd8bdb1366f978b227527f7e fixes P0-066 in Bridge and CLI: FFprobe validates MP3 audio stream/codec/sample rate/channels/finite positive duration before atomic publication; CLI fails closed rather than using a fake 10-second fallback.
- Bridge tests cover valid/invalid/probe-failure TTS; CLI tests cover valid duration, probe failure preserving prior VO, missing audio stream and malformed metadata.
- CI run 47966937864 SUCCESS on Bridge TTS commit (Python 58, Node 23, Kotlin compile). Latest CLI head run 47967153371: Python 62 and Node 23 PASS; Android Kotlin compile pending at checkpoint.
- Candidate 54 ahead / 8 behind main; main-only commits are docs-only. PR #3 stays OPEN/DRAFT/unmerged. Phase 0 remains IN PROGRESS / NOT ACCEPTED; live Edge TTS, Android device/UI and full E2E gates remain open. No APK packaging.


## 2026-12-08 — TTS validation CI completion
- Candidate head d40ed1bbcd4d4422dd8bdb1366f978b227527f7e: run 47967153371 SUCCESS; Python compile + 62 tests, Node syntax/auth + 23 tests, Android Kotlin compile all PASS. No APK packaging.
- P0-066 Bridge/CLI source and deterministic test gates are closed on candidate branch: FFprobe validates MP3 before atomic publication; CLI fails closed and preserves prior VO rather than defaulting to 10 seconds.
- Live Edge TTS, Android device/UI and full workflow E2E remain open. PR #3 OPEN/DRAFT/unmerged. Candidate 54 ahead / 10 behind main (main-only commits docs-only). Phase 0 retired audit scorecard; Phase 1 NOT STARTED.


## 2026-12-08 — Fase 0 media integrity checkpoint
- Candidate PR #3 head: `2e165860eb6fb5fcdef2a0a6775d655369594bba`.
- AUD-103 candidate change: fail-closed FFprobe media QA with required stream/dimension/duration contracts; six Python regression cases.
- AUD-104 candidate change: isolated yt-dlp staging, no stale-file/mtime fallback, one non-empty artifact required, QA required before publish, unique final filename, atomic project copy; three Python tests including concurrent downloads.
- Bridge download handler now rejects malformed/unstructured responses and requires a file path plus QA pass; three Node regression cases.
- Latest candidate CI has not yet been observed. These changes are committed but not CI-verified. Do not raise Fase 0 above retired numeric progress tracking until CI and device/E2E acceptance evidence is recorded.
- PR #3 remains OPEN/DRAFT/unmerged. Phase 1 NOT STARTED. No APK build.


## 2026-12-08 — AUD-103 CLI fail-closed follow-up
- Candidate commit `bb28ef4f2fda8095af33adf04b671b574b1625cf` makes CLI QA exit 1 unless `passed=true`; two tests cover failed and successful exit codes.
- Latest candidate head `51ed5932ab82d6a0160974c2d57870b9fed43050`; workflow lookup returned no run. All recent AUD-103/AUD-104 changes remain not CI-verified.
- Do not count the prior TTS CI as evidence for these commits. Phase 0 retired numeric progress tracking; PR #3 OPEN/DRAFT; no merge/APK.


## 2026-12-08 — Media QA regression CI checkpoint
- Candidate `a757e53c1375ee78295e7a82352ecb511546b098`: Engine Tests #250 Python 73 tests PASS; Node 26 tests PASS; Android Kotlin compile still running at checkpoint.
- Prior run #246 on `51ed5932..` failed 4 QA assertions and 2 errors; test harness was isolated in the latest candidate and Python/Node suites now pass.
- Overall CI is pending Kotlin. No real device/FFmpeg/FFprobe, full video E2E, Gallery/restart, or live provider evidence. Phase 0 remains IN PROGRESS / NOT ACCEPTED, PR #3 draft/unmerged, no APK.


## 2026-12-08 — AUD-105 library copy hardening checkpoint
- Candidate PR #3 includes canonical realpath checks for workspace, target, library category and source; rejects traversal and symlink escapes; copies via unique temp file and rename.
- Six Node regression cases were added. Candidate SHA `307c2d6c2c85beb0b1f6053a7740e535f6d07261`: CI run #262 Python 73 tests and Node 32 tests PASS; Android Kotlin compile pending.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; PR #3 draft/unmerged. No APK or real device test.


## 2026-12-08 — AUD-106 audio mastering containment
- Candidate branch now validates audio mastering workspace and file canonical paths; rejects absolute/traversal and symlink escapes; requires supported audio type and regular file.
- Four Node regression tests added. CI #268 on candidate `9d62689a..`: Python 73 PASS, Node 36 PASS, Kotlin compile in progress.
- AUD-105 full CI #262 passed Python 73, Node 32, Kotlin compile. No real device/E2E. Phase 0 retired numeric progress tracking, PR #3 draft/unmerged.


## 2026-12-08 — AUD-103–AUD-106 candidate CI verified
- PR #3 candidate `9d62689abc7e8f1878ea687106d45f26294d1b04`, run #268 `47969999102` SUCCESS: Python 73 tests, Node 36 tests, Android Kotlin compile all PASS; no APK packaging.
- Includes media QA fail-closed, isolated download, library copy path containment, and audio mastering workspace containment.
- Device FFmpeg/FFprobe, real network download, complete production E2E, Gallery/restart, and live free provider gates remain open. Phase 0 remains IN PROGRESS / NOT ACCEPTED; PR draft/unmerged.

## 2026-12-08 — AUD-124 workspace deletion/render race
- Phase 0 audit finding AUD-124 recorded in `docs/audit/PHASE-0-AUDIT-PROGRESS-2026-12-07.md` on branch `phase-0/audit-progress`, commit `2b38f9635a6a08c9038727f434b9e64dcc23bd8e`.
- Both workspace/project DELETE endpoints remove the workspace recursively without checking active render jobs. The asynchronous render pipeline continues using workspace paths and the in-memory job entry remains; same-name recreation before process exit can create a path identity race. Source-level only; no production patch or race test.
- Main handoff checkpoint commit: `645901a53224239e02f3b7f41ff2e83153b659ec`.
- AUD-123 candidate CI run #299 (`47974375225`) is SUCCESS on exact PR #8 head `0f0a5ceb1ecd8ec6b7be3313721cd35d064c1b6d`; this does not establish Android runtime/E2E acceptance.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED/unauthorized; PR candidates remain draft/unmerged; no APK.

## 2026-12-08 — AUD-125/AUD-126 Android runtime audit
- AUD-125: `BootstrapInstaller.install()` and `LinuxRuntimeManager.extractStudioCore()` lack ZIP entry canonical-path containment checks; bootstrap symlink metadata lacks safe path/target validation; download script does not pin archive checksum. Source-level only, no exploit reproduction.
- AUD-126: Bridge startup is not serialized across health-check, shutdown, spawn, and process-handle publication; concurrent Activity/watchdog/HTTP recovery callers can race into duplicate Node Bridge processes. Source-level only, no Android race test.
- Audit progress branch commit: `484b720756272ce0e38562a444979a5a6fa0ba9d`. Main handoff commit: `45dd75fd36675a08a1a60a2d283f3ec6657762ef`.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. No production patch, Phase 1 work, or APK packaging.
## 2026-12-08 — AUD-127 Android automated test gap
- Android module has `testInstrumentationRunner` but no JUnit/AndroidX test dependencies and no `android/app/src/test` or `src/androidTest` source tree at audited baseline. Existing engine CI does not cover Kotlin runtime/bootstrap/foreground service/Bridge/MediaStore behavior.
- Recorded as AUD-127, Phase 0 audit Section 88, branch commit `6b4c4b142845b513a1245f7ebcf722e3b2dbd568`. No tests or production code added in this checkpoint.
- Main handoff checkpoint commit `0e93ab06763d6e79bb6e5f0f35622b62f7c4822f`. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; no APK packaging.

## 2026-12-08 — AUD-128 provider quota routing defect
- `engine/task_router.py::select_best_route()` applies `_quota_ok()` while building priority/fallback candidates, but its final fallback loop adds the first matching route without checking quota. All providers marked exhausted can therefore still yield a selected provider.
- Recorded as AUD-128, audit Section 89, branch `phase-0/audit-progress`, commit `79d3135b525fedd439a72e551568b0e131833c56`. Source-level only; no production patch or regression test yet.
- Android lifecycle review confirms Activity resume invokes runtime recovery from a new thread while service lifecycle can stop/start runtime; coordinate with AUD-126. Workspace deletion client concatenates raw workspace name into URL path; inspect server-side name constraints before classifying.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Phase 1 NOT STARTED/unauthorized. No APK packaging.


## 2026-12-08 — AUD-129 active-chat deletion race; AUD-128 evidence extension
- AUD-129: `studio-bridge.js::deleteWorkspace()` deletes workspace-linked session JSON files but does not terminate child processes tracked in `activeChatProcs`. A late chat process handler can call `saveSession()` and recreate the deleted session file. This is a source-level persistence/lifecycle race; audit Section 90, branch commit `b6239b5f684c2688c9315d9ae32ce1bbdb4599ee`.
- AUD-128 extended: `task_router.py` final fallback ignores quota, and `llm_hub.py::run_agent_turn()` skips an exhausted provider only when another candidate follows. An exhausted last candidate can still be called. Evidence addendum commit `71b38d549363d5e8f734d7f2de2c6e893728c0b0`.
- No production changes or regression tests. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED/unauthorized; no APK.


## 2026-12-08 — AUD-130 Gallery refresh error-state defect
- `LinuxRuntimeManager.fetchGalleryTree()` converts HTTP/network/JSON errors into an empty GalleryTreeResult; `StudioRepository.refreshGallery()` writes that over the previous StateFlow value. GalleryScreen silently catches refresh errors and lacks a distinct error/retry state. Transient Bridge failure can make Gallery appear empty and erase the last in-memory list (not the media files themselves).
- Recorded AUD-130 / audit Section 91, branch commit `82c47fce648634866cf3f70ede386c0312cafb5e`. Source-level only; no production patch/device test.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED and IN PROGRESS. Phase 1 NOT STARTED/unauthorized. APK deferred.


## 2026-12-08 — AUD-131 and AUD-129 session deletion addendum
- AUD-131: Bridge media resolver checks lexical path containment but not canonical realpath containment; `fs.statSync` follows symlinks. A symlink under an allowed media root may potentially expose an outside-root file through authenticated media stream/thumbnail endpoints. Source-level only; no exploit reproduction. Requires canonical-root enforcement and symlink/TOCTOU regression tests.
- AUD-129 addendum: `DELETE /sessions/:id` unlinks session JSON without stopping an active child process; late process callback may recreate the session via `saveSession`.
- Audit Section 92 saved on `phase-0/audit-progress`, commit `f8f9f0958537de09f2d95668a0ed9f4783658f9b`. Phase 0 remains IN PROGRESS / NOT ACCEPTED; no production patch/device test. Phase 1 NOT STARTED/unauthorized; APK deferred.


## 2026-12-08 — PR reconciliation status
- PR #3 remains OPEN/DRAFT at head `9d62689abc7e8f1878ea687106d45f26294d1b04`; CI run `47969999102` SUCCESS (73 Python, 36 Node, Kotlin compile per PR notes). Compare against main baseline `68a8a381dbbcf2f6947b580477e1018c3ee78bda`: 76 ahead / 29 behind, diverged. Requires careful rebase/port and fresh CI; do not merge as-is.
- PR #8 remains OPEN/DRAFT at `0f0a5ceb1ecd8ec6b7be3313721cd35d064c1b6d`, based on main `68a8a381dbbcf2f6947b580477e1018c3ee78bda`; run `47974375225` SUCCESS. Scope: render FFprobe validation and partial-output cleanup; no device E2E.
- Neither candidate closes Phase 0 acceptance. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED/unauthorized; APK deferred.


## 2026-12-08 — AUD-128 quota fail-closed remediation candidate
- Opened draft PR #9: https://github.com/vinzhy80/Ghjs/pull/9, branch `phase-0/remediate-aud-128-quota-fail-closed`, based on main `adaf6339b887620f39d3a350b1587542e84dcadd`.
- Candidate changes: task-router quota lookup errors and unknown tracker states fail closed; the final fallback loop now enforces quota checks; `llm_hub.run_agent_turn()` skips exhausted/unavailable quota candidates even when the candidate is last. Added five deterministic regression tests covering exhausted final fallback, unavailable/unknown quota state, tracker exception, and last-candidate execution.
- First CI run `48006812478` failed because the new test used invalid line-continuation syntax. Corrected the test with `contextlib.ExitStack` in commit `37a17f657f4f4040f77118becaeff5d2c2ca84f0`; do not hide or count the first run as passing.
- Latest CI run `48006916881` on exact head `37a17f657f4f4040f77118becaeff5d2c2ca84f0`: Python compile + 54 tests PASS; Node syntax/authentication step PASS; Android Kotlin compile still IN_PROGRESS at this checkpoint. No APK packaging, live provider request, or Android runtime validation.
- PR #9 remains OPEN/DRAFT/unmerged. Phase 0 remains IN PROGRESS / NOT ACCEPTED. AUD-128 source remediation is a candidate only until full CI completion and review; live quota/provider behavior remains unverified.


## 2026-12-08 — AUD-128 candidate CI completion and reconciliation checkpoint
- PR #9 candidate head `37a17f657f4f4040f77118becaeff5d2c2ca84f0` completed Engine Tests run `48006916881` with SUCCESS: Python compile + 54 tests PASS; Node syntax/authentication PASS; Android `:app:compileDebugKotlin` PASS. No APK packaging.
- Compare current main `7cf1c8939a37344e0032bdefd912f359ebbd519a` to PR #9 branch: 7 ahead / 2 behind, diverged. The two main-only commits are documentation updates (`PROJECT_MEMORY.md`, `SESSION_HANDOFF.md`); the compared implementation diff is limited to `engine/task_router.py`, `engine/llm_hub.py`, and the new regression test. Reconcile the docs ancestry before merge and rerun required checks on the reconciled head.
- PR #9 remains OPEN/DRAFT/unmerged. AUD-128 deterministic CI gate is green on the candidate; real provider/quota network behavior remains unverified. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 NOT STARTED; no APK.


## 2026-12-08 — PR #15 closeout candidate review
- Revalidated `main@5eb3c75c0e42ec3d232be77fcf9c1acf5fa75951`. PR #15 head `de5abed88bc0fe9256f8d60f6b6653a8dd05a884` is OPEN/DRAFT, 57 ahead / 0 behind, with exact-head Engine Tests run `48026100203` SUCCESS. Candidate scope is AUD-129 + AUD-131; not merged.
- Source review residuals: AUD-131 still has a TOCTOU window between lstat/realpath validation and later stream open/delete; AUD-129 sends termination signals but does not await child exit before workspace deletion. Candidate tests do not reproduce those races or prove child termination. Audit Section 93 records the evidence and acceptance work.
- PR #9 AUD-128 head `b2f436f517566b054196093e1083ead82cfce6ee` has Engine Tests run `48030189081` SUCCESS; still OPEN/DRAFT and live free-provider/quota behavior remains unverified.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. No production changes to main, no device/E2E/provider-live acceptance, no PR merge, and no APK. Phase 1 remains unauthorized.


## 2026-12-08 — AUD-129 code remediation batch
- Created `phase-0/fix-session-process-termination-wait` and PR #16 DRAFT targeting the accelerated closeout branch (4 commits, 2 files at PR creation). Current exact head `2aada60a76d08a62a9e588be75732d7a34f9dd0a`.
- Changed `killChatProc` to await exit after SIGTERM, escalate to SIGKILL after 1.5s, and fail closed if still alive after another 1.5s. `terminateChatSession` and `deleteWorkspace` are async; workspace files are removed only after linked session process termination resolves. New chat process registration rejects tombstoned sessions.
- Added deterministic lifecycle tests: deletion remains pending while fake child is alive; workspace file remains until exit event. First CI attempt exposed test harness module-cache split; corrected to use the same Bridge instance for process registry and terminator.
- Exact-head Engine Tests run `48033305636`: 49 Python unit tests PASS; Node syntax checks PASS; 15/15 Node tests PASS. Android Kotlin compile job was still running when this entry was written. Do not label full CI green until run completes.
- AUD-129 remains PARTIAL: fake ChildProcess tests do not prove real Android OS process-group/descendant termination. PR #16 not merged. AUD-131 TOCTOU remains open. Phase 0 remains IN PROGRESS / NOT ACCEPTED; no Android device E2E or APK.


- AUD-129 follow-up commit `7160bbde712845d7905189d0596228c5b527b12f` keeps active child registry until exit after client disconnect and adds a pre-spawn tombstone guard. Exact-head run `48033620376`: Python/JS job SUCCESS; Kotlin compile still IN_PROGRESS at update. Previous head `2aada60` passed full CI, but latest follow-up still needs its own full CI result. AUD-129 remains PARTIAL; physical Android process behavior unverified.


## 2026-12-08 — AUD-131 and AUD-130 batches
- PR #16 latest candidate head `22b501669ab57f317e205a8aff061a5c44887511` (branch `phase-0/fix-session-process-termination-wait`) includes descriptor-pinned media access: O_NOFOLLOW open + fstat + /proc/self/fd canonical containment, stream uses pinned fd, FFmpeg receives fd 3, deletion opens parent directories sequentially with O_DIRECTORY|O_NOFOLLOW and unlinks through pinned parent. Tests cover pathname replacement, symlink parent, safe deletion and parent swap after open. Exact-head Engine Tests run 48035093774 SUCCESS: 49 Python, 20 Node, Android Kotlin compile PASS. Device/procfs/FFmpeg behavior remains unverified. AUD-131 PARTIAL; PR #16 DRAFT/unmerged.
- PR #17 branch `phase-0/fix-gallery-stale-state` depends on PR #16 and targets its branch. UI replaces silent refresh catch with loading/error/retry and suppresses false empty state while loading/error; repository preserves last successful tree because it only publishes after fetch success. Exact head `3c384cd09ee9c9c3024b614ca2a7b47a8ba7896e` run 48035586203 Python PASS, Kotlin compile still IN_PROGRESS at update. No Android Compose/device/restart tests yet; AUD-130 PARTIAL.
- Audit Sections 95–96 and roadmap updated. Phase 0 remains IN PROGRESS / NOT ACCEPTED; no percentage bump until device/E2E and all other findings meet acceptance.


## 2026-12-08 — AUD-130/125/126 follow-up
- PR #17 exact head `3c384cd09ee9c9c3024b614ca2a7b47a8ba7896e` CI fully SUCCESS (runs 48035574504 and 48035586203): Python, Node, Kotlin compile. Gallery UI error/retry/stale-state patch; device/Compose/restart remains outstanding.
- PR #18 exact head `9ef62ecd19f5ea61f52ef5cf9a485e790ae8b624` CI fully SUCCESS (run 48036202375), including Android `:app:testDebugUnitTest` after Kotlin compile. Adds canonical ZIP entry containment and JUnit tests for traversal/absolute/backslash/symlink escapes. Earlier CI failed on invalid Kotlin char escape; fix committed and later exact-head passes. PR #18 DRAFT/unmerged; archive size/integrity/device acceptance remain.
- PR #19 latest head `2ab027bd684e7865d64d344863d5b9fb2b172670` serializes Bridge start/shutdown with shared lock, waits boundedly for process exit before respawn, fail-closed if still alive; adds JUnit lock serialization test. Exact-head run 48036595208 Python PASS, Android compile/unit-test in progress at update. Avoid newer Process.waitFor(timeout) API for minSdk 24; bounded polling uses existing exitValue check. PR #19 DRAFT/unmerged.
- Audit Sections 97–99 and roadmap synchronized. Phase 0 remains IN PROGRESS / NOT ACCEPTED; all four implementation PRs are stacked candidates, none merged to main.


## 2026-12-08 — AUD-126 final CI and AUD-122 attachment remediation
- PR #19 exact head `3efc938fd16ae1db3291e4515a690ae3cf342f78` Engine Tests run 48036906662 SUCCESS: Python/Node, Kotlin compile, Android JVM `:app:testDebugUnitTest` all PASS. Includes lifecycle lock, bounded shutdown, generation/process identity guard preventing stale watchdog exit from reviving/overwriting current Bridge. Device concurrency/process-count/port stress remains open; PR #19 DRAFT/unmerged.
- PR #20 branch `phase-0/fix-multimodal-attachment-contract`, head `b5b0598cf426c43e377eef3c3ba327406eae39b2`, DRAFT based on PR #19. Engine Tests run 48037211867: Python 56 PASS, Node 20 PASS, Kotlin compile IN_PROGRESS at update. Attachment handling now fails explicitly for missing/empty/unsupported/too-large/unreadable files and video without FFmpeg; image resize occurs before 6 MiB cap; temp outputs unique; CLI providers are skipped when attachments exist. Live provider and Android upload E2E remain unverified.
- Audit Sections 100–101 and roadmap synchronized. Phase 0 remains IN PROGRESS / NOT ACCEPTED; PR #16–#20 stacked DRAFTs, none merged to main.


- AUD-122 PR #20 exact head `b5b0598cf426c43e377eef3c3ba327406eae39b2` passed exact-head Engine Tests runs 48037211867 (push) and 48037249394 (PR): Python 56, Node 20, Android Kotlin compile PASS. Live provider multimodal and Android upload E2E still unverified. PR #20 DRAFT/unmerged.
- AUD-124 PR #21 branch `phase-0/fix-render-delete-race` latest head `13f38915ed2ebecd5188cc1765a3fedfd6467854`: reject workspace delete while render active (409), lock workspace name during async delete to block render/create/second-delete race, reject duplicate render. CI exact head in progress at update; no FFmpeg/device runtime race proof. AUD-123 persistence/recovery remains separate.
- Audit Section 102 and roadmap synchronized; Phase 0 remains IN PROGRESS / NOT ACCEPTED.


- PR #21 AUD-124 exact head `8860f725bab5c367dab760912382c16c585403c4` Engine Tests run 48038083517 SUCCESS: Python 56, Node 24, Kotlin compile and Android JVM unit tests PASS. Added test that holds fake chat process during delete, verifies render/create blocked while deletion lock is held, then verifies lock clears after exit. Device FFmpeg/process race/recreate acceptance still open. PR #21 DRAFT/unmerged; AUD-123 remains open.


## 2026-12-08 — Phase 0 remediation stack snapshot
All PRs #16–#21 are OPEN/DRAFT, stacked in dependency order, and not merged to main. PR #16 base accelerated-closeout (#15); #17 base #16; #18 base #17; #19 base #18; #20 base #19; #21 base #20. Exact heads and scopes are in `docs/BRANCH-GUIDE.md`. CI checkpoints: #16 22b5016 pass (49 Python, 20 Node, Kotlin compile); #17 3c384cd pass; #18 9ef62ec pass incl Android JVM tests; #19 3efc938 pass incl Android JVM tests; #20 b5b0598 pass (Python 56, Node 20, Kotlin compile); #21 8860f72 pass (Python 56, Node 24, Kotlin compile and JVM tests). Device-level acceptance remains for all relevant findings. Merge only in stack order after explicit review; do not delete open stack branches.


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


## 2026-12-08 — Consolidated Phase 0 baseline
- Current integrated baseline includes PR #30 merge `ba8096682d393be0df7e4dc2f581ba58522c5e00` and PR #31 merge `0170ffe356a6d77b9b92f3dfa47aaf6cf51a08cc`.
- PR #31 exact-head CI: 114 Python tests, 62 Node tests, Android Kotlin compile, and Android JVM unit tests all PASS (run `48085882937`).
- Old overlapping PRs #3–#5, #7–#9, #13, #15–#29 are closed as superseded; retain their branches for evidence until unique deltas and automation references are reviewed. Never bulk-delete historical branches.
- Distinct work remains in PR #6 (engine/operator chat history persistence), #11 (Android device acceptance lane), #12 (BootstrapInstaller archive-path hardening), and #14 (ChatController session mutation). Legacy PR #1/#2 must be inventory-only; do not merge old diverged trees wholesale.
- Fase 0 remains in progress and not accepted. Physical-device FFmpeg/FFprobe, Gallery/MediaStore, app restart, full UI-to-final-video E2E, and live free-provider verification are still blockers. CI green is not device acceptance.
- Keep integration bounded: port the remaining distinct fixes in one consolidated batch where safe, then execute one final regression round. Do not create parallel overlapping fix branches or use APK packaging to claim readiness.


## 2026-12-08 — Phase 0 remediation consolidation final checkpoint
- PR #30 merged: media path canonicalization and descriptor-pinned Gallery read/delete (ba8096682d393be0df7e4dc2f581ba58522c5e00).
- PR #31 merged: cumulative Phase 0 reliability stack (0170ffe356a6d77b9b92f3dfa47aaf6cf51a08cc); exact-head CI 114 Python, 62 Node, Kotlin compile, Android JVM tests PASS.
- PR #32 merged: residual AUD-053 chat history atomic persistence, AUD-125 bootstrap ZIP/SYMLINKS validation, AUD-132 ChatController session mutation/load handling (8e18d15964ce7f3e299204f5a1ecd7acc85a190c); exact-head CI run 48087459031 SUCCESS: 116 Python, 62 Node, Kotlin compile and Android JVM unit tests PASS.
- PRs #6/#12/#14 integrated and closed. PRs #3–#5, #7–#9, #13, #15–#29 closed as superseded. PR #1/#2 closed as quarantined; unique deltas are not merged. PR #11 remains open for physical Android acceptance.
- PR branch cleanup is not branch deletion: remote refs retained because branch-delete action is unavailable through the connected repository capability. Never force-delete by guessing.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED until actual Android bootstrap/Termux symlink compatibility, on-device FFmpeg/FFprobe, full production workflow, Gallery/MediaStore, force-stop/restart recovery, and live zero-cost provider behavior are verified. Follow the measured checklist in docs/BRANCH-GUIDE.md.
- Stop repeating broad source audits or opening overlapping branches. Continue from the current main baseline and only create a focused follow-up for an evidenced failure. APK packaging remains deferred.

 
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

 
## Latest verified checkpoint — 2026-12-09 (Phase 0 device-acceptance reconciliation)

- Product baseline at checkpoint start: `main@18a4e8b375fc4c8ecd9807ec8739ad792e2027e1`. Compare from code-bearing CI baseline `07f8fc71a784058044f9cd818ef11f1e8db77848` to that HEAD: 13 commits ahead, 0 behind; changed paths are documentation only (`PROJECT_MEMORY.md`, `README.md`, `SESSION_HANDOFF.md`, `docs/BRANCH-GUIDE.md`). No product source changed.
- Engine Tests run `48111163763` rechecked: both jobs SUCCESS. This confirms the existing Python/Node deterministic suite, shell syntax, Kotlin/JVM compile/tests, and instrumentation-source compilation on the code-bearing SHA. It does not prove Android device execution.
- Repository inventory: 46 branches, 0 open PRs, 0 open issues. Newly observed `phase-0/device-acceptance-metadata-20261209` compares identical to main (0 ahead/behind, no file diff); no code was available to integrate from it.
- Audit branch update: `phase-0/audit-progress@a27c970cf86df60b631e1f3dc6463739bff8dbc0`, Section 103 records the verified scope of `DeviceAcceptanceTest.kt`. Roadmap branch update: `docs/content-studio-roadmap@7db816b80a53b508a58c0110316bb44088beb10f`.
- Device acceptance scope is narrower than a full workflow: test00 checks local cleartext policy; test01 installs/starts bootstrap and Bridge, runs synthetic FFmpeg/FFprobe, directly creates a workspace/project/output, then queries the Bridge Gallery index; test02 checks app PID change and file/Gallery persistence. It does not exercise user-driven UI → live provider → scene/assets → render-job/final output, Bridge PID restart, playback/range/delete/failure recovery, or Android MediaStore integration. The inspected app Gallery is Bridge-indexed workspace media. Do not claim these scenarios pass.
- Physical Firebase workflow remains manual and requires repository secret `FIREBASE_SERVICE_ACCOUNT_JSON` plus variable `FIREBASE_PROJECT_ID`, or local USB ARM64. The current GitHub connection exposes no workflow-dispatch operation. No physical-device run, live provider response/pricing/quota/fallback test, or E2E artifact was obtained.
- This session made no product-source changes and executed no tests. A local clone was attempted but network DNS resolution for github.com was unavailable; tests were not run locally. No APK was built.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED historical audit-deliverable score, IN PROGRESS / NOT ACCEPTED**. This is not product readiness. Do not increase it. Phase 1 remains NOT STARTED and unauthorized; release APK remains out of scope.
- Next exact gate: run the ARM64 physical-device workflow (or documented USB path) with repo credentials already configured by the owner; extend or execute evidence for real UI/provider/render/stream/delete/Bridge restart/recovery; verify one live zero-cost model's input/output price and quota; then rerun regressions on final main SHA. Do not repeat already-consolidated source audits absent a reproduced failure.


## Current product status and acceptance gates — 2026-12-09

- Product status: NOT READY.
- Phase 0: IN PROGRESS / NOT ACCEPTED.
- Phase 1: NOT STARTED and unauthorized.
- APK packaging: deferred.
- Numeric progress, audit-completion, and readiness scorecards have been discontinued.

Remaining acceptance gates:
- Real Android ARM64 Termux bootstrap and SYMLINKS manifest validation.
- Linux runtime, Bridge startup, and loopback access on Android.
- Actual on-device FFmpeg encoding and FFprobe inspection.
- Complete user-driven project → AI provider → scenes/assets → render → validated output → Gallery workflow.
- Gallery/MediaStore playback, stream, delete, refresh/retry, and last-known-good recovery.
- Force-stop/restart recovery for app, Bridge, chat, projects, and render jobs.
- Live zero-cost provider response, input/output price evidence, quota, and safe fallback.

Do not report a phase as accepted until each gate has evidence. CI/source tests do not substitute for device, provider-live, or E2E acceptance.


## Execution authorization update — 2026-12-09

The owner has explicitly changed the immediate objective from audit-only reporting to getting Content Studio to its stated usable-product criteria as quickly as responsibly possible. This permits **targeted implementation of confirmed Phase 0 blockers**, with regression tests, PR review, and merge only after exact-head CI passes. It does **not** authorize starting Phase 1 as a roadmap phase, broad feature expansion, release packaging, or claiming readiness without runtime acceptance. Keep fixing confirmed defects in consolidated batches against main; do not create overlapping branches.

First implementation batch merged:
- PR #38 / merge `5645e6738033d477a4f34b0087f51b720ed32945`: Bridge token delegation, CLI Bearer auth, canonical render route/job ID requirement, fail-closed workspace deletion, and missing `subprocess` import fix.
- Exact PR head CI `48193331957` SUCCESS: 162 Python, 65 Node, bootstrap shell syntax, Kotlin compile, Android JVM unit tests and instrumentation-source compile.
- Post-merge main CI `48193637696` completed **SUCCESS** on exact merge SHA `5645e6738033d477a4f34b0087f51b720ed32945`; Python 162, Node 65, shell syntax, Kotlin compile, Android JVM tests and instrumentation-source compile all passed.
- No physical Android, full UI/provider/render E2E, or live zero-cost provider test was performed. No APK packaged.
- Next: verify post-merge CI; continue the next confirmed, high-impact workflow defect from the Phase 0 backlog. Phase 0 remains open until hard-gate acceptance evidence is recorded.

- P0-062 and AUD-132 source findings are now CLOSED at the code + regression-CI level, with real Android runtime/E2E acceptance still outstanding.


## Second product blocker batch merged — 2026-12-09

PR #39 is merged into `main` as `966e5c53ae89485b41181cccefc255a1bcf24c87`.

- Fixed chat attachment false success: picker now restricts to Bridge-supported image/video MIME types; a pending attachment is added only when Bridge returns a real non-empty workspace path. Removed fallback to app-private cache path or display-name string.
- Upload failure is shown next to the composer. Centralized the 25 MiB limit in `HubAttachmentContract` and use it from the Android uploader.
- Fixed retry semantics: failed requests retain their exact attachment paths per session; retry restores those paths, removes the failed user turn and partial assistant output, then retries the same prompt+attachment payload. Paths are migrated with local→server session ID and cleared on success/session removal.
- Added JVM `HubAttachmentContractTest`.
- Exact PR head `8faaa068b41435902b8141f97556bc9f826a1190`, Engine Tests run `48197374983` SUCCESS: 162 Python, 65 Node, shell syntax, Kotlin compile, Android JVM tests, and instrumentation-source compile.
- No physical-device upload, provider-live, or full UI E2E run. Main post-merge Engine Tests run `48197810976` pending at the time of this memory update. Product readiness stays NOT READY because code/CI is not physical E2E acceptance. Phase 0 remains IN PROGRESS / NOT ACCEPTED.
- Next: verify post-merge CI; continue next user-visible workflow blocker with source + tests. Avoid repeating the attachment fix.


## Third product blocker batch merged — 2026-12-09

PR #40 merged to main as `b1aa8395b4e33d660883e8a4924a009d05bb2a07`.

- Fixed Android attachment OOM risk: prior upload called `readBytes()` before checking 25 MiB. New upload stages through a bounded 8 KiB stream to a unique temp file, checks exact staged size, only then opens a Bridge HTTP request and streams with fixed content length.
- Empty/oversized uploads are rejected before network transfer. Staging file and connection are cleaned in `finally`.
- JVM tests cover valid stream, empty input, over-limit input and partial-copy cap.
- Exact PR head `f79cf1f2800b349ac8e5294d56dacd6cdf3d4594`, Engine Tests `48198116275` SUCCESS: 162 Python, 65 Node, shell syntax, Kotlin compile, Android JVM tests, instrumentation-source compile.
- Post-merge main run `48198512708` completed **SUCCESS** on exact merge SHA `b1aa8395b4e33d660883e8a4924a009d05bb2a07`; Python and Android jobs both passed.
- No physical Android large-file upload or heap measurement was run. No APK packaged. Product readiness stays NOT READY; Phase 0 remains IN PROGRESS / NOT ACCEPTED.
- Avoid repeating attachment issues already handled by PR #39 and PR #40.

- PR #40 post-merge CI is now confirmed green. No physical Android large-file upload/heap measurement was performed.


## Fourth product blocker batch merged — 2026-12-09

PR #41 merged to main as `b6b0a65a1aa8675f06b9c57a9670585c86dfa521`.

- Fixed chat SSE false-success: Android previously called `onDone("")` when stream EOF arrived without explicit server `done/error`. Now EOF without terminal becomes retryable error, preserving failed request/partial output semantics.
- Reader stops immediately after first terminal event, preventing a late socket failure from invoking a second callback.
- Added JVM `ChatStreamTerminalContractTest` for EOF without terminal and explicit terminal event.
- Exact-head run `48198999873` SUCCESS: Python 162, Node 65, shell syntax, Android Kotlin compile, JVM tests, instrumentation-source compile.
- Main post-merge run `48199320915` completed **SUCCESS** on exact merge SHA `b6b0a65a1aa8675f06b9c57a9670585c86dfa521`; Python and Android jobs both passed.
- No physical network-cut test on Android; Product readiness remains NOT READY. Phase 0 IN PROGRESS / NOT ACCEPTED.


## Fifth product blocker batch merged — PR #42 — 2026-12-09

PR #42 merged ke main as `960faadf0f8e8b400eac218483876d99322c2ae8`.

- Workspace refresh validates Bridge success and response shape. Real empty arrays remain valid; HTTP/schema failures are surfaced and do not replace the cached list.
- Refresh is serialized. Last-known-good data is retained; Workspace list/detail UI exposes error and retry; cancellation resets loading before rethrow.
- `_attachments` is now excluded from Bridge workspace listing and media indexing as well as Gallery tree; upload storage is not shown as a user project.
- JVM tests cover valid empty, populated, HTTP 503, missing array and malformed rows; Node test covers `_attachments` exclusion.
- Exact PR head `299fffb190d81b4026805f3985675a560ba22fc2`, run `48200703975` SUCCESS: 162 Python, 66 Node, shell checks, Kotlin compile, Android JVM tests, instrumentation source compile.
- Post-merge main run `48201058701` completed SUCCESS on exact SHA `960faadf0f8e8b400eac218483876d99322c2ae8`.
- No physical Android outage/reconnect or upload-to-index test; readiness remains NOT READY, Phase 0 IN PROGRESS / NOT ACCEPTED.


## Fifth product blocker batch merged — 2026-12-09

### Provider stream terminal validation
- Main commit: `ac2b3db0c9cd992cbd405cab983dffaadb4b218e`.
- `engine/llm_hub.py` now rejects OpenAI-compatible SSE EOF without `[DONE]` and Gemini SSE without a terminal `finishReason`; Gemini `CONTINUATION` is not terminal. Non-SSE JSON fallback remains supported.
- Added six regression tests in `tests/test_llm_hub_stream_contract.py` covering incomplete/complete OpenAI and Gemini streams, continuation, and JSON fallback.
- Exact-main CI run `48199822122` SUCCESS. Python 168 passed, Node 65 passed, Kotlin compile/JVM/instrumentation-source compile passed. No APK packaging or live provider call.

### Workspace index and internal attachment isolation
- PR #42 merged to main as `960faadf0f8e8b400eac218483876d99322c2ae8`.
- Workspace refresh validates HTTP and schema, preserves last known-good rows on failure, publishes loading/error/hasLoaded state, serializes refresh, and gives users retry feedback. Cancellation resets loading and propagates.
- Internal `workspaces/_attachments` is excluded from workspace listing, project media scanning, and Gallery tree.
- Added four pure-Kotlin JVM contract tests and one Node regression test.
- Exact PR head `299fffb190d81b4026805f3985675a560ba22fc2`: push run `48200703975` and PR run `48200711201` SUCCESS. Python 162, Node 66; Kotlin compile, JVM tests and instrumentation-source compile passed.
- Post-merge main run `48201058701` SUCCESS on exact merge commit `960faad`: Python 168, Node 66, Android Kotlin compile, JVM unit tests and instrumentation-source compile all passed. No APK packaged.

### Current baseline and guardrails
- Main is `960faadf0f8e8b400eac218483876d99322c2ae8`; at checkpoint there are no other open PRs except PR #43, which is OPEN/DRAFT and addresses Bridge-canonical workspace creation names. Its exact head is `64f7c5639783d18894f09c8cd1b0132c7e855c26`; push run `48201373530` and PR run `48201432502` were still IN_PROGRESS (Python jobs SUCCESS; Android job running). Do not merge until exact-head Android CI passes and PR review is complete.
- A new lifecycle defect is confirmed but not yet patched: `refreshGallery()` catches `CancellationException` as an ordinary refresh failure, and Workspace list/detail `LaunchedEffect` blocks wrap suspend refresh calls in `runCatching`, swallowing cancellation. After PR #43 is reconciled, fix cancellation propagation and reset Gallery loading on cancellation, with exact-head CI.
- Product readiness remains **NOT READY**; historical audit deliverable completion remains retired audit scorecard and is not product readiness. Phase 0 remains IN PROGRESS / NOT ACCEPTED. Phase 1 is unauthorized.
- No physical Android ARM64 acceptance, full UI→provider→assets→render→Gallery E2E, or live zero-cost provider validation was run. Normal CI is not device acceptance. No APK or release package was built.
- Next action: finish/review PR #43, then fix the confirmed Gallery/UI cancellation swallowing issue without creating overlapping branches. Continue source/test batches, then run the existing physical-device acceptance lane when required Firebase credentials/device access are available and execute live zero-cost provider verification.


## Sixth product blocker batch merged — PR #43 — 2026-12-09

PR #43 merged to main as `fe65713f94892b34022b6a609f4544d9e182440d`.

- Fixed canonical workspace creation navigation. Bridge sanitizes names (e.g. `my project` becomes `my_project`); Android previously retained raw input for active workspace and `onCreated`, creating a route to a non-existent workspace after successful disk creation.
- `WorkspaceCreationContract` now requires a non-empty canonical name from the Bridge; repository state and dialog navigation use that name.
- JVM tests cover canonical name, missing returned name, and Bridge error.
- Exact PR head `64f7c5639783d18894f09c8cd1b0132c7e855c26`, run `48201373530` SUCCESS: Python 168, Node 66, shell syntax, Kotlin compile, JVM tests, instrumentation source compile.
- Post-merge run `48201770843` pending at memory update; verify before claiming.
- No physical-device create/navigate E2E. Product readiness remains NOT READY; Phase 0 IN PROGRESS / NOT ACCEPTED.


## Update konsolidasi produk — 9 Desember 2026 (setelah PR #47)

### Perubahan terbaru pada main
- Baseline saat checkpoint: `main@cbde20c5d0dcf389fc934a84e31662f0bb309cd7`.
- PR #43 MERGED (`fe65713f94892b34022b6a609f4544d9e182440d`): Android memakai nama workspace canonical dari Bridge saat navigasi setelah create.
- PR #44 MERGED (`2a8e508de37bb08354013b455444ef0568483816`): AI artifact tool dibatasi ke root workspace aktif, symlink/traversal ditolak, metadata `project.json` dilindungi, dan tool Gemini/OpenAI menerima workspace pilihan dari request.
- PR #45 MERGED (`33d95af48ab7449a8b173219c8e4b0ac9fb10d10`): workspace/Gallery refresh meneruskan `CancellationException`, membersihkan loading, dan tidak menelan cancellation di `LaunchedEffect`.
- PR #46 CLOSED sebagai duplikat PR #45; jangan buka ulang atau port implementasi yang sama.
- PR #47 MERGED (`cbde20c5d0dcf389fc934a84e31662f0bb309cd7`): render-status polling retry setelah Bridge failure, validasi respons status/error + job identity, dan semua state render di-scope berdasarkan `workspaceName` agar tidak bocor saat berpindah Board.

### Bukti CI
- PR #43 exact-head `64f7c5639783d18894f09c8cd1b0132c7e855c26`: push/PR CI SUCCESS; post-merge `48201770843` SUCCESS.
- PR #44 exact-head `47f2dde36d57670a7be359e7baf4821f0a2655c6`: push/PR CI SUCCESS (179 Python, 66 Node, Kotlin compile, JVM, instrumentation-source); post-merge `48202275370` SUCCESS.
- PR #45 exact-head `baaedb631a60c0a726b0fef862b0d81ee5d112d0`: push/PR CI SUCCESS (179 Python, 66 Node, Kotlin compile, JVM, instrumentation-source); post-merge `48202841912` SUCCESS.
- PR #47 exact-head `6e821ce23fd69830f3b4da583dac3302870257a2`: push `48203480613` dan PR `48203489374` SUCCESS (179 Python, 66 Node, Kotlin compile, JVM, instrumentation-source).
- Post-merge PR #47 run `48203900428` pada exact main merge SHA `cbde20c`: pada saat checkpoint Python job SUCCESS dan Android compile/JVM/instrumentation job masih IN PROGRESS. Verifikasi hasil akhir sebelum klaim post-merge green.
- Tidak ada APK release/debug yang dipaketkan oleh pekerjaan ini; Android CI hanya compile source dan jalankan JVM unit tests serta instrumentation-source compile. Tidak ada tes perangkat fisik atau live render/provider E2E.

### Status dan guardrail
- Tidak ada PR terbuka pada saat checkpoint; branch inventory 57 refs, tidak ada branch yang dihapus.
- Product readiness tetap **NOT READY**. Audit deliverable completion historis **retired audit scorecard** adalah metrik berbeda, bukan kesiapan produk.
- Phase 0 tetap **IN PROGRESS / NOT ACCEPTED**; Phase 1 belum diotorisasi. Hard gates belum lulus: full UI→AI→assets→render→Gallery E2E, perangkat ARM64 nyata (bootstrap/SYMLINKS/Bridge/FFmpeg/FFprobe/Gallery/restart), serta provider zero-cost live dengan bukti harga/kuota/fallback.
- Seluruh batch source/CI di atas tidak menggantikan uji Android nyata. Jangan membuat APK rilis atau menaikkan readiness dari CI saja.
- Next: verify post-merge CI run `48203900428`; kemudian lanjutkan blocker source berikutnya hanya setelah audit main/current code, satu alur konsolidasi, tes regresi, dan CI exact-head. Siapkan acceptance device lane yang sudah ada saat ada akses ARM64 atau kredensial Firebase di repository; jangan minta secret dikirim lewat chat.


## Seventh product blocker batch merged — PR #47 — 2026-12-09

PR #47 merged to main as `cbde20c5d0dcf389fc934a84e31662f0bb309cd7`.

- Project Board retries initial render-status lookup and keeps polling through transient status failures; last known progress is retained and UI explains auto-retry.
- Bridge HTTP error envelopes without job identity are treated as status-request failures, not FFmpeg job errors. Real failed jobs require ID; all non-idle states require job identity.
- Render UI state is keyed by workspace to prevent progress/output/cancel state leaking across project navigation.
- JVM tests cover polling policy and response-envelope/job identity distinctions.
- Exact PR head `6e821ce23fd69830f3b4da583dac3302870257a2`, CI `48203480613` SUCCESS: 179 Python, 66 Node, shell syntax, Kotlin compile, JVM tests, instrumentation-source compile.
- Post-merge main run `48203900428` completed SUCCESS on exact SHA `cbde20c5d0dcf389fc934a84e31662f0bb309cd7`.
- No physical Android network interruption or FFmpeg device E2E. Product readiness remains NOT READY; Phase 0 IN PROGRESS / NOT ACCEPTED.
- Current unrelated open PR #48 addresses Bridge media key storage and JSON body bounds; do not create duplicate work in that area.


## Mainline checkpoint — 9 December 2026, after PR #51

### Baseline
- Current baseline at checkpoint: `main@ab7506c3dbac55bf4c0d05c1af8d2beffbfc81c0`.
- There are no open pull requests. GitHub branch inventory: 61 refs. No branch refs were deleted in this batch; do not claim cleanup is complete. Audit and prune only after identifying unique commits/PR/workflow dependencies.

### Recent merged fixes
- PR #48 merged as `16e2848`: Bridge media API keys now resolve to the path the Android settings UI actually writes; JSON body cap is measured in bytes and stops buffering after overflow; workspace index fails closed on corrupt/unreadable/symlink metadata and delete success is preserved if another workspace prevents index refresh. Exact PR head `ff5b6bf9cb93e9029c2e0e7413dd1465969dead0`; push and PR runs `48204721939` and `48204730908` SUCCESS; 185 Python / 78 Node, Kotlin compile, JVM unit tests and instrumentation-source compile passed. Post-merge run `48205119683` SUCCESS.
- PR #49 merged as `b904ae5b352574dfec37924e4ef8b1a9620dcc2a`: reject a render-start success response without a `job_id`. Exact-head push/PR runs `48204789198` and `48204954452` SUCCESS; post-merge run `48205241434` SUCCESS.
- PR #50 merged as `8dcea1d97489568470e88375169b840faa943618`: polling LaunchedEffect now keys on `isRendering`, so it is cancelled and restarted when a terminal status turns rendering off; the next effect exits instead of continuing to poll and repeatedly reloading completed output. Exact-head push/PR runs `48205615903` and `48205655003` SUCCESS; post-merge run `48206063948` SUCCESS.
- PR #51 merged as `ab7506c3dbac55bf4c0d05c1af8d2beffbfc81c0`: usage ledger mutation is serialized with a per-process `RLock` and cross-process POSIX `flock`; `record_usage`, `update_from_headers`, and `mark_retry_after` use an atomic read-modify-write transaction; live catalogue refresh merges metadata under the same lock instead of writing stale snapshots. Exact PR head `c64537f300e92b4ac7b4800bc285933072c0d3e1`; push run `48205535088` and PR run `48206053974` SUCCESS; post-merge run `48206380121` SUCCESS. Post-merge: 188 Python tests, 78 Node tests, Kotlin compile, JVM unit tests, instrumentation-source compile all passed.
- Earlier PRs #42–#47 and provider SSE terminal validation remain merged and documented above. PR #46 was closed as duplicate of #45.

### Product readiness — unchanged
- Product readiness remains **NOT READY**. Historical audit deliverable completion **retired audit scorecard** is a different measure and must not be reported as product readiness.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**; Phase 1 is not authorized.
- CI/source validations are not Android device acceptance. Still unverified: physical ARM64 Android bootstrap/SYMLINKS, Termux and Bridge lifecycle/restart, device FFmpeg/FFprobe, Gallery/media playback/range/delete/recovery on device, complete UI→AI provider→assets→render→Gallery user flow, and live zero-cost-provider pricing/quota/fallback verification.
- No APK was built. Do not prioritize packaging until the product acceptance gates pass.

### Next execution
- Continue from this exact main SHA; do not reopen completed PR branches or repeat these fixes.
- Audit remaining zero-cost provider routing, model/catalog pricing provenance and live quota/fallback behavior. Existing unit tests alone do not prove actual provider cost is zero.
- Review existing physical-device acceptance lane when an authorized ARM64 device or repository-configured Firebase test credentials are available. Never request secrets in chat.
- Branch housekeeping remains incomplete: 61 refs are present. Classify merged/stale/active refs and document each branch before deleting; no ref-deletion operation was executed in this batch.


## Mainline checkpoint — 9 December 2026, after PR #52

- Main baseline: `40dea2e7f19b2f03aa065ae4e19eee5bb9d27f0a`.
- PR #52 merged: OpenRouter verified catalogue now persists exact prompt/completion price evidence from `openrouter_models_api`; cached `:free` entries without both numeric zero values are rejected; boolean values are not accepted as numeric price proof. OpenRouter Free Router remains available.
- Exact PR head `696d9481d7bbae3394e1ec34c674a1893233759b`: push run `48207500351` and pull-request run `48207506569` SUCCESS; 189 Python tests and Android Kotlin compile, JVM unit tests, instrumentation-source compile passed. No APK packaging.
- Audit report updated: `phase-0/audit-progress@68c6ed9d977907c620562b970f1c0a95fbe5c417`, Section 113. Official roadmap updated: `docs/content-studio-roadmap@16be752e31c158e56f68522f4010958473bf6fdc0`.
- Post-merge main Engine Tests run `48207822940` on exact main SHA `40dea2e7f19b2f03aa065ae4e19eee5bb9d27f0a` was still IN PROGRESS at checkpoint; Python suite completed successfully, Android job was still installing compile SDK. Re-fetch before claiming post-merge CI complete.
- This closes only the cached OpenRouter price-evidence source gap. It does not prove provider prices cannot change after catalogue verification or replace live provider transaction/pricing/quota/fallback acceptance.
- Product readiness remains **NOT READY**; audit deliverable completion remains retired audit scorecard (separate metric). Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical ARM64 Android, complete UI→provider→assets→render→Gallery E2E, live zero-cost provider and media/restart acceptance remain unverified. No APK was built.
- Next: verify post-merge run `48207822940`; continue with live provider price/quota/fallback evidence and remaining end-to-end workflow blockers. Do not repeat completed PR #48–#52 work. Branch housekeeping remains outstanding; classify refs before any deletion.

## Mainline checkpoint — 9 December 2026, after PR #53

- Main baseline: `c94836fdca3a76fdfa4bc06aa0bd4a3889584bfb`.
- PR #52 post-merge Engine Tests run `48207822940` completed **SUCCESS** on exact merge SHA `40dea2e7f19b2f03aa065ae4e19eee5bb9d27f0a`; Python and Android jobs passed.
- PR #53 merged: rolling RPM enforcement and atomic request reservation are now in main. Exact PR head `2d5634cd47db2b5034be015d25cfe6dc87f18118`; push `48208309043` and PR `48208372289` runs **SUCCESS** (192 Python tests; Kotlin compile, JVM unit tests, instrumentation-source compile).
- Post-merge run `48208635033` on exact main merge SHA: Python 192 tests PASS; Android job still IN PROGRESS at checkpoint. Re-fetch before declaring post-merge CI complete.
- PR #54 is open on `fix/openrouter-pricing-evidence-freshness-20261209`, head `1381266ac1756cd2788ccc02ad33de83be484e06`, and adds a 24-hour TTL to persisted OpenRouter zero-price evidence. It is a distinct follow-up to PR #52, not yet merged. Its target base is older than current main by PR #53; changed files are only `provider_config.py` and `test_provider_free_policy.py`, so verify mergeability and exact-head CI before merge. Do not create a duplicate.
- Audit report: `phase-0/audit-progress@b286a3a3ee50905d99a5187e9db8cb1ded4577ca`, Section 114 records RPM gap and PR #53. Roadmap: `docs/content-studio-roadmap@1daa216c4a9342d382291d171284fc1f37688156`.
- Product readiness remains **NOT READY**; audit deliverable remains retired audit scorecard (separate metric). Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical ARM64 Android, complete UI→provider→assets→render→Gallery E2E, live provider pricing/quota/fallback acceptance remain unverified. No APK built.
- Next: verify post-merge run `48208635033`; finish/review PR #54 without duplicating its price-evidence TTL work; then continue physical/live provider and full workflow acceptance blockers.

## Mainline checkpoint — 9 December 2026, after PR #54

- Main baseline: `50ff73483aa9d23c0aa2c4ec6f75646a00cffaeb`.
- PR #53 post-merge run `48208635033` completed **SUCCESS** on exact merge SHA `c94836fdca3a76fdfa4bc06aa0bd4a3889584bfb`; Python 192 tests and Android Kotlin/JVM/instrumentation-source jobs passed.
- PR #54 merged: OpenRouter cached price evidence now has a 24-hour TTL. Missing, malformed, boolean, future, or expired timestamps cause the cached model to be rejected; official Free Router remains. Exact PR head `1381266ac1756cd2788ccc02ad33de83be484e06`; push `48208496395` and PR `48208502817` SUCCESS (190 Python tests; Android Kotlin compile, JVM tests, instrumentation-source compile).
- Post-merge main run `48208857838` on exact SHA `50ff73483aa9d23c0aa2c4ec6f75646a00cffaeb`: Python 193 tests PASS; Android job still IN PROGRESS at checkpoint. Re-fetch before declaring post-merge CI complete.
- Audit report updated: `phase-0/audit-progress@7a8d5912859f586c4c50ad6b9d53616980df4548`, Sections 113–114. Official roadmap updated: `docs/content-studio-roadmap@4d5a193b73afb1d1df0bce1cde02857e687a82f9`.
- PRs #48–#54 are integrated except #46 duplicate closed. No APK built.
- Product readiness remains **NOT READY**; audit scorecard retired is separate. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical ARM64 Android, complete UI→provider→assets→render→Gallery E2E, and live provider transaction/pricing/quota/fallback acceptance remain unverified. A 24-hour cached-price TTL reduces staleness but cannot guarantee the live price at the instant of inference.
- Next: verify post-merge run `48208857838`; then continue live zero-cost provider verification and physical Android/full workflow acceptance. Do not duplicate completed PR #48–#54. Branch housekeeping remains outstanding; classify refs before any deletion.

## Follow-up checkpoint — 9 December 2026, after PR #54 post-merge CI

- PR #54 post-merge Engine Tests run `48208857838` completed **SUCCESS** on exact main merge SHA `50ff73483aa9d23c0aa2c4ec6f75646a00cffaeb`; Python 193 tests and Android Kotlin compile/JVM/instrumentation-source jobs passed.
- PR #55 is open: `fix/gemini-free-tier-unknown-auto-routing-20261209`, exact head `0718252399a4b0213ebb080eb1fd060f06b138db`. It excludes Gemini from Auto Router when project billing tier cannot be established from the models endpoint, keeps manual selection available, and updates Android settings warning. Exact-head Python push/PR jobs have passed (193 tests); Android jobs are still running. Do not merge before both exact-head push and PR checks are green.
- Evidence: Google Gemini API pricing distinguishes Free and Paid tiers; rate limits are project-specific and vary with usage tier. Google AI support has also stated that model-list success does not prove Free Tier eligibility. See official docs and audit Section 115.
- Audit report: `phase-0/audit-progress@e18337c29144ad5aa35d3570ab99a5368311a1d0`, Section 115. PR #55 itself is not merged yet.
- Product readiness remains **NOT READY**; audit scorecard retired is separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical ARM64 Android, live provider transaction/pricing/quota/fallback, and complete UI→assets→render→Gallery acceptance remain unverified. No APK packaging.
- Next: finish exact-head CI and review PR #55; then continue live-provider and physical Android acceptance gaps. Do not create a duplicate Gemini-tier change.

## Mainline checkpoint — 9 December 2026, after PR #55

- Main baseline: `787f45165072b100a4820459bbebc90ca2cc56cd`.
- PR #54 post-merge run `48208857838` completed **SUCCESS** on exact SHA `50ff73483aa9d23c0aa2c4ec6f75646a00cffaeb`: 193 Python tests and Android Kotlin/JVM/instrumentation-source jobs passed.
- PR #55 merged: Gemini model-level Free Tier compatibility no longer implies project-level Free billing eligibility. Gemini models now have `auto_free=False` and are excluded from Auto Router while project tier is unknown. Manual selection remains possible with a clear Android Settings warning. Exact PR head `0718252399a4b0213ebb080eb1fd060f06b138db`; push `48209228857` and PR `48209251205` SUCCESS (193 Python tests and Android compile/JVM/instrumentation-source checks).
- Post-merge run `48209552950` on exact main SHA `787f45165072b100a4820459bbebc90ca2cc56cd`: Python 193 tests PASS; Android job still IN PROGRESS at checkpoint. Re-fetch before declaring post-merge CI complete.
- Audit report updated: `phase-0/audit-progress@eaef1f5ccbda26d96b2953d8ab619255dd8a5604`, Section 115. Official roadmap updated: `docs/content-studio-roadmap@b3d070c5daa6847dfa0c1a04f4891980d571de5a`.
- Product readiness remains **NOT READY**; audit scorecard retired is separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical ARM64 Android, live provider billing/pricing/quota/fallback, and complete UI→assets→render→Gallery acceptance remain unverified. No APK built.
- Next: verify post-merge run `48209552950`; continue physical-device and live-provider acceptance. Do not duplicate PR #48–#55 fixes. Branch housekeeping remains outstanding; classify refs before any deletion.

## Verification update — 9 December 2026

- PR #55 post-merge run `48209552950` completed **SUCCESS** on exact merge SHA `787f45165072b100a4820459bbebc90ca2cc56cd`: 193 Python tests, Android Kotlin compile, JVM unit tests, instrumentation-source compile.
- Branch guide refreshed in main commit `738c6775b7131d6551028a782c6500cb14e05979`: 65 refs, zero open PRs, PR #48–#55 merged, PR #46 duplicate closed. Three refs with 0 commits ahead and no file diff are candidates for deletion after workflow-reference checks. No branch was deleted because the available GitHub connector has no delete-ref action.
- Audit report Section 115 closure evidence commit: `8909dd1c7efbbd3f08ff8ed11350a3971b3c2d23` on `phase-0/audit-progress`.
- Main source remains at `787f45165072b100a4820459bbebc90ca2cc56cd`; the subsequent branch-guide commit is documentation-only.
- Product readiness remains **NOT READY**; audit scorecard retired is separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical ARM64 Android, live provider billing/pricing/quota/fallback, and full UI→assets→render→Gallery acceptance remain unverified. No APK built.
- Next: continue physical-device/live-provider acceptance and close remaining Phase 0 gates; branch deletion remains pending because the available connector lacks delete-ref capability.

## Mainline checkpoint — 9 December 2026, after PR #57

- Main source SHA: `b98aa05212533502b3cc266907c4767e083137f9`; branch-guide documentation commit: `72af911885399d94f4d102f013eda9f56205fdce`.
- PR #56 merged as `ed68fe92126d8a227b636c1154c6b11b3612c006`: asset-router write-back is atomic, read-back verified, and no longer reports false success. Exact-head push/PR checks `48210327047` / `48210332734` passed; post-merge run `48210659438` was still running at checkpoint.
- PR #57 merged as `b98aa05212533502b3cc266907c4767e083137f9`: physical-device suite now invokes the actual authenticated Bridge render route, checks final FFprobe audio/video codecs, dimensions and duration, Gallery publication, Android app-process restart, and explicit Bridge-process restart/recovery. Exact-head push/PR runs `48210506872` / `48210534900` SUCCESS; post-merge run `48210842203` queued at checkpoint.
- Physical Firebase Test Lab workflow remains **NOT RUN**. CI compile of instrumentation sources is not device acceptance. Workflow is manual and requires Firebase service-account secret and project variable; no claim those credentials were available or that device tests ran.
- Audit report Section 116 / AUD-133 updated: `phase-0/audit-progress@c1adcaa4d87ec4f7262936c86839d21508133805`. Roadmap update: `docs/content-studio-roadmap@eb0819526d5b965cab457e817452666d7876880a`. Branch guide: `main@72af911885399d94f4d102f013eda9f56205fdce`.
- Branch refs: 67; open PRs: 0. PR #48–#57 merged, except #46 closed duplicate. Three 0-ahead refs remain deletion candidates; no ref deletion action is available.
- Product readiness remains **NOT READY**; audit scorecard retired is separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical ARM64 device acceptance, live provider pricing/billing/quota/fallback, and full UI→assets→render→Gallery user journey remain hard gates. No release APK built.
- Next: verify post-merge runs `48210659438` and `48210842203`; arrange an actual Firebase Test Lab run only if authorized credentials/variables are available; continue remaining Phase 0 blockers. Do not duplicate PR #48–#57.

## Verification update — 9 December 2026 (PR #56–#57 post-merge)

- PR #56 post-merge run `48210659438` **SUCCESS** on `ed68fe92126d8a227b636c1154c6b11b3612c006`: 203 Python tests, Android Kotlin compile, JVM tests, instrumentation-source compile.
- PR #57 post-merge run `48210842203` **SUCCESS** on `b98aa05212533502b3cc266907c4767e083137f9`: 203 Python tests and all Android compile/JVM/instrumentation-source jobs.
- Audit evidence commit: `f53b321d28daa88c231cb25248caef967f334c05` on `phase-0/audit-progress`. Roadmap update: `5e677772faf6ea50875cd8276dfc67645254063b` on `docs/content-studio-roadmap`.
- Firebase Test Lab physical-device workflow remains **NOT RUN**. The updated test source is compiled only; it has not been executed on a physical device. No release APK packaged.
- Branch inventory remains 67 refs / 0 open PR. No branches deleted; connector lacks delete-ref action.
- Product readiness NOT READY; audit scorecard retired separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical ARM64 runtime, live provider billing/quota, and complete user-flow acceptance remain outstanding.
- Next: pursue actual Firebase Test Lab run if authorized access can be provided to a workflow-dispatch-capable connection; continue source remediation for remaining Phase 0 gaps. No release APK priority.

## Verification update — 9 December 2026 (PR #58 in progress)

- Current main checkpoint: `10ad67ad38dcb4ffc70628dfe6dde3e7027a45b1`.
- PR #56 (AUD-112 asset write-back false success) merged; post-merge run `48210659438` **SUCCESS** on `ed68fe92126d8a227b636c1154c6b11b3612c006`: 203 Python tests and all Android Kotlin/JVM/instrumentation-source checks passed.
- PR #57 (physical-device acceptance harness) merged as `b98aa05212533502b3cc266907c4767e083137f9`; post-merge run `48210842203` **SUCCESS**: 203 Python tests and all Android Kotlin/JVM/instrumentation-source checks passed. Its Firebase Test Lab workflow is still **NOT RUN**; compiled instrumentation is not device acceptance.
- PR #58: https://github.com/vinzhy80/Ghjs/pull/58, branch `fix/context-memory-persistence-contract-20261209`, exact current head `e5a7988909c0f0a3f109450898e4a55fea00bc8e`. Implements typed context-persistence errors and visible chat warnings while keeping a successful AI reply available. Push run `48211579739` Python job **SUCCESS: 212 tests**; Android Kotlin/JVM/instrumentation-source compile was still in progress. PR run `48211587824` Python job **SUCCESS**; Android job was still in progress. Do not merge until both exact-head workflows are fully green.
- The first PR #58 attempt exposed a test-mock defect (dictionary passed as `side_effect`); fixed on the current head. Ignore older failed/intermediate run results when assessing current-head status.
- Current inventory at checkpoint: 69 branch refs and 1 open PR (#58). Branch deletion is not performed; no delete-ref action is available. Keep existing historical branches quarantined and do not duplicate already merged PRs.
- Physical Firebase Test Lab/device run remains **NOT RUN**. Workflow requires Firebase service account secret `FIREBASE_SERVICE_ACCOUNT_JSON` and project variable `FIREBASE_PROJECT_ID`; no claim is made that those credentials are configured.
- Product readiness remains **NOT READY**; audit scorecard retired is a separate metric. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. No release APK packaging.
- Next: complete PR #58 exact-head Android CI, merge only when push + PR workflows both pass, verify post-merge CI, then continue the next remaining Phase 0 blocker. Keep prioritizing source reliability and end-to-end acceptance, not APK packaging.

## Verification update — 9 December 2026 (AUD-111 integrated; PR #58)

- Main source checkpoint: `7ae6e9f16f067a545bcff2327d3e43b213ce2631`.
- PR #58 merged AUD-111 as `7ae6e9f16f067a545bcff2327d3e43b213ce2631`: context persistence mutators now surface failed atomic saves as a typed error; Agent Hub preserves a successful AI answer while exposing `memory_persisted=false` and a clear warning; Android Chat UI displays that warning.
- PR #58 exact-head `e5a7988909c0f0a3f109450898e4a55fea00bc8e`: push run `48211579739` and PR run `48211587824` **SUCCESS**. Python: **212 tests PASS**; Android Kotlin, JVM unit tests, and instrumentation-source compilation PASS. No APK packaging.
- Post-merge Engine Tests run `48211944566` on the exact main merge SHA: Python job **SUCCESS**; Android Kotlin compile/JVM/instrumentation-source job still **IN PROGRESS** at this checkpoint. Update this record after terminal result.
- Duplicate PR #59 contained the same AUD-111 change on a base behind main. It was closed unmerged with an explicit duplicate explanation; do not merge or cherry-pick that branch.
- Current inventory: 69 branch refs, 0 open PRs after closing #59. No branch deletion claimed; connector does not expose a delete-ref action.
- PR #56 and #57 remain integrated; post-merge CI runs `48210659438` and `48210842203` both **SUCCESS**. PR #57 only improves instrumentation harness; Firebase Test Lab physical-device workflow remains **NOT RUN**.
- Physical ARM64 device behavior, live provider billing/price/quota/fallback evidence, and full UI-to-render-to-Gallery/restart workflow remain hard acceptance gates. Phase 0 remains **IN PROGRESS / NOT ACCEPTED**; Phase 1 is unauthorized. No release APK packaging.
- Continue from current main; do not re-audit or duplicate completed PRs. Next work must target remaining confirmed Phase 0 blockers.

## Mainline checkpoint — 9 December 2026, after PR #58

- Main source merge: `7ae6e9f16f067a545bcff2327d3e43b213ce2631`; main HEAD at this checkpoint: `a021f2aaf2c3041a0646f8f51c24dde0eba038e5`.
- PR #58 merged AUD-111 remediation: context write failures raise `ContextPersistenceError`; LLM Hub preserves an already successful reply but returns `memory_persisted=false` and a user-readable warning; Android parses and displays the warning. Exact head `e5a7988909c0f0a3f109450898e4a55fea00bc8e`; push/PR runs `48211579739` / `48211587824` SUCCESS.
- PR #59 was closed as a duplicate of #58. No second integration; its branch is an archive.
- Post-merge main run `48211944566` on exact PR #58 merge SHA was still in progress at checkpoint. Re-fetch before claiming post-merge CI complete.
- Audit Section 117 updated at `phase-0/audit-progress@72d88af1ad700816dad02ac405072c8bad4e52e5`; roadmap updated at `docs/content-studio-roadmap@e56bf2f73b3feead7bff20593571901cb55d9306`; branch guide at `main@f885cbf19b9df6d6e5ef73ac4f5f752354f50bd4`.
- Branch refs: 69; open PRs: 0. PR #48–#58 integrated except #59 duplicate closed; no branch deletion performed.
- Product readiness remains **NOT READY**; audit scorecard retired is separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical ARM64, live provider pricing/billing/quota, and full UI→assets→render→Gallery acceptance remain hard gates. No release APK.
- Next: verify post-merge run `48211944566`; continue unresolved storage-corruption, live-provider and physical-device acceptance gaps. Do not duplicate PR #58.

## Verification update — PR #58 post-merge

- Main Engine Tests run `48211944566` completed **SUCCESS** on exact merge SHA `7ae6e9f16f067a545bcff2327d3e43b213ce2631`: 212 Python tests, Android Kotlin compile, JVM unit tests, instrumentation-source compile.
- Audit Section 117 post-merge evidence commit: `5d735b7a1d945376378dde9d17305139413f62f6`; roadmap update: `f39ef4abc5331b7ee0fa428af2bf8a2e064386b0`.
- PR #59 remains closed duplicate. No open PR from this remediation batch.
- This closes only the save-failure propagation/UI-warning gap; corrupt session-state read recovery and physical storage fault injection remain unverified.

## Active follow-up — 9 December 2026, PR #60

- Main source baseline: `7ae6e9f16f067a545bcff2327d3e43b213ce2631`; current main HEAD after docs: `50d41170a6b181ebaab035d5b0b1cff04e1594b9`.
- PR #60 (`fix/context-state-corruption-preserve-20261209`) addresses AUD-134: corrupted/unreadable session state must raise a typed error and preserve the original file instead of silently resetting and overwriting it. Exact head `1b701fbd946efff4caff0b7bd09f9782ab3c348c`.
- PR #60 Python compile/unit tests: **219 PASS** (push `48212566302`, PR `48212591589`). Android Kotlin/JVM/instrumentation-source jobs are still running; do not merge until both exact-head runs complete successfully.
- Audit Section 118 commit `c9cb4d0be0e5d6da7478f9db49bf9adcc90cbf57`. No post-merge CI yet.
- Branch refs: 70; open PRs: 1 (#60). No branch deletions.
- Product readiness NOT READY; audit scorecard retired separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical ARM64, live provider billing/quota, and full UI→render→Gallery acceptance remain unverified. No APK packaging.
- Next: finish exact-head Android checks for PR #60; then continue physical-device and live-provider acceptance.

## Verification correction — 9 December 2026

- PR #58 post-merge main run `48211944566` completed **SUCCESS** on `7ae6e9f16f067a545bcff2327d3e43b213ce2631`: 212 Python tests and all Android Kotlin/JVM/instrumentation-source checks passed. This supersedes the earlier in-progress handoff note.
- PR #60 current head `c49a99caa78c6eabe8b86e4f4914ec7b1abe3899` includes the direct `save_state()` overwrite guard and 8 new AUD-134 regressions. Exact push run `48212740637` and PR run `48212747847`: Python **220 tests PASS**; Android Kotlin/JVM/instrumentation-source checks still running. Do not merge until both exact-head Android jobs are successful.
- Audit Section 118 updated at `phase-0/audit-progress` commit `c893c50ed4fa0df2965f78030704b20fac5edcbb`.
- Inventory: 70 branch refs, 1 open PR (#60). No branch deletion is claimed.
- Physical Firebase Test Lab remains NOT RUN; live provider billing/tier/zero-cost and complete UI→Bridge→asset→render→Gallery/restart remain open acceptance gates. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. No release APK.

## Mainline checkpoint — 9 December 2026, after PR #60

- Main source SHA: `204b139f5c37002d70c2f93398de62c8d2cd0368`.
- PR #60 merged AUD-134: session state no longer silently resets on malformed JSON, invalid UTF-8, invalid root/nested schema, or read errors. Original corrupt file is preserved; direct save refuses to overwrite it; handoff may continue with empty untrusted context without destroying the source. Exact head `c49a99caa78c6eabe8b86e4f4914ec7b1abe3899`; push/PR runs `48212740637` / `48212747847` SUCCESS (220 Python tests and Android Kotlin/JVM/instrumentation-source compile).
- Post-merge main run `48213106325` queued at checkpoint. Re-fetch before declaring post-merge CI complete.
- Audit Section 118 update: `phase-0/audit-progress@b53105e050d1caa4b2f76771f27b6825b62d4f84`. Roadmap: `docs/content-studio-roadmap@60f626a745b8e7803a2861134f284e5db78e1b93`.
- Branch refs: 71; open PRs: 0. PR #60 integrated; PR #59 remains a closed duplicate. No branch refs deleted.
- Product readiness remains **NOT READY**; audit scorecard retired is separate. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Physical ARM64, live provider billing/pricing/quota/fallback, and complete UI→assets→render→Gallery acceptance remain hard gates. No release APK built.
- Next: verify `48213106325`; continue remaining live-provider and physical-device acceptance gaps. Do not duplicate PR #58–#60.

## Verified checkpoint — 9 December 2026 (AUD-134 merged; PR #61 active)

- PR #60 AUD-134 merged into main as `204b139f5c37002d70c2f93398de62c8d2cd0368`. It distinguishes a missing session file from corrupt/unreadable existing data, preserves original corrupt bytes, and blocks direct `save_state()` from overwriting them.
- Exact PR #60 push and PR runs `48212740637` / `48212747847`: **220 Python tests PASS**, Android Kotlin compile, JVM tests and instrumentation-source compile PASS. Post-merge run `48213106325` on exact merge SHA is **SUCCESS** for both Python and Android jobs.
- PR #61: https://github.com/vinzhy80/Ghjs/pull/61, branch `fix/openrouter-free-router-capabilities-20261209`, current exact head `e968936acff28845c13069f2d96a03a5ec4ecac1`. Fixes OpenRouter Free Router being absent when verified-model cache is empty and incorrectly advertising no image/tool support. Both cache and live verification catalog now align; Auto Router must still exclude paid models and preserve price evidence freshness on individual free variants.
- Exact PR #61 push run `48213545502` and PR run `48213617203`: Python **221 tests PASS**; Android Kotlin/JVM/instrumentation-source compile was still IN PROGRESS. Do not merge until both runs finish SUCCESS on the exact head.
- Branch inventory: 71 refs, 1 open PR (#61). Historical branches have not been deleted; there is no delete-ref action exposed by the connector.
- Physical Firebase Test Lab remains NOT RUN; provider-live usage/billing/limit/fallback evidence and full UI→Bridge→assets→render→Gallery/restart remain open Phase 0 acceptance gates.
- Phase 0 IN PROGRESS / NOT ACCEPTED. Phase 1 unauthorized. No release APK packaging.

## Verified checkpoint — 9 December 2026 (PR #61 merged)

- PR #60 AUD-134 merged as `204b139f5c37002d70c2f93398de62c8d2cd0368`; post-merge run `48213106325` SUCCESS (220 Python tests plus Android Kotlin/JVM/instrumentation-source checks).
- PR #61 AUD-135 merged as `f2801fb27b4c102705999cc691fb146f7d6f1b25`: `openrouter/free` stays available when the verified model cache is empty, cached and live catalog capabilities include image/tool support (reasoning not assumed), and automatic route tests verify visual/pipeline selection without paid fallbacks.
- Exact PR #61 head `e968936acff28845c13069f2d96a03a5ec4ecac1`: push run `48213545502` and PR run `48213617203` both SUCCESS: **221 Python tests**, Android Kotlin compile, JVM tests, and instrumentation-source compile all passed.
- Post-merge run `48214043248` on exact main merge SHA `f2801fb27b4c102705999cc691fb146f7d6f1b25` was queued at checkpoint; confirm terminal result before treating integration fully complete.
- Branch inventory: 71 refs, 0 open PRs (after #61 merge); no refs deleted. Do not re-create branches or PRs for merged AUD-112, AUD-111, AUD-134, AUD-135.
- Physical Firebase Test Lab remains NOT RUN; live provider real request / zero-dollar billing / rate-quota / fallback, and UI→Bridge→asset→render→Gallery→restart remain open Phase 0 acceptance gates.
- Phase 0 IN PROGRESS / NOT ACCEPTED. Phase 1 unauthorized. No release APK packaging.

## CI completion — 9 December 2026

- PR #61 post-merge Engine Tests run `48214043248` completed **SUCCESS** on exact main SHA `f2801fb27b4c102705999cc691fb146f7d6f1b25`. Python **221 tests PASS**, Android Kotlin compile, JVM unit tests and instrumentation-source compile PASS.
- PR #61 exact PR checks `48213545502` (push) and `48213617203` (pull_request) are also SUCCESS on exact head `e968936acff28845c13069f2d96a03a5ec4ecac1`.
- Current code-integrated source fixes #55/#56/#57/#58/#60/#61 include Gemini project-tier safety, asset metadata write-back verification, device acceptance harness expansion, session persistence warnings/corrupt-state preservation, and OpenRouter Free Router visual/tool route availability.
- Main current at this checkpoint: `f2801fb27b4c102705999cc691fb146f7d6f1b25` (documentation commits may advance independently).
- Physical Firebase Test Lab, live provider billing/rate/quota/fallback, actual Android FFmpeg/FFprobe, Gallery/MediaStore and end-to-end UI→Bridge→asset→render→Gallery/restart remain NOT RUN. Phase 0 NOT ACCEPTED; Phase 1 unauthorized; no release APK packaging.

## Checkpoint mainline — 9 Desember 2026 (setelah PR #63)

- Baseline kode `main`: `7f0df192887c07e2d91c0b7e5ac0a8c7630bdfb6`.
- PR #62 (`fix/gallery-single-refresh-state`) merged sebagai `81827f77e2937bbbf0dc05b07f0e78f6e02e210f`. Gallery memakai `StudioRepository.galleryRefreshState` sebagai sumber state loading/error/retry; local state UI yang duplikat dihapus. Exact-head push/PR CI `48215173139` / `48215216971` PASS; post-merge run `48215618177` PASS.
- PR #63 (`fix/router-quota-unavailable-fail-closed`) merged sebagai `7f0df192887c07e2d91c0b7e5ac0a8c7630bdfb6`. `_quota_ok(provider, None)` kini menolak route; quota yang tidak diketahui bukan bukti kapasitas tersedia. Exact-head push/PR CI `48215832572` / `48215879711` PASS; post-merge run `48216179956` PASS pada exact merge SHA (Python dan Android Kotlin/JVM/instrumentation-source).
- Penelusuran call site produksi: `engine/llm_hub.py` meneruskan `ut.summary()` ke pemilihan route utama dan fallback; CLI `engine/task_router.py` juga mengambil dan meneruskan `usage_tracker.summary()`. Jadi fail-closed berlaku ketika bukti kuota hilang, bukan pada jalur produksi normal yang telah memasok ringkasan.
- Inventaris sesudah merge: 73 branch refs, 0 open PR. Tidak ada branch yang dihapus; koneksi GitHub yang tersedia tidak menyediakan operasi delete-ref.

### Rekonsiliasi branch lama
- `fix/chat-attachment-bounded-upload-20261209`: kontrak upload, tes kontrak, dan implementasi staging berbatas byte yang diperiksa sudah identik dengan `main`; tidak perlu cherry-pick.
- `fix/chat-attachment-upload-fail-closed-20261209`: controller/kontrak/test terkait sudah ada di `main`; alur UI menerima hanya path dari Bridge dan menampilkan kegagalan upload juga sudah ada. Tidak digabung ulang.
- `fix/chat-sse-truncated-stream-fail-closed-20261209`: kontrak terminal SSE, tes, dan penerapan pemeriksaan EOF sudah ada di `main`. Tidak digabung ulang.
- `fix/cli-bridge-auth-render-delete-20261209`: delegasi kredensial melalui fd khusus, bearer auth, fail-closed untuk render/delete, serta tes terkait sudah ada di `main`. Tidak digabung ulang.
- `fix/workspace-refresh-error-state-20261209`: response contract, test, dan filter direktori internal `_attachments` sudah ada di `main`. Branch lama tidak boleh digabung wholesale karena implementasi cancellation-nya tertinggal dari helper `rethrowCancellationIfNeeded` yang kini dipakai main; khususnya jalur Gallery di branch tersebut tidak meneruskan cancellation seperti baseline.
- `fix/gallery-cancellation-propagation-20261209`: helper umum dan tes `RefreshCancellationContractTest` di `main` sudah mencakup kontrak cancellation; branch lama tidak perlu digabung.
- PR #62 dan #63 sudah terintegrasi; branch sumbernya dipertahankan sebagai arsip. Branch audit/phase-0/phase-1 lain tetap dikarantina sampai diff unik dan dependensinya direkonsiliasi.

### Batas kesiapan yang belum berubah
- Product readiness terakhir yang dinilai: NOT READY. Skor kelengkapan deliverable audit retired audit scorecard adalah metrik historis yang berbeda, bukan kesiapan produk. Skor readiness tidak dinaikkan hanya karena dua PR source-level merged.
- Fase 0 tetap IN PROGRESS / NOT ACCEPTED; Fase 1 belum diotorisasi.
- Workflow fisik `.github/workflows/android-device-acceptance.yml` masih manual (`workflow_dispatch`) dan memerlukan secret `FIREBASE_SERVICE_ACCOUNT_JSON` serta variable `FIREBASE_PROJECT_ID`. Workflow tersebut belum dijalankan. Suite instrumentation yang tersedia mencakup bootstrap/Bridge health, FFmpeg/FFprobe, direct Bridge render, Bridge Gallery tree, app-process restart, dan Bridge-process restart; suite ini belum membuktikan alur UI produksi/provider live atau Android MediaStore/System Gallery.
- Live provider zero-cost/billing/usage/quota/fallback belum diterima; E2E UI→Bridge→AI/provider→asset→render→Gallery belum dibuktikan pada perangkat nyata. Tidak ada APK release build.
### Pemetaan closed-unmerged PR lama ke integrasi mainline

- PR #30 mengintegrasikan media descriptor hardening: validasi path canonical, pinned file descriptors, stream/thumbnail dan deletion guard.
- PR #31 mengonsolidasikan reliability stack Fase 0 di atas main, menggantikan rangkaian PR lama yang tumpang tindih: session deletion/tombstone, Gallery fail-closed + retry, Bridge/bootstrap lifecycle + ZIP path, chat/session persistence + attachment contracts, render lifecycle/validation, quota/provider evidence, project metadata dan media QA.
- PR #32 secara eksplisit mem-port tiga residual scope yang tidak masuk PR #31: AUD-053 chat-history persistence, AUD-125 bootstrap archive path, dan AUD-132 ChatController mutation lifecycle (asal PR lama #6, #12, #14).
- PR #33 menggantikan branch device-lab lama (#11) dengan workflow Firebase Test Lab dan instrumentation mainline.
- PR #34 hanya mem-port perubahan yang ditelaah dari PR lama #1: network URL validation/pinning untuk Python-owned fetch, media download isolation, render path confinement dan FFprobe QA. Batas yang tetap dicatat: request internal/segment yt-dlp tidak sepenuhnya berada di bawah transport IP-pinned Python; jangan menyebutnya sandbox egress penuh.
- PR #35 mem-port perubahan kredensial/persistence terpilih dari PR lama #2: API key melalui header, pembatasan redirect origin, serta error saat persistence provider-config gagal.
- PR #36 memperkuat pemilihan model gratis dan transport secret di Android/Bridge; PR #37 mengunci target symlink bootstrap ke staging/app prefix.
- Karena port terukur di atas sudah masuk main, branch PR lama #1–#29 yang ditutup tanpa merge bukan antrean merge. Jangan merge branch tersebut wholesale; hanya port ulang satu temuan spesifik jika ada bukti bahwa baseline terkini masih belum menanganinya.
## Checkpoint mainline — PR #64 (9 Desember 2026)

- PR #64 `fix(media): secure bounded stock and yt-dlp downloads` merged sebagai `0b8f84715490dab5b4f830b522ed3832c7fe4421` dari exact head `03113debd4f73a618a2577796e2aa97995bfafef`.
- `engine/media_fetcher.py`: URL awal unduhan yt-dlp sekarang wajib HTTP(S), tanpa embedded credentials, host lokal/reserved, DNS failure, atau jawaban DNS non-global. Validasi memakai policy `_resolve_public_http_target` yang juga mem-pin address di jalur HTTP Python.
- `engine/fetch.py`: explicit port `0` kini ditolak (tidak dianggap sebagai default port).
- `engine/assets/stock_worker.py`: unduhan stok memakai `_safe_urlopen` dengan IP-pinned public transport dan redirect validation; streaming maksimum 512 MiB, Content-Length/stream checks, minimal payload, temp file satu direktori, fsync, atomic replace. Kegagalan mempertahankan aset lama.
- Tes PR: push run `48217726699` dan PR run `48217775430` masing-masing **SUCCESS 2/2**. Python suite lulus **237 tests**; Android Kotlin/JVM/instrumentation-source compile lulus tanpa APK packaging.
- Post-merge run `48218108242`: Python job SUCCESS; Android compile masih IN_PROGRESS pada checkpoint ini. Jangan sebut post-merge CI penuh lulus sebelum job kedua selesai.

### Batas keamanan yang tetap terbuka
- Guard yt-dlp hanya memvalidasi URL awal sebelum subprocess dipanggil. yt-dlp masih membuat request extractor, redirect, manifest, dan segment melalui networking stack miliknya sendiri. Request internal tersebut belum dipaksa melalui pinned transport/egress policy. Ini residual outbound/SSRF boundary dan belum boleh ditandai CLOSED.
- Unduhan Stock Worker HTTP (jalur Python-owned) menggunakan pinned transport pada setiap request/redirect; itu berbeda dari yt-dlp subprocess dan tidak menutup residual di atas.
- Jangan mengklaim semua media download sudah tersandbox atau SSRF-proof sepenuhnya sampai egress untuk seluruh request yt-dlp terbukti terkendali.

### Repository dan acceptance
- Setelah PR #64: 74 branch refs; 64 historical PR, 33 merged, 31 closed-unmerged, 0 open. Tidak ada ref yang dihapus karena koneksi GitHub belum menyediakan delete-ref action.
- Product readiness tetap NOT READY; audit scorecard retired adalah metrik terpisah. Phase 0 tetap IN PROGRESS / NOT ACCEPTED; Phase 1 belum diotorisasi.
- CI bukan physical-device acceptance. Firebase lane manual dan memerlukan `FIREBASE_SERVICE_ACCOUNT_JSON` serta `FIREBASE_PROJECT_ID`; belum ada bukti runtime Android nyata, Gallery/MediaStore UI, user-driven full E2E, atau live provider zero-cost/billing/quota/fallback.
- Tidak ada APK release build.

## Mainline checkpoint — PR #65 (9 Desember 2026)

- PR #65 `fix(workspaces): reject traversal in workspace path helpers` merged ke `main` sebagai `5201824f1f1714c4c579b0005ef73ed2c60d72fb`; exact PR head `3a8ae73087e31ee5a8485bbedebf3b5a592d91b5`.
- Temuan AUD-136 ditangani dengan modul bersama `engine/workspace_paths.py`. Workspace name wajib satu komponen path; dot segments, separator, control characters, symlinked workspaces root, dan symlinked workspace child ditolak. Reference DNA, asset router, local/stock worker, serta project-facing CLI menggunakan guard yang sama.
- Regression suite baru mencakup valid path, traversal aliases, malformed names, symlink root/child, pencegahan write ke parent, dan call sites Reference DNA/router/workers/CLI.
- Exact-head push run `48219001386` dan PR run `48219040743`: **SUCCESS 2/2**. Python **244 tests PASS**, Node **78 tests PASS**, Android Kotlin/JVM/instrumentation-source compile **PASS**. Post-merge main run `48219303256` pada exact merge SHA `5201824f1f1714c4c579b0005ef73ed2c60d72fb` juga **SUCCESS 2/2**.
- Repository inventory setelah PR #65: **76 branch refs**, **65 PR historis** (34 merged, 31 closed-unmerged), **0 open PR**. Tidak ada branch yang dihapus; koneksi GitHub tidak mengekspos delete-ref.
- Product readiness tetap **NOT READY**; audit deliverable **retired audit scorecard** adalah metrik terpisah. Phase 0 tetap IN PROGRESS / NOT ACCEPTED; Phase 1 belum diotorisasi.
- Hard gates yang masih terbuka: physical ARM64/Termux runtime, FFmpeg/FFprobe nyata, full user-driven UI → AI/assets → render → Gallery/MediaStore → playback/delete/restart, dan live zero-cost provider/billing/quota/fallback.
- Residual yt-dlp egress dari PR #64 tetap terbuka. Branch `fix/ytdlp-forced-public-egress-proxy-20261209` sedang ditinjau terpisah; belum ada integrasi dan belum boleh diklaim sebagai process-level isolation.
- Tidak ada APK release packaging.

## Checkpoint — PR #66 forced yt-dlp public egress (9 Desember 2026)

- Main source baseline: `6cffdacba4b0f28a115d05d66f4be85cde7f98d8` (PR #66 merge).
- PR #66 `fix(media): force yt-dlp through pinned public egress proxy`; exact head `98b850f2060fd164631ec1b4fd32cba985a32eef`; merge `6cffdacba4b0f28a115d05d66f4be85cde7f98d8`.
- `engine/egress_proxy.py`: ephemeral local HTTP proxy binds only to `127.0.0.1`; each absolute HTTP request and HTTPS CONNECT resolves through shared public-address policy, refuses private/reserved/local DNS answers, and dials the validated IP to prevent DNS rebinding. HTTP is restricted to port 80 and HTTPS CONNECT to port 443. HTTPS is tunneled without TLS interception.
- `engine/media_fetcher.py`: yt-dlp is invoked with `--ignore-config`, `--proxy`, `--hls-prefer-native`, protocol-limited format selector (`https?`, `http_dash_segments`, `m3u8_native`), all upper/lowercase proxy environment variables set to loopback, and `NO_PROXY` cleared. Unsupported network downloader protocols are excluded from format selection.
- FFmpeg section-download path is retained; yt-dlp's external FFmpeg downloader receives proxy configuration via its proxy parameter/environment handoff. HLS is forced native so fragment requests use yt-dlp's proxied HTTP stack.
- Exact-head push CI `48220729663`: SUCCESS 2/2. Exact-head PR CI `48220737224`: SUCCESS 2/2. Post-merge CI `48221065806`: SUCCESS 2/2. Python suite: **253 tests passed**; Android Kotlin/JVM/instrumentation-source compile: PASS. No APK packaging.
- PR #65 had already integrated before #66; do not omit its state from current baseline. PR #66 is current integration after PR #65.
- Repository inventory after #66: 76 branch refs; 66 historical PRs (35 merged, 31 closed-unmerged, 0 open). No branch ref deleted; GitHub connection has no delete-ref action.

### Security boundary retained explicitly
- The proxy controls the supported yt-dlp HTTP(S) request paths and blocks non-public targets, but it is not an OS-level firewall, network namespace, or seccomp sandbox. It cannot prove that future/unknown direct-socket code paths outside the configured downloader stack are impossible.
- No physical-device video download has verified the proxy in the actual Android runtime. No live media-provider authentication/rate-limit/billing/zero-cost behavior has been accepted.
- Do not claim complete process-level egress sandboxing or full SSRF closure from source CI alone.

### Product readiness and next blockers
- Product readiness remains **NOT READY**. Historical audit-deliverable completeness **retired audit scorecard** is a separate measure and does not represent app readiness.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**; Phase 1 is not authorized.
- Manual Firebase device lane still requires `FIREBASE_SERVICE_ACCOUNT_JSON` and `FIREBASE_PROJECT_ID`; no physical-device run has been recorded.
- Still unproven: bootstrap and FFmpeg/FFprobe on real Android, production user-driven UI→Bridge→provider→asset→render→Gallery, Android MediaStore/System Gallery, playback/delete/restart recovery, live provider zero-cost pricing/billing/usage/quota/RPM/fallback.
- No release APK build. Do not prioritize packaging until readiness blockers pass.

## AUD-137/AUD-138 checkpoint — PR #66 (9 Desember 2026)

- AUD-137 dan AUD-138 dicatat pada laporan audit Phase 0 Sections 124–125.
- AUD-137: PR #66 memaksa supported yt-dlp HTTP(S) paths melewati loopback proxy yang memvalidasi setiap destination dan mem-pin IP publik; hanya HTTP port 80 / HTTPS port 443, protocol allowlist dan proxy bypass dinonaktifkan. Exact PR push/PR CI dan post-merge CI lulus: 253 Python, 78 Node, Android Kotlin/JVM/instrumentation-source.
- AUD-138: media_fetcher.download() memakai opts.project setelah menyalin hasil ke workspace, menggantikan identifier project_name yang tidak didefinisikan. Regression memeriksa asset file dan JSON success.
- Batas AUD-137: ini application-level HTTP(S) proxy, bukan OS firewall/network namespace/seccomp. Direct socket bypass dari kode extractor/helper lain yang tidak menggunakan HTTP(S) proxy tidak terbukti mustahil. Physical-device dan provider-live acceptance belum dilakukan.
- Baseline source main 6cffdacba4b0f28a115d05d66f4be85cde7f98d8; dokumentasi main kemudian diperbarui melalui checkpoint docs. Product readiness NOT READY; audit completeness retired audit scorecard terpisah; Phase 0 IN PROGRESS/NOT ACCEPTED; Phase 1 unauthorized; no APK.


## Mainline checkpoint — PR #67/#68 (9 Desember 2026)

- PR #67 merged ke main sebagai 57f520d203e49051728794e2fc822af8cd958bb1 dari exact head 54835dc35ec3e968350e34734e42165bd6a9fa85. Media download kini memakai shared workspace name validator; backslash tunggal/nested alias ditolak konsisten. Exact push/PR dan post-merge run 48222656348 SUCCESS 2/2; 253 Python, 78 Node, Android CI.
- PR #68 merged ke main sebagai dcfa6c3828fbca1a4cc01dc4238a13082266ac96 dari exact head f55a9136af0991354a00af93f4f4f8f677e9be36. AUD-140: --project workspace missing/deleted sekarang fail-closed sebelum download atau sebelum copy, bukan status ok/projectFile null. Push/PR runs 48223048775/48223105905 dan post-merge 48223405187 SUCCESS 2/2; 255 Python, 78 Node, Android CI.
- Inventory: 78 branch refs; 68 PR historis (37 merged, 31 closed-unmerged), 0 open. Tidak ada branch ref dihapus.
- Product readiness NOT READY; audit scorecard retired terpisah. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. Hard gates physical Android, FFmpeg/FFprobe, full UI-to-Gallery E2E, dan provider-live tetap terbuka. No APK.


## Current verified checkpoint — 2026-12-09 after PR #72

- Main HEAD: `d1933bfcb5189f432c2efd1d91cb132cef2c5662`; product-source merge for PR #72: `503e40fd308f4730082e83ff92713624356de010`.
- PR #69–#72 are merged. Post-merge Engine Tests run `48248616653` on exact PR #72 merge SHA completed SUCCESS: Python 265, Node 78, Android Kotlin compile, JVM unit tests, instrumentation-source compile.
- No physical Android acceptance, Android FFmpeg/FFprobe execution, UI-driven production E2E, System Gallery/MediaStore validation, restart acceptance, or live zero-cost-provider/billing/quota/fallback test is established by that CI run.
- Remaining Phase 0 hard gates: Termux ARM64 bootstrap and symlink manifest on a real device; Linux runtime/Bridge/loopback; on-device FFmpeg encode and FFprobe inspection; complete project→AI→assets→render→validated output→Gallery workflow; Gallery playback/delete/retry/MediaStore; force-stop/restart recovery; live zero-cost provider evidence.
- Workflow `.github/workflows/android-device-acceptance.yml` is manual and requires repository secret `FIREBASE_SERVICE_ACCOUNT_JSON` and variable `FIREBASE_PROJECT_ID`, or the documented local USB device lane. No physical-device run is claimed.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Phase 1 unauthorized. APK packaging deferred. Numerical scorecards are retired.


## Verified source checkpoint — PR #73 (2026-12-09)

- PR #73 merged to `main` as `23d04adda2c199a7bb1a619013b92312bc1fc150` (AUD-145).
- Runtime Bridge assets now publish through a unique same-directory temporary file, flush/fsync, non-empty validation, and atomic rename. Failure preserves the prior known-good asset and removes temporary files.
- All required Bridge scripts must synchronize before Node starts; process-launch failures return a structured false result instead of escaping lifecycle handling.
- Four JVM regression tests cover successful atomic publish, failed rename preserving last-good, empty asset rejection, and stream read failure cleanup.
- Exact-head CI: runs `48249852102` and `48249858769` SUCCESS. Post-merge main run `48250243890` SUCCESS on merge SHA `23d04adda2c199a7bb1a619013b92312bc1fc150`: Python 265, Node 78, Kotlin compile, JVM unit tests, instrumentation-source compile.
- This remains source/CI evidence. Physical Android storage fault injection, real Bridge restart, on-device FFmpeg/FFprobe, full user-driven UI E2E, MediaStore, and live provider acceptance remain outstanding.
- Phase 0: IN PROGRESS / NOT ACCEPTED. Phase 1 unauthorized. APK deferred. Numeric progress/readiness scorecards remain discontinued.


## Verified checkpoint — PR #74–#78 and acceptance attempts (2026-12-09)

- Main product-source merge PR #78: `0cdf14e6f444caaba49cd32bf9d40b256b89222b`.
- PR #74: runtime setup retry no longer tears down a Bridge process while it is active; exact-head CI run `48251106101` SUCCESS.
- PR #75: Gallery playback/open via FileProvider, confirmed delete action with Gallery refresh, MP4 export to `MediaStore.Video` at `Movies/ContentStudio` using pending/publish semantics, and expanded physical acceptance instrumentation. Exact-head CI runs `48252560385` and `48252573781` SUCCESS (Python, Node, Kotlin, JVM, instrumentation-source compile).
- PR #76: manual live OpenRouter acceptance checks a zero-priced catalog model, real response, actual generation cost, usage, quota, and provider model-fallback candidates. Post-merge CI `48252096539` SUCCESS.
- PR #77: bootstrap reuse now requires executable shell/APT/DPKG, apt configuration, dpkg status, and required paths resolving inside the private prefix. Post-merge CI `48252275866` SUCCESS.
- PR #78: OpenRouter billing audit uses authoritative `X-Generation-Id` before any body ID. Exact-head push/PR CI `48252799124` / `48252812741` and post-merge main CI `48253150073` SUCCESS.
- Physical Android workflow attempt `48252981548` failed at preflight: repository secret `FIREBASE_SERVICE_ACCOUNT_JSON` and variable `FIREBASE_PROJECT_ID` are missing. No APK build, device session, ARM64 bootstrap, FFmpeg/FFprobe, Gallery, or restart test ran.
- Provider live attempt `48253172692` failed at preflight: repository secret `OPENROUTER_API_KEY` is missing. No live provider request or cost/quota evidence was produced.
- The Android device acceptance suite now checks ARM64 ABI, Termux `uname`/dpkg/apt, workspace creation through StudioRepository, FFmpeg source encode, Bridge render, FFprobe output, FileProvider playback stream, MediaStore persistence across app and Bridge restarts, Bridge Gallery deletion, and cleanup.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Phase 1 unauthorized. Release APK deferred. Numeric progress/readiness scorecards remain discontinued.



## Verified checkpoint — Firebase credentials and live free-provider revalidation (2026-12-09)

- Owner configured the required GitHub repository Secrets and Variable. Firebase and OpenRouter preflight validations now pass.
- PR #79 merged: `467f3c9815f35fff9bedee5ae496a5a2739d9961`. Adds safe fallback values for missing push-event dispatch inputs (`akita`, Android 35), a non-empty target guard, and workflow-definition path coverage in Engine Tests. Regression test `tests/test_android_device_workflow_defaults.py`; exact PR CI run `48309921686` SUCCESS.
- Android physical acceptance run `48252981548`, attempt 2: service-account JSON and project target loaded; Android SDK and pinned Termux ARM64 bootstrap passed; debug app and instrumentation test APKs built; Google Cloud auth and gcloud setup passed. Firebase Test Lab rejected environment-catalog access with HTTP 403 Not authorized for project. No device was allocated and no instrumentation test ran. The CI principal needs Test Lab access on the dedicated QA project and the Testing API enabled. Default Firebase results bucket via gcloud requires project `roles/editor`; use only on an isolated QA project, never production. A user-owned results bucket can use Firebase Test Lab Admin plus Firebase Analytics Viewer instead.
- Live OpenRouter zero-cost run `48310129918` SUCCESS. Actual selected model `liquid/lfm-3-1.7b:free`; actual response usage cost `0`; 128 total tokens; answer non-empty; account remains free tier and usage/quota are unchanged. The provider selected a fallback candidate, all advertised candidates had zero input/output price, and no paid model fallback was used.
- Source verifier now allows a zero remaining spend limit to proceed to a real `:free` request, confirms actual `usage.cost` from the completion response (using generation stats only if absent), fails on nonzero cost/HTTP 402, supports structured text responses, uses a larger output budget, and does not permit paid fallback. PR #80 contains the source and deterministic regression coverage; exact-head Android compile CI pending at time of this note.
- Hard gates remain: real Firebase Test Lab physical-device matrix; on-device FFmpeg/FFprobe; actual Gallery and MediaStore behavior; process/app/Bridge restart recovery; full UI-driven production workflow. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; release APK deferred; numeric scorecards retired.


## Post-merge baseline checkpoint — PR #80

- Main HEAD: `817cedf6f639f2dc43595d7e958c54191a9584d6` (PR #80 merge).
- Exact-head CI run `48310683364` and post-merge main CI run `48311122681` both SUCCESS: Python syntax/unit tests; Android Kotlin, JVM unit tests, instrumentation-source compile. No APK packaging.
- Live OpenRouter free acceptance `48310129918` SUCCESS: selected `liquid/lfm-3-1.7b:free`, actual response `usage.cost=0`, 128 tokens, non-empty answer, free tier and usage/quota unchanged. No paid model/fallback; verifier now strictly validates the returned model against the verified `:free` candidate allow-list.
- PR #79 merged as `467f3c9815f35fff9bedee5ae496a5a2739d9961`; push-triggered Test Lab now receives default device `akita` / Android 35; regression CI passed.
- Firebase physical-device attempt `48252981548`, attempt 2: credentials and project target accepted, Android SDK and Termux ARM64 bootstrap SHA-256 verified, QA app + instrumentation APKs built, Google Cloud authentication succeeded. Firebase Test Lab fails with HTTP 403 `Not authorized for project` before device allocation. Owner must enable Testing API and grant service account required Test Lab IAM roles on dedicated QA project (never grant Editor on production). No physical device instrumentation is claimed.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Physical device, on-device FFmpeg/FFprobe, complete UI production flow, Gallery/MediaStore, playback/delete/retry, and restart/recovery gates remain open. Phase 1 unauthorized; release APK deferred; numeric scorecards retired.

## Verified checkpoint — AUD-146 bootstrap path regression and physical retest (2026-12-09)

- Firebase Test Lab run `48313945785`, attempt 3, successfully uploaded APKs and allocated `akita-35-en-portrait`. Raw JUnit matrix `7099146439733329341` was retrieved from GCS and inspected. Result: `test00_cleartextPolicyAllowsOnlyLocalBridgeLoopback` PASS; three tests depending on bootstrap FAILED before FFmpeg/render/Gallery/restart because the Termux symlink manifest path `./etc/apt/trusted.gpg.d/thunder-coding.gpg` was rejected.
- The actual APK-bundled `bootstrap-aarch64.zip` was inspected. Its `SYMLINKS.txt` contains 1,160 relative link paths with a harmless `./` prefix. The bug was in `BootstrapInstaller.resolveArchiveEntryPath()`, which rejected both `.` and `..`.
- PR #81, branch `fix/bootstrap-zip-dot-paths-20261209`, head `fc2000d23386715b85b052288a077cafba505ef6`, allows safe `.` path components while retaining rejection of all `..` components, absolute/drive paths, backslashes, NULs, and canonical paths outside staging. Exact-path and traversal regression tests added.
- Exact-head Engine Tests run `48319834486`: SUCCESS (Python/unit, Node syntax/auth contract, Android Kotlin compile, JVM unit tests, instrumentation-source compile). No release APK packaging. PR #81 remains OPEN pending the on-device result.
- Source/test and workflow evidence have been committed to the audit/handoff/roadmap. Main docs checkpoint: README `2b3fec837ae86bf4630d41517d3738bff3b14743`; SESSION_HANDOFF `d11b8dac22644fc177f285f44e14073dfcb78533`; roadmap branch commit `fe1279e80adb0010ca45c3b7be85842fe0cb480d`; audit branch latest commit `14194823a75fb0d329836dd4f8c951f023d71324`.
- One-shot physical retest run `48320408445` uses the fixed BootstrapInstaller source on branch `test/run-android-physical-acceptance-20261209`. QA Engine Tests run `48320408430` SUCCESS. Physical run has passed credentials/target, Java/SDK, bootstrap download, debug/test APK build, Google auth, and gcloud setup; the physical Firebase instrumentation command is currently IN PROGRESS at this checkpoint.
- Live zero-cost provider smoke test remains valid from run `48310129918`; it does not prove the complete Android UI-driven provider→assets→render workflow.
- Phase 0 remains **IN PROGRESS / NOT ACCEPTED**. Do not claim device bootstrap, FFmpeg/FFprobe, Bridge render, Gallery/MediaStore, playback/delete, or app/Bridge restart passed until run `48320408445` completes and its raw JUnit/logcat are inspected. Phase 1 unauthorized; release APK packaging deferred; numeric scorecards remain retired.


## Latest verified checkpoint — 10 December 2026

- The current product baseline is still `main@a41af3980aa74ad95b766845d6208a2992414a18`. PR #82 is the consolidated, unmerged Android bootstrap/Gallery repair; exact Engine Tests head is `688915b21b03b999c40869d12cca189e50008b26`.
- PR #82 includes the APT HTTPS CA configuration, safe `./` Termux manifest path handling, safe relocation of absolute APT-package symlinks from the old Termux prefix to the app-private prefix (Node/Python/PIP and FFmpeg/FFprobe paths), fail-closed package installation, and support for current and legacy Bridge Gallery response shapes. PR #81 is closed as superseded; its unique source/test change was carried into PR #82.
- Exact PR-head Engine Tests runs `48397177261` and `48397187997` both passed. Evidence: Python 276/276; Node/auth contract 78/78; Android production Kotlin compile, JVM unit tests, and instrumentation-source compile all successful.
- Latest physical evidence remains incomplete. Run `48392269988` reached a real ARM64 Android 35 device, passed through bootstrap/runtime, Node/Python, FFmpeg/FFprobe and Bridge rendering, then exposed the Gallery `general` JSON shape mismatch. That parser defect is fixed in PR #82. Two later Test Lab attempts (`48394353849`, `48395932272`) were blocked before device allocation by `TEST_QUOTA_EXCEEDED`; they are not runtime test failures and do not validate the new symlink/PIP CA fix on device.
- Current QA branch includes an explicit PIP vendored-certifi/OpenSSL CA test. Do not claim it passed until an actual physical-device JUnit result exists.
- Phase 0: **IN PROGRESS / NOT ACCEPTED**. The free OpenRouter zero-cost smoke test is valid but does not prove full UI production flow. Phase 1 remains unauthorized. Release APK packaging remains deferred. Numeric readiness/progress scorecards remain retired.
- Resume from the open PR #82 and existing QA branch. Do not reopen PR #81 or create another overlapping Android bootstrap branch. Re-run physical acceptance only after Firebase Test Lab quota is available; then inspect raw JUnit/logcat and continue closing failures.

## Verified checkpoint — 10 December 2026 (after PR #83)

- Product baseline is `main@cf49ce60088f1a51779977d253939fca0102af23`. PR #82 (`60deb6f9ede7f873eec10eb5934cebe5a483548e`) and PR #83 (`cf49ce60088f1a51779977d253939fca0102af23`) are merged.
- PR #82 integrates the safe Termux `./` symlink-manifest path, private-prefix APT package symlink/CA relocation, fail-closed extraction, and Gallery response-shape compatibility. Its post-merge Engine Tests run `48438322817` is SUCCESS.
- PR #83 closes a residual render status persistence failure path. Render job transitions persist a candidate before changing live in-memory state; terminal failure can remain explicitly visible in the current Bridge process if its manifest cannot be persisted; recovery keeps interrupted jobs visible even when the recovery write fails. Three deterministic `ENOSPC` tests cover transition, terminal fallback, and restart recovery.
- PR #83 exact-head runs `48439033387` (push) and `48439390932` (pull request) both SUCCESS, including Python/Node tests, Android Kotlin compile, JVM tests, and instrumentation-source compile. Post-merge run `48439674485` was still in progress at checkpoint; recheck before claiming baseline post-merge CI complete.
- Current open PR search returned none. Do not merge old branches wholesale; reviewed candidate source/test changes from old render/session remediation branches that were compared are already represented on main. Preserve historical refs until every unique delta is reconciled.
- Physical-device acceptance remains not accepted. Latest Test Lab retries after the Gallery/CA changes were stopped before device allocation with `TEST_QUOTA_EXCEEDED`; no post-fix device result exists. The physical workflow is manual and should be run only when quota is available.
- Existing Android device tests validate bootstrap, FFmpeg/FFprobe, direct Bridge render, Gallery/MediaStore, playback/delete, and process restart. They do not yet validate a complete user-driven Chat UI→live AI→script/scenes/assets→TTS→render→Gallery journey. Do not call this full product E2E.
- A real OpenRouter free request passed in run `48310129918` with actual usage cost `0`, non-empty output, and unchanged free-tier quota; this proves one provider smoke case only.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized. No release APK packaging until all core workflows and acceptance gates are passed and the owner authorizes it.
- Do not use numeric progress/readiness metrics. Keep source CI, provider-live, Android device, and user-flow evidence as distinct test classes.

### Post-merge CI confirmation — PR #83

- Engine Tests run `48439674485` on exact merge SHA `cf49ce60088f1a51779977d253939fca0102af23` completed **SUCCESS**. Both Python/Node and Android Kotlin/JVM/instrumentation-source jobs passed.
- PR #82 post-merge run `48438322817` and PR #83 post-merge run `48439674485` are both successful. The source baseline `cf49ce60088f1a51779977d253939fca0102af23` is fully CI-validated for the Engine Tests workflow.
- Do not infer physical Android acceptance or complete user-driven E2E from CI. Phase 0 remains IN PROGRESS / NOT ACCEPTED; APK release deferred.


## Verified checkpoint — 10 December 2026 (PR #82–#84 integrated)

- Current product source baseline at this checkpoint: `main@3eb51fc600014ccd663871d01c16d4b82d943f29`. PR #82, #83, and #84 are merged; no open product PR was found after PR #84.
- PR #82 (`60deb6f9ede7f873eec10eb5934cebe5a483548e)) hardens Termux bootstrap archive paths, relocates package symlinks/CA paths into the app-private prefix, makes package extraction fail-closed, and supports both current and legacy Gallery response shapes. Post-merge Engine Tests `48438322817`: SUCCESS.
- PR #83 (`cf49ce60088f1a51779977d253939fca0102af23)) hardens render job persistence/recovery when manifest writes fail. Exact-head push/PR runs `48439033387` / `48439390932` and post-merge run `48439674485`: SUCCESS.
- PR #84 / AUD-149 (`3eb51fc600014ccd663871d01c16d4b82d943f29)) hardens Bridge and CLI persistence for Channel DNA, Living Patterns, and global/project Memory. Strict no-follow JSON reads reject symlinks/corruption; atomic writes preserve last-good data; Bridge returns explicit persistence failures; CLI only emits UI sync after confirmed persistence.
- PR #84 exact-head push/PR Engine Tests `48441781072` / `48441790946`: SUCCESS. Python 285/285; Node/Bridge 89/89; Android Kotlin compile, JVM unit tests, and instrumentation-source compile all passed. Post-merge main run `48442216146` on exact merge SHA `3eb51fc600014ccd663871d01c16d4b82d943f29`: SUCCESS with the same jobs passing.
- No release APK was built or packaged. The debug/instrumentation compile path is CI QA only.
- Physical Android acceptance after PR #82 remains unverified: Test Lab attempts `48394353849` and `48395932272` were blocked before device allocation by `TEST_QUOTA_EXCEEDED`. Do not claim the updated PIP CA symlink, Gallery/MediaStore, playback/delete, or restart flows passed on a physical device.
- Existing instrumentation creates fixture workspaces and calls the Bridge render endpoint directly. It still does not prove a complete user-driven Chat UI → free provider AI → script/scenes/assets → TTS → FFmpeg render → Gallery path.
- One OpenRouter free request `48310129918` remains evidence for a single successful zero-cost provider smoke test only; actual usage cost was 0, response non-empty, free quota unchanged.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Phase 1 is unauthorized. APK release remains deferred. Numeric progress/readiness scores remain retired.
- Next work: add a deterministic Chat UI-to-Bridge/engine acceptance test using an isolated local OpenAI-compatible mock endpoint, then run/inspect physical-device acceptance when a real ARM64 device or Test Lab quota is available. Keep mock-flow evidence separate from live zero-cost provider and physical-device evidence.


## Verified checkpoint — 10 December 2026 (PR #82–#85 integrated)

- Product source baseline: `main@fdf42fd38b2fdc7a0d4de143983613d34c476726`. PR #82–#85 merged. PR #86 is an open test-isolation follow-up; its exact-head Python suite passed, Android compile was still running at this checkpoint.
- PR #82 (`60deb6f9ede7f873eec10eb5934cebe5a483548e)): Termux bootstrap/CA hardening, private-prefix package symlink relocation, fail-closed package extraction, and current/legacy Gallery response compatibility. Post-merge Engine Tests `48438322817`: SUCCESS.
- PR #83 (`cf49ce60088f1a51779977d253939fca0102af23)): render job persistence and interrupted-state recovery when manifest writes fail. Exact-head runs `48439033387` / `48439390932` and post-merge run `48439674485`: SUCCESS.
- PR #84 / AUD-149 (`3eb51fc600014ccd663871d01c16d4b82d943f29)): strict no-follow JSON reads and atomic persistence for Channel DNA, Living Patterns, global/project Memory; persistence failures are surfaced rather than reported as success. Exact-head runs `48441781072` / `48441790946` and post-merge run `48442216146`: SUCCESS; Python 285/285, Node/Bridge 89/89, Android Kotlin/JVM/instrumentation compile passed.
- PR #85 / AUD-150 (`fdf42fd38b2fdc7a0d4de143983613d34c476726)): adds Compose instrumentation for Home prompt → Chat UI → ChatController → Bridge → engine through an isolated loopback OpenAI-compatible SSE endpoint. It disables provider fallback, verifies streamed assistant output in UI and reloads Bridge session to assert persisted user/assistant history. No external provider request, API credential, or provider cost is used.
- PR #85 exact-head PR Engine Tests run `48446744629`: SUCCESS. Post-merge main Engine Tests run `48447135519`: SUCCESS on exact merge SHA; Python/unit and Android Kotlin production compile, JVM unit tests, instrumentation-source compile passed. This does not mean the instrumentation test was executed on a physical device.
- PR #86 (`91ba98e0d8c80cef4f5596ae4ffa4d0baac8f5ed)) protects pre-existing user data during the new test: captures/restores active workspace and previous session, asserts a new QA session was created, and deletes only that QA session. Exact-head Python suite SUCCESS; Android compile pending at checkpoint.
- No release APK was built or packaged. CI's Kotlin and instrumentation-source compile is QA validation only.
- Physical Android acceptance remains OPEN: prior Firebase Test Lab attempts `48394353849` and `48395932272` were rejected before device allocation with `TEST_QUOTA_EXCEEDED`. No post-fix PIP CA, Gallery/MediaStore, playback/delete, app/Bridge restart, or Chat UI instrumentation execution is claimed.
- The new local mock test proves the UI/Bridge/engine route deterministically when executed; it is not a substitute for a separate live zero-cost provider acceptance or the complete script/scenes/assets/TTS/render/Gallery production flow.
- One OpenRouter free request `48310129918` remains evidence for a single successful zero-cost provider smoke test only.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Phase 1 remains unauthorized. APK release remains deferred. Numeric progress/readiness scores remain retired.
- Next: finish PR #86 exact-head CI and merge; then execute the full instrumentation suite on ARM64 when Firebase Test Lab quota or a local QA device is available. Separately run the live free-provider and complete production content-to-video workflow, then inspect JUnit/logcat/artifacts before closing Phase 0.



## Verified checkpoint — 10 December 2026 (PR #82–#86 integrated)

- Product source baseline: `main@7ddcc126ecb65c751bbf6c8d7d08733cab521426`. PR #82–#86 merged; no open PR remained at the last repository check.
- PR #82 (`60deb6f9ede7f873eec10eb5934cebe5a483548e)): Termux bootstrap/CA hardening, private-prefix package symlink relocation, fail-closed package extraction, and current/legacy Gallery response compatibility. Post-merge Engine Tests `48438322817`: SUCCESS.
- PR #83 (`cf49ce60088f1a51779977d253939fca0102af23)): render job persistence and interrupted-state recovery when manifest writes fail. Exact-head runs `48439033387` / `48439390932` and post-merge run `48439674485`: SUCCESS.
- PR #84 / AUD-149 (`3eb51fc600014ccd663871d01c16d4b82d943f29)): strict no-follow JSON reads and atomic persistence for Channel DNA, Living Patterns, global/project Memory; persistence failures are surfaced rather than reported as success. Exact-head runs `48441781072` / `48441790946` and post-merge run `48442216146`: SUCCESS.
- PR #85 / AUD-150 (`fdf42fd38b2fdc7a0d4de143983613d34c476726)): adds Compose instrumentation for Home prompt → Chat UI → ChatController → Bridge → engine using a loopback OpenAI-compatible SSE endpoint. Auto fallback is disabled; the test verifies the provider request, streamed assistant output in Chat UI, and persisted user/assistant history. No external provider request, real credential, or provider cost is used. Exact-head PR run `48446744629` and post-merge run `48447135519`: SUCCESS.
- PR #86 (`7ddcc126ecb65c751bbf6c8d7d08733cab521426`): test isolation captures/restores previous workspace and session, asserts a distinct QA session, deletes only the QA session, and restores prior selection. Exact-head PR Engine Tests run `48447268158` and post-merge run `48447928987`: SUCCESS (Python/unit, Android Kotlin production compile, JVM tests, instrumentation-source compile). Push run `48447246978` separately failed during dependency resolution because Maven Central returned HTTP 429; the exact-head PR and post-merge runs both passed.
- No release APK was built or packaged. CI's Android task compiles instrumentation source; it does not execute the test on a physical device.
- Physical Android acceptance remains OPEN: prior Firebase Test Lab attempts `48394353849` and `48395932272` were rejected before device allocation with `TEST_QUOTA_EXCEEDED`. Do not claim post-fix PIP CA, Gallery/MediaStore, playback/delete, app/Bridge restart, or Chat UI instrumentation execution on a device.
- The local mock test proves the deterministic UI/Bridge/engine route only when it is executed; it is not a substitute for live zero-cost provider acceptance or the full script/scenes/assets/TTS/render/Gallery production flow.
- One OpenRouter free request `48310129918` remains evidence for a single successful zero-cost provider smoke test only.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Phase 1 remains unauthorized. APK release remains deferred. Numeric progress/readiness scores remain retired.
- Next: verify post-merge run `48447928987` reaches terminal SUCCESS; execute the full instrumentation suite on ARM64 when Firebase Test Lab quota or a local QA device is available; separately run live free-provider and complete production content-to-video acceptance, then inspect JUnit/logcat/artifacts before closing Phase 0.



## Verified checkpoint — 10 December 2026 (PR #82–#87 integrated)

- Product source baseline: `main@654b7eda6fba0c82d6c428f8dc7dc414f53b4ec7`. PR #82–#87 merged; no open PR remained at the last repository check.
- PR #82 (`60deb6f9ede7f873eec10eb5934cebe5a483548e)): Termux bootstrap/CA hardening, private-prefix package symlink relocation, fail-closed package extraction, and current/legacy Gallery response compatibility. Post-merge Engine Tests `48438322817`: SUCCESS.
- PR #83 (`cf49ce60088f1a51779977d253939fca0102af23`): render job persistence and interrupted-state recovery when manifest writes fail. Exact-head runs `48439033387` / `48439390932` and post-merge run `48439674485`: SUCCESS.
- PR #84 / AUD-149 (`3eb51fc600014ccd663871d01c16d4b82d943f29`): strict no-follow JSON reads and atomic persistence for Channel DNA, Living Patterns, global/project Memory; persistence failures are surfaced rather than reported as success. Exact-head runs `48441781072` / `48441790946` and post-merge run `48442216146`: SUCCESS.
- PR #85 / AUD-150 (`fdf42fd38b2fdc7a0d4de143983613d34c476726`): Compose instrumentation for Home prompt → Chat UI → ChatController → Bridge → engine through a loopback OpenAI-compatible SSE endpoint. Auto fallback disabled; streamed assistant output and persisted user/assistant session history are verified by the test. No external provider request or provider cost is used.
- PR #86 (`7ddcc126ecb65c751bbf6c8d7d08733cab521426`): test isolation preserves previous active workspace/session, asserts a distinct QA session, deletes only the QA session, and restores prior selection.
- PR #87 / AUD-151 (`654b7eda6fba0c82d6c428f8dc7dc414f53b4ec7`): adds a separate ARM64 instrumentation test for free Edge neural TTS → MP3 FFprobe validation → Bridge/FFmpeg render with local deterministic visual → FFmpeg volume analysis to reject silent audio → Gallery indexing. The test cleans only its isolated QA workspace. Exact-head Engine Tests run `48448948955` and post-merge run `48449296374`: SUCCESS (Python/unit, Android Kotlin production compile, JVM tests, instrumentation-source compile).
- CI compile-only evidence: PR #85 exact/post-merge `48446744629` / `48447135519`, PR #86 `48447268158` / `48447928987`, PR #87 exact head `48448948955`. These runs compile instrumentation source; they do not execute tests on a physical device.
- PR #86 push run `48447246978` separately failed at Maven Central dependency resolution with HTTP 429; exact-head PR and post-merge runs passed.
- No release APK was built or packaged.
- Physical Android acceptance remains OPEN: prior Firebase Test Lab attempts `48394353849` and `48395932272` were rejected before device allocation with `TEST_QUOTA_EXCEEDED`. Do not claim post-fix PIP CA, Chat UI, Edge TTS, FFmpeg muxing, Gallery/MediaStore, playback/delete, app/Bridge restart, or full content pipeline passed on device without JUnit/logcat evidence.
- Edge TTS currently requires internet and installs `edge-tts` through pip if absent. It has no paid provider API key, but is not offline and depends on an external service whose availability/terms can change.
- The local mock test proves deterministic UI/Bridge/engine flow only when executed; it is not a substitute for live zero-cost AI provider acceptance. The TTS test uses a local visual fixture and does not prove AI script/scenes/assets generation.
- One OpenRouter free request `48310129918` remains evidence for a single successful zero-cost provider smoke test only.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Phase 1 remains unauthorized. APK release remains deferred. Numeric progress/readiness scores remain retired.
- Next: verify post-merge run `48449296374` reaches terminal SUCCESS; execute the full instrumentation suite on ARM64 when Firebase Test Lab quota or a local QA device is available; separately run live free-provider and full script/scenes/assets/TTS/render/Gallery acceptance, then inspect JUnit/logcat/artifacts before closing Phase 0.



## Verified checkpoint — 10 December 2026 (PR #82–#88 integrated)

- Product source baseline: `main@7e30be117aa277507a2a000bdf20fdb959d42351`. PR #82–#88 merged; no open PR remained at the last repository check.
- PR #82 (`60deb6f9ede7f873eec10eb5934cebe5a483548e)): Termux bootstrap/CA hardening, private-prefix package symlink relocation, fail-closed package extraction, and current/legacy Gallery response compatibility. Post-merge Engine Tests `48438322817`: SUCCESS.
- PR #83 (`cf49ce60088f1a51779977d253939fca0102af23`): render job persistence and interrupted-state recovery when manifest writes fail. Exact-head runs `48439033387` / `48439390932` and post-merge run `48439674485`: SUCCESS.
- PR #84 / AUD-149 (`3eb51fc600014ccd663871d01c16d4b82d943f29`): strict no-follow JSON reads and atomic persistence for Channel DNA, Living Patterns, global/project Memory; persistence failures are surfaced rather than reported as success. Exact-head runs `48441781072` / `48441790946` and post-merge run `48442216146`: SUCCESS.
- PR #85 / AUD-150 (`fdf42fd38b2fdc7a0d4de143983613d34c476726`): Compose instrumentation for Home prompt → Chat UI → ChatController → Bridge → engine through a loopback OpenAI-compatible SSE endpoint. Auto fallback disabled; streamed assistant output and persisted user/assistant session history are verified by the test. No external provider request or provider cost is used.
- PR #86 (`7ddcc126ecb65c751bbf6c8d7d08733cab521426`): test isolation captures/restores previous workspace and session, asserts a distinct QA session, deletes only the QA session, and restores prior selection.
- PR #87 / AUD-151 (`654b7eda6fba0c82d6c428f8dc7dc414f53b4ec7`): adds separate ARM64 instrumentation for free Edge neural TTS → MP3 FFprobe validation → Bridge/FFmpeg render with local visual → FFmpeg volume analysis to reject silent audio → Gallery indexing. Exact-head run `48448948955` and post-merge run `48449296374`: SUCCESS.
- PR #88 / AUD-152 (`7e30be117aa277507a2a000bdf20fdb959d42351`): pins Edge TTS runtime dependency to `7.4.2`, verifies installed distribution version through `importlib.metadata`, and returns a clear HTTP 503 before spawning TTS if the exact package cannot be installed/verified. Exact-head push runs `48449912214` / `48449894983` and post-merge run `48450347383`: SUCCESS; Python 285/285, Node/Bridge 91/91, Android Kotlin production compile, JVM tests, instrumentation-source compile passed.
- No release APK was built or packaged. CI compiles instrumentation source; it does not execute Chat UI or TTS tests on a physical device.
- Physical Android acceptance remains OPEN: prior Firebase Test Lab attempts `48394353849` and `48395932272` were rejected before device allocation with `TEST_QUOTA_EXCEEDED`. Do not claim post-fix PIP CA, Chat UI, Edge TTS, FFmpeg muxing, Gallery/MediaStore, playback/delete, app/Bridge restart, or full content pipeline passed on device without JUnit/logcat evidence.
- Edge TTS 7.4.2 is an online third-party client for Microsoft Edge's neural voice service; no paid API key is required, but it needs network access and is not offline TTS.
- The local mock test proves deterministic UI/Bridge/engine flow only when executed; it is not a substitute for live zero-cost AI provider acceptance. The TTS test uses a local visual fixture and does not prove AI script/scenes/assets generation.
- One OpenRouter free request `48310129918` remains evidence for a single successful zero-cost provider smoke test only.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Phase 1 remains unauthorized. APK release remains deferred. Numeric progress/readiness scores remain retired.
- Next: verify post-merge run `48450347383` reaches terminal SUCCESS; execute the full instrumentation suite on ARM64 when Firebase Test Lab quota or a local QA device is available; separately run live free-provider and full script/scenes/assets/TTS/render/Gallery acceptance, then inspect JUnit/logcat/artifacts before closing Phase 0.



## Verified checkpoint — 10 December 2026 (PR #82–#89 integrated)

- Product source baseline: `main@35804bc4236236661de77fddc7106bd82edc3aab`. PR #82–#89 merged; no open PR remained at the last repository check.
- PR #82 (`60deb6f9ede7f873eec10eb5934cebe5a483548e)): Termux bootstrap/CA hardening, private-prefix package symlink relocation, fail-closed package extraction, and current/legacy Gallery response compatibility. Post-merge Engine Tests `48438322817`: SUCCESS.
- PR #83 (`cf49ce60088f1a51779977d253939fca0102af23`): render job persistence and interrupted-state recovery when manifest writes fail. Exact-head runs `48439033387` / `48439390932` and post-merge run `48439674485`: SUCCESS.
- PR #84 / AUD-149 (`3eb51fc600014ccd663871d01c16d4b82d943f29`): strict no-follow JSON reads and atomic persistence for Channel DNA, Living Patterns, global/project Memory; persistence failures are surfaced rather than reported as success. Exact-head runs `48441781072` / `48441790946` and post-merge run `48442216146`: SUCCESS.
- PR #85 / AUD-150 (`fdf42fd38b2fdc7a0d4de143983613d34c476726`): Compose instrumentation for Home prompt → Chat UI → ChatController → Bridge → engine through a loopback OpenAI-compatible SSE endpoint. Auto fallback disabled; streamed assistant output and persisted user/assistant session history are verified by the test. No external provider request or provider cost is used.
- PR #86 (`7ddcc126ecb65c751bbf6c8d7d08733cab521426`): test isolation captures/restores previous workspace and session, asserts a distinct QA session, deletes only the QA session, and restores prior selection.
- PR #87 / AUD-151 (`654b7eda6fba0c82d6c428f8dc7dc414f53b4ec7`): adds separate ARM64 instrumentation for free Edge neural TTS → MP3 FFprobe validation → Bridge/FFmpeg render with local visual → FFmpeg volume analysis to reject silent audio → Gallery indexing. Exact-head run `48448948955` and post-merge run `48449296374`: SUCCESS.
- PR #88 / AUD-152 (`7e30be117aa277507a2a000bdf20fdb959d42351`): pins Edge TTS runtime dependency to `7.4.2`, verifies installed distribution version through `importlib.metadata`, and returns a clear HTTP 503 before spawning TTS if the exact package cannot be installed/verified. Exact-head runs `48449912214` / `48449894983` and post-merge run `48450347383`: SUCCESS; Python 285/285, Node/Bridge 91/91, Android Kotlin production compile, JVM tests, instrumentation-source compile passed.
- PR #89 / AUD-153 (`35804bc4236236661de77fddc7106bd82edc3aab`): extends the Home-to-Chat local-provider instrumentation with three streamed `run_studio_cli` tool calls to create a QA project, persist a three-beat script, and split it into scenes. The test verifies tool schema, three tool-result messages, project metadata, exact script content, and scene narrations; it removes only QA data and restores prior user state. Exact-head PR run `48451206333` and push run `48451147979`: SUCCESS; Python 285/285, Node/Bridge 91/91, Android Kotlin production compile, JVM tests, instrumentation-source compile passed. Post-merge run `48451567941`: SUCCESS for Python 285/285, Node/Bridge 91/91, Android Kotlin production compile, JVM tests, and instrumentation-source compile.
- No release APK was built or packaged. CI compiles instrumentation source; it does not execute Chat UI or TTS tests on a physical device.
- Physical Android acceptance remains OPEN: prior Firebase Test Lab attempts `48394353849` and `48395932272` were rejected before device allocation with `TEST_QUOTA_EXCEEDED`. Do not claim post-fix PIP CA, Chat UI, CLI tool execution, Edge TTS, FFmpeg muxing, Gallery/MediaStore, playback/delete, app/Bridge restart, or full content pipeline passed on device without JUnit/logcat evidence.
- Edge TTS 7.4.2 is an online third-party client for Microsoft Edge's neural voice service; no paid API key is required, but it needs network access and is not offline TTS.
- The local mock test proves deterministic UI/Bridge/engine/CLI flow only when executed; it is not a substitute for live zero-cost AI provider acceptance. The TTS test uses a local visual fixture and does not prove stock asset search/download.
- One OpenRouter free request `48310129918` remains evidence for a single successful zero-cost provider smoke test only.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Phase 1 remains unauthorized. APK release remains deferred. Numeric progress/readiness scores remain retired.
- Next: verify post-merge run `48451567941` reaches terminal SUCCESS; execute the full instrumentation suite on ARM64 when Firebase Test Lab quota or a local QA device is available; separately run live free-provider and stock asset → scene assignment → TTS → render/Gallery acceptance, then inspect JUnit/logcat/artifacts before closing Phase 0.
 
## Active remediation checkpoint — 10 December 2026 (PR #90, post-emulator failure)
 
- Product baseline remains `main@ce067d4e411948d68f4706f663eed83d253958a3`. Active branch: `test/phase0-live-provider-ui-acceptance-20261210`. PR #90 remains OPEN / UNMERGED. Current code head at checkpoint: `40a36eaf0f4981977626eb5be11ccb615e3f60bc`.
- The prior exact-head emulator run `48503590287` failed. Its uploaded artifact `16382186388` was downloaded and inspected (JUnit XML, per-class HTML reports, and full logcat). `DeviceAcceptanceTest` passed all five tests on the x86_64/API 35 emulator: cleartext policy; bootstrap + FFmpeg/FFprobe render + Gallery publish; Gallery/file persistence after app restart; Bridge restart recovery; Edge neural TTS muxed into render + Gallery. This is emulator evidence only, not physical ARM64 evidence.
- Two independent failures were confirmed in the same run:
  1. `ChatUiLocalProviderAcceptanceTest` crashed the app process during the Home → Chat → local-provider/tool round trip. Logcat stack: `IllegalArgumentException: measure is called on a deactivated node` inside Compose LazyList measure. The relevant UI conditionally removed the Chat `LazyColumn` while keeping a `LazyListState` and scroll effects alive.
  2. `MediaAcquisitionAcceptanceTest` received a YouTube bot challenge, then the Termux Python 3.14 parent process itself aborted with Scudo `corrupted chunk header`, SIGABRT / exit 134. Tombstone command line identifies `python3 engine/media_fetcher.py search ...`; the native abort is real and must not be converted into an upstream/environment skip. Existing `YtDlpSearchOutcome` guard correctly treats exit 134 as fatal.
- Remediation committed on PR #90:
  - `f5b0cc51d6e77c9e551e5096f2491456d278c18c`: `ChatScreen.kt` keeps the `LazyColumn` mounted in both empty and populated states, puts the guided empty state into a lazy-list item, and scrolls to the correct item offset (+1 for the leading spacer). This targets the observed deactivated-node lifecycle path; runtime re-verification is pending.
  - `40a36eaf0f4981977626eb5be11ccb615e3f60bc`: `egress_proxy.py` no longer closes socket objects from the coordinator thread; it signals active sockets and leaves final `close()` to the owning request handlers. `tests/test_egress_proxy_lifecycle.py` now asserts no cross-thread close and retains the real idle-CONNECT shutdown test. This is a targeted mitigation for the observed Scudo teardown crash; the causal relationship must be confirmed by the next emulator run, not assumed.
- Exact-head verification for `40a36eaf0f4981977626eb5be11ccb615e3f60bc`: Engine Tests push run `48505987387` and PR run `48505995180`; Python syntax/unit + Node/Bridge job completed SUCCESS, Android Kotlin/JVM/instrumentation-source compile was IN PROGRESS at this checkpoint. Android Emulator Acceptance run `48505995134` was IN PROGRESS. Do not record these as fully green until terminal results and JUnit/logcat are inspected.
- The standard emulator workflow still skips the optional live OpenRouter test by design; this run does not prove real-provider Chat UI. No new physical ARM64 Firebase Test Lab execution is evidenced here. PR #90 remains open under its explicit live-provider + physical ARM64 acceptance boundary.
- No release APK was packaged. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 remains unauthorized; APK packaging remains deferred. Numeric progress/readiness scorecards remain retired.
- Next action: inspect the terminal exact-head Engine Tests and Emulator Acceptance results for `40a36eaf0f4981977626eb5be11ccb615e3f60bc`; retrieve and inspect the new JUnit/logcat artifact. If either defect persists, trace its new stack/process evidence before the next code edit. Keep live OpenRouter, physical ARM64, and full user production flow acceptance as separate gates.

 
## Latest verified continuation checkpoint — 10 December 2026 (PR #90, head 0f5ed08)

- Repository baseline: `main@ce067d4e411948d68f4706f663eed83d253958a3`. Single active work stream: branch `test/phase0-live-provider-ui-acceptance-20261210`; PR #90 remains OPEN / UNMERGED with head `0f5ed08c2c97f3c6224cf07915aab21fde519b5e`. Do not create parallel remediation branches or restart completed audits.
- Latest exact-head Engine Tests PR run `48506169405`: SUCCESS. Latest exact-head Android Emulator Acceptance run `48506169394`: IN PROGRESS at the instrumentation step when checked. SDK setup, x86_64 Termux bootstrap checksum verification, and emulator-only debug/instrumentation APK assembly had completed successfully. The optional live OpenRouter preflight was SKIPPED because this is the normal PR trigger; it is not live-provider evidence.
- Latest relevant failed runtime evidence remains emulator run `48503590287`, artifact `16382186388`: Compose Chat UI crash (`measure is called on a deactivated node`) and Termux Python/yt-dlp Scudo allocator corruption / SIGABRT (exit 134). These were genuine failures, not environmental skips.
- Fixes are already committed on this same PR branch: `f5b0cc51d6e77c9e551e5096f2491456d278c18c` keeps Chat LazyColumn mounted across empty/populated states and corrects scroll indexing; `40a36eaf0f4981977626eb5be11ccb615e3f60bc` changes egress-proxy shutdown so the coordinator signals active sockets and owning handler threads perform final close, with lifecycle regression coverage. These fixes are NOT yet considered runtime-verified; await and inspect run `48506169394` JUnit + logcat.
- Physical Android ARM64 acceptance and real OpenRouter Chat UI → Master CLI tool execution are still NOT ACCEPTED. Physical workflow requires repository secret `FIREBASE_SERVICE_ACCOUNT_JSON`, secret `OPENROUTER_API_KEY`, and variable `FIREBASE_PROJECT_ID`; Firebase Test Lab must actually allocate the device. The GitHub connector available in this session has read/write contents/PR capabilities but no workflow_dispatch action, so no claim that the physical workflow was launched is permitted.
- Separate full-product gate remains open: real prompt → generated script/scenes → stock/generated asset search and download → per-scene assignment → TTS/audio → FFmpeg/FFprobe final render → Gallery/MediaStore → playback/delete/retry → app and Bridge restart/recovery. Existing emulator tests cover bounded segments only; controlled W3C sample download is not proof of YouTube media extraction.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 remains unauthorized. No release APK packaging. Do not use numeric progress percentages or readiness scores.
- Immediate next action: inspect terminal outcome and artifact for `48506169394`; if it fails, use its JUnit/logcat to isolate the failing assertion/process and patch only that failure on this branch. If it passes, record the exact test counts and limits, then pursue the physical ARM64 + live-provider lane and remaining end-to-end production-flow gaps. Always update this memory and SESSION_HANDOFF after each meaningful durable batch.


## Verified continuation checkpoint — 10 December 2026 (PR #90 emulator runtime acceptance)

- Repository baseline remains `main@ce067d4e411948d68f4706f663eed83d253958a3`. One active remediation/acceptance branch remains `test/phase0-live-provider-ui-acceptance-20261210`; PR #90 remains OPEN / UNMERGED. The product source and tests verified in this checkpoint are at `1cf212e504ba2b30f20942cc9101ae0739e49bbc`. Current branch will receive a docs/CI-only commit to this memory checkpoint and emulator workflow concurrency policy; that commit does not change the product code that was tested.
- Exact-head Engine Tests run `48507168298`: terminal SUCCESS. Verified from its job logs: Python unittest **299/299 OK**; Node/Bridge **91/91 passed, 0 failed**; Android Kotlin production compile, JVM unit tests, and instrumentation-source compile/build succeeded. The normal Engine Tests lane did not package a release APK.
- Android Emulator Acceptance run `48507168209`: terminal SUCCESS. Evidence artifact `16385402489` (`android-emulator-acceptance-evidence`, 2,091,849 bytes, SHA-256 `56f011518f3b082455eea3d66ca3f2c42718d7c9067784f8cf4bd6f97cb6f92c`). JUnit: **7 tests, 0 failures, 0 errors, 0 skipped** on Android API 35, ABI `x86_64`.
- The seven passing instrumentation tests cover: Home Chat UI with a configured local test provider and persisted Bridge session; cleartext/network policy restricted to local Bridge loopback; Termux bootstrap and real FFmpeg/FFprobe render/publish to Gallery; Gallery and rendered-file persistence across app-process restart; Bridge-process restart recovery; free Edge neural TTS muxed into an FFmpeg render and Gallery; yt-dlp plus stock scraper media acquisition and Gallery assertions. This is emulator evidence, not ARM64 physical-device evidence.
- Full logcat artifact scan of `artifacts/android-emulator-logcat.txt`: zero occurrences of `Scudo ERROR`, `corrupted chunk header`, `SIGABRT`, `SIGSEGV`, `Fatal signal`, Compose `measure is called on a deactivated node`, `FATAL EXCEPTION`, and `ANR in`. Therefore both previously observed runtime regressions (Compose LazyList deactivated-node crash and Python/yt-dlp Scudo teardown crash) did not reproduce on this x86_64 API 35 emulator run after the same-branch fixes. Do not generalize this result to physical ARM64 until the physical lane passes.
- Media acquisition boundary: the emulator test installed yt-dlp `2026.12.06`; YouTube extractor search was explicitly recorded as `[NOT-VERIFIED]` because public CI egress received YouTube's sign-in/bot-protection challenge. Do not say YouTube search or a YouTube media download passed. The same test did pass its controlled W3C Sintel sample-media download/FFprobe QA/project-copy assertions and Wikimedia stock search/download plus Gallery visibility assertions.
- Chat/provider boundary: `homePromptStreamsFromConfiguredLocalProviderAndPersistsSession` is a deterministic local-provider test. The optional live OpenRouter preflight and `OpenRouterFreeChatUiAcceptanceTest` were SKIPPED on the standard `pull_request` trigger. No external provider Chat UI + Master CLI tool round-trip is proven by run `48507168209`. A separate earlier one-off free OpenRouter API smoke test is not equivalent to this UI acceptance.
- Physical-device boundary: no physical ARM64 device was used in this latest pass. The manual Firebase lane requires repository secret `FIREBASE_SERVICE_ACCOUNT_JSON`, secret `OPENROUTER_API_KEY`, and variable `FIREBASE_PROJECT_ID`, and actual Test Lab device allocation. This session's GitHub connector exposes no `workflow_dispatch` action, so do not claim it was launched. Emulator success must not replace the physical ARM64 gate.
- Full-product boundary remains open: one fully integrated, real user flow from prompt → external free AI → script/scenes → per-scene stock/generated assets and actual acquisition → TTS/audio → FFmpeg/FFprobe final video → Gallery/MediaStore → playback/delete/retry → app/Bridge restart/recovery has not yet been proven as one uninterrupted user journey. Current tests validate bounded parts in separate instrumentation cases.
- Workflow reliability fix in this checkpoint: `.github/workflows/android-emulator-acceptance.yml` changes the PR emulator concurrency policy from `cancel-in-progress: true` to `false`. Run `48506169394` had been canceled after a documentation-only PR sync while its instrumentation had only just started; it produced no valid JUnit result and must not count as a product test. Replacement run `48507168209` completed successfully. The new policy prevents a subsequent PR sync from canceling an already-running emulator acceptance; a new run queues instead.
- No release APK was produced or prioritized. The emulator workflow creates only temporary test APKs as test inputs. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 remains unauthorized. Numeric progress/readiness scores remain retired.
- Immediate next gates: obtain actual physical ARM64 acceptance with live zero-cost provider Chat UI + Master CLI tool evidence; continue closing the integrated real content-to-video workflow gaps using concrete failures only; rerun regression after source changes. Keep work on this single PR branch and update this memory/handoff after every durable batch.

## Verified continuation checkpoint — 10 December 2026 (PR #90 emulator run #51)

- Main baseline tetap `ce067d4e411948d68f4706f663eed83d253958a3`. PR #90 masih OPEN / UNMERGED pada branch `test/phase0-live-provider-ui-acceptance-20261210`; source/test yang diuji ada pada head `33d5dbe0f87114d0f4b32f8d1c5e62f8e05f45d4`. Pembaruan dokumen ini merupakan commit dokumentasi saja dan tidak mengubah source yang diuji.
- Engine Tests PR run `48509102673` (#1433): terminal SUCCESS. Job Python: 299/299 unit tests lulus; Node/Bridge: 91/91 lulus; Android production Kotlin compile, JVM tests, serta instrumentation-source compile/build lulus. Tidak ada release APK packaging.
- Android Emulator Acceptance run `48509102499` (#51): terminal SUCCESS. Artifact `16386295364`, `android-emulator-acceptance-evidence.zip` (1,918,550 bytes). JUnit XML aktual: 7 tests, 0 failures, 0 errors, 0 skipped; Android API 35, ABI `x86_64`.
- Tujuh test lulus: Home → Chat UI → configured local/mock provider dan persistensi Bridge session; kebijakan cleartext hanya untuk Bridge loopback; Termux bootstrap + FFmpeg/FFprobe render + Gallery publish; Gallery/output tetap tersedia setelah app-process restart; Bridge-process restart recovery; Edge neural TTS dimux ke hasil FFmpeg dan masuk Gallery; yt-dlp + stock scraper media acquisition dan Gallery assertions.
- Logcat penuh run #51 diperiksa. Tidak ditemukan `Scudo ERROR`, `corrupted chunk header`, `SIGABRT`, `SIGSEGV`, `Fatal signal`, Compose `measure is called on a deactivated node`, `FATAL EXCEPTION`, atau `ANR in`. Dua signature crash yang pernah teramati sebelumnya tidak muncul pada emulator API 35 x86_64 ini; hasil ini bukan bukti ARM64 fisik.
- Batas media acquisition: yt-dlp `2026.12.06` berhasil dipasang. YouTube search/extractor mendapat sign-in/bot-protection challenge dari public CI egress dan ditandai eksplisit `[NOT-VERIFIED]`; tidak boleh diklaim sebagai YouTube search/download yang berhasil. Download sample media W3C Sintel terkendali, FFprobe QA dan copy ke project/library berhasil; Wikimedia stock search/download serta Gallery assertions berhasil.
- Batas AI/provider: Chat UI yang lulus menggunakan local/mock provider. Langkah optional OpenRouter live dan `OpenRouterFreeChatUiAcceptanceTest` SKIPPED pada pull_request trigger. Tidak ada bukti run ini bahwa provider eksternal live menjalankan Chat UI + Master CLI tools.
- Batas perangkat: tidak ada perangkat Android fisik pada run ini. Workflow Firebase ARM64 tetap manual (`workflow_dispatch`) dan membutuhkan secret `FIREBASE_SERVICE_ACCOUNT_JSON`, secret `OPENROUTER_API_KEY`, variable `FIREBASE_PROJECT_ID`, serta alokasi perangkat Test Lab. Konektor GitHub pada sesi ini tidak menyediakan aksi dispatch workflow; tidak ada klaim workflow fisik diluncurkan. Riwayat quota Test Lab sebelumnya juga harus diperlakukan sebagai blocker sampai ada run baru dengan alokasi device dan JUnit/logcat.
- Full production flow masih belum terbukti sebagai satu user journey: prompt → external free AI/tool calls → script/scenes → pencarian dan unduhan aset nyata → assignment ke tiap scene → TTS/audio → render FFmpeg/FFprobe → Gallery/MediaStore → playback/delete/retry → app/Bridge restart/recovery. Tes saat ini masih menguji beberapa bagian secara terpisah dan YouTube acquisition belum terverifikasi.
- Status: Phase 0 tetap IN PROGRESS / NOT ACCEPTED; Phase 1 belum diotorisasi; release APK ditunda; numeric progress/readiness score retired.
- Next: lanjutkan hanya di PR #90 dan cari jalur uji ARM64 fisik yang diotorisasi untuk menjalankan workflow manual beserta live OpenRouter Chat UI + Master CLI. Sesudah itu tutup gap full production workflow dengan artefak JUnit/logcat dan hasil render yang dapat diperiksa. Jangan menganggap lulus emulator atau kompilasi sebagai penerimaan perangkat/produk penuh.



## Verified continuation checkpoint — 10 December 2026 (media assignment + proxy shutdown remediation)

- Main baseline remains `ce067d4e411948d68f4706f663eed83d253958a3`; one active work stream remains PR #90 / branch `test/phase0-live-provider-ui-acceptance-20261210`. Source head verified: `8d329bd90f39d3945802569ee443055b64676ec2`. This checkpoint updates documentation only.
- AUD-154 confirmed and fixed: Master CLI `media assign` read obsolete downloader response fields (`project_path`/`file_path`) while current `media_fetcher.py download` returns `projectFile`. The previous string-prefix path check could also accept a sibling path with the same prefix, and scene validation occurred after downloading. Commit `29bed47d3b692f65dd1cb76dedbcfcb0fb918c19` adds pre-download index validation, reads the actual response field, canonical workspace confinement, regular-file check, and post-download metadata revalidation. Four regression tests cover the response contract and path/index failures.
- Android Chat acceptance was expanded at `6c06d64a9f0bbe593c2fb702988d669a2a36b02a`: both deterministic local-provider and optional live OpenRouter Chat UI flows now request a fourth Master CLI call to download the controlled W3C sample and attach it to scene 0, then assert a project-relative `assets/` file exists. QA cleanup removes only the matching uniquely named library copy and its isolated workspace. This extension awaits a terminal emulator run at or after that source change.
- Android Emulator run `48574412163` on head `f7c9552f51ad79961f035cc6d570c102d626e153` FAILED in Media Acquisition. Actual logcat/tombstone showed Python 3.14 parent-process Scudo `corrupted chunk header` / `SIGABRT` (exit 134) while `engine/media_fetcher.py search --source ytdlp` was returning from a YouTube sign-in/bot challenge. This is a genuine runtime crash, not an allowed environment skip; `isRecoverableYtDlpBotChallenge` correctly rejects signal exits and native crash markers.
- Hypothesis from the teardown path: coordinator-thread `socket.shutdown()` raced the handler thread's socketserver `rfile/wfile` wrappers. Commit `8d329bd90f39d3945802569ee443055b64676ec2` changes proxy shutdown to set the shutdown event only; relay handlers observe it and own their socket teardown. The lifecycle regression now verifies the coordinator does not call handler-owned socket `shutdown()` or `close()`, while idle CONNECT relays still terminate within the existing bound. Root cause is NOT considered runtime-fixed until a new emulator JUnit/logcat run passes without Scudo/SIGABRT.
- Exact-head Engine Tests for `8d329bd90f39d3945802569ee443055b64676ec2`: runs `48576501945` (PR) and `48576516343` (push) both SUCCESS. Confirmed Python 303/303, Node/Bridge 91/91, Android production Kotlin compile, JVM unit tests, and instrumentation-source compile. Targeted new lifecycle tests `test_shutdown_signals_handlers_without_mutating_handler_owned_sockets` and `test_context_exit_terminates_idle_connect_relay_threads` passed. No release APK packaging.
- Emulator evidence remains separate from ARM64 physical-device acceptance. The emulator run for head `8d329bd` was still pending at this checkpoint; an earlier emulator run `48575401607` for `29bed47` was still in progress. Do not treat either as PASS or as failure until its terminal artifacts are inspected.
- Additional source-contract finding to remediate next: Master CLI `cmd_voice_generate()` still invokes `sys.executable -m edge_tts` directly, bypassing the Bridge `/tts` route that pins and verifies `edge-tts==7.4.2` and returns HTTP 503 on install/verification failure. Align CLI voice generation with the application's pinned TTS contract and add regression tests before claiming parity.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; physical ARM64 Test Lab + live OpenRouter Chat UI/Master CLI and one uninterrupted prompt → scenes → stock assets → per-scene assignment → TTS → FFmpeg/FFprobe render → Gallery/MediaStore → playback/delete/retry → app/Bridge recovery journey remain open. Phase 1 unauthorized; APK release deferred; numeric progress/readiness scores retired.
- Next: inspect terminal emulator JUnit/logcat for head `8d329bd`; if no Scudo crash, verify the extended four-call Chat UI media assignment run once it executes. Then fix CLI TTS contract mismatch and extend the single user journey without weakening any acceptance gate.


## Durable checkpoint — 11 December 2026 (Jakarta) — PR #90 head b1a387d8

- Active repository baseline remains `main@ce067d4e411948d68f4706f663eed83d253958a3`; PR #90 is still OPEN / UNMERGED. Single working branch: `test/phase0-live-provider-ui-acceptance-20261210`. Product/workflow head at this checkpoint: `b1a387d8e1ab7029833c2c3eb4e75291fce7cc7a`.
- The prior emulator failure on head `7a008659143bef80e57282be044b6b5fb26d0f86` (run `48581335371`) was a stale test assertion, not a production crash: the expanded local-provider Chat prompt changed from the old "project and three-scene script" wording to "Use run_studio_cli in this exact order", but two assertions still searched the old phrase. Commit `3667a64893e2af53a7544e61590d8d40bf0439cc` updates those request/history assertions to the current prompt wording without weakening tool-call count, project, media, voice, or render checks. The failing head must not count as a successful acceptance.
- Chat UI acceptance at `7a008659` had been expanded to three local-provider requests and eight Master CLI calls across tool turns: project create, script set, scene split, controlled W3C media assign, assign visuals to remaining scenes, Edge neural voice generate, and render start. It then checks session persistence, every scene's project-relative media, completed render job, FFprobe metadata, Bridge Gallery, and MediaStore playback. Because run `48581335371` failed on the stale string assertions, these production-flow assertions are NOT yet accepted until a later terminal emulator JUnit/logcat passes.
- Scene contract fix on current head `b1a387d8`: `engine/studio_cli.py` now generates complete scene metadata from the script and Reference DNA: source_type, visual_goal, keywords, style_anchor, stable deterministic seed, optional long-form chapter; blank scripts are rejected rather than generating an empty scene list. `engine/reference_dna.py` default asset source order is now stock → generate → clip → graphic → local, while an explicit DNA priority remains honored. Android Chat UI acceptance asserts those fields on the project created by the local provider. Python unit tests were updated.
- Exact-head Engine Tests push run `48675500663` on `b1a387d8`: terminal SUCCESS. Actual logs: Python **310/310 OK**; Node/Bridge **91/91 passed, 0 failed**; Android production Kotlin compile, JVM tests and instrumentation-source compile/build all succeeded. No release APK was packaged.
- Exact-head Engine Tests PR run `48675511002`: was IN PROGRESS at last status query. Exact-head Android Emulator Acceptance PR run `48675511055`: PENDING at last query. Older emulator run `48675273503` on head `3667a648` was still in progress in APK-build stage. Do not treat any of these as a terminal emulator result. Workflow concurrency for emulator is configured `cancel-in-progress: false`; new PR sync must queue rather than cancel an active run.
- Existing Master CLI voice generation is already aligned to Bridge `POST /tts`, which owns pinned `edge-tts==7.4.2` installation/version verification; the CLI checks the Bridge filename/relative path/size and rejects missing or invalid outputs. Regression suite `tests/test_studio_cli_tts_bridge.py` covers this. This was an old handoff item and is no longer an open source mismatch.
- Integrated acceptance status: the expanded Chat UI test uses a deterministic local OpenAI-compatible provider, a controlled W3C sample download, media assignment, voice generation and render/Gallery on one project. It is not external-provider proof, and it does not yet exercise automatic stock router `resolve-assets` on all generated scenes. The existing separate acquisition test covers yt-dlp and stock acquisition; YouTube search remains explicitly NOT VERIFIED because public CI egress receives a sign-in/bot challenge. The current scene metadata/stock-first fix has not yet been runtime-verified on Android.
- Still not accepted: external free provider Chat UI + Master CLI round-trip; physical Android ARM64 Test Lab acceptance; uninterrupted automatic prompt → scene metadata → stock-router resolution for every scene → TTS → FFmpeg/FFprobe → Gallery/MediaStore → playback/delete/retry → app/Bridge restart; YouTube media extraction under a non-bot-challenged user/device network.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED. Phase 1 unauthorized. Release APK remains deferred. No numeric progress or readiness percentage.
- Immediate next action: get terminal results for `48675511002` and `48675511055` and inspect artifact/JUnit/logcat for exact head `b1a387d8`. Diagnose only a reproducible failure, patch it on this same PR, then add automatic stock `resolve-assets` to the same-project production flow if the current test demonstrates the remaining gap. Update this file and `SESSION_HANDOFF.md` immediately after every durable batch before starting another.


## Durable checkpoint — 11 December 2026 (Jakarta) — independent scene-contract regressions

- Current source head: `7505f8715a81a2a79cfa43682540560102ee6149` on PR #90 branch `test/phase0-live-provider-ui-acceptance-20261210`; PR remains OPEN / UNMERGED and main baseline remains `ce067d4e411948d68f4706f663eed83d253958a3`.
- Added `tests/test_studio_cli_scene_contract.py` in commit `7505f871`: three focused regressions now call the actual Master CLI function with isolated temporary workspaces. They verify all short-form scene metadata and stable deterministic seeds, long-form chapter grouping and honoring explicit source-priority order, and rejection of an empty script without project mutation.
- Existing product change under test remains head `b1a387d8`: scene splitting emits source_type, visual_goal, keywords, style_anchor, deterministic seed and long-form chapter; default DNA selects stock before generated/clip/graphic/local sources. Prior exact-head push Engine run `48675500663` passed Python **310/310**, Node/Bridge **91/91**, Kotlin production compile, JVM tests and instrumentation-source compile. This was before the newly added dedicated CLI scene-contract file, so the three new tests still need execution in the next engine run.
- Chat UI integrated-flow fix remains `3667a648` (stale prompt/history assertions now match the new eight-operation prompt). Run `48581335371` on the preceding head `7a008659` failed only those stale assertions; no claim that its full render flow passed. Current exact-head Android runtime is still unverified.
- The prior emulator run `48675273503` at `3667a648` remained in instrumentation when last queried; the job-log endpoint returned 404 while the job was active, and no JUnit artifact existed yet. It is an older head and cannot prove the latest scene-contract change.
- The documentation checkpoint commit `4c316a8a` appended the earlier `b1a387d8` test evidence and outstanding blockers to both project memory and handoff. This entry records the additional Python scene-contract regression batch before further work.
- Next exact-head CI runs for `7505f871` have not yet been retrieved at the moment of this checkpoint. Run them and inspect the 3 new test results, then inspect emulator JUnit/logcat for the repaired eight-operation Chat→Master CLI→download/media assignment→TTS→render→Gallery flow.
- Still open: automatic stock-router `resolve-assets` in the same integrated project flow; live external zero-cost provider (current UI test uses deterministic local provider); physical ARM64 acceptance; YouTube extraction under CI bot challenge; full playback/delete/retry and restart in the same uninterrupted user journey. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; release APK deferred; no numeric readiness score.
- Keep the single PR branch. Every durable source/test batch must be followed immediately by updates to this file and `SESSION_HANDOFF.md` before switching tasks.


## Durable checkpoint — 11 December 2026 (Jakarta) — 313-test scene contract regression and queue isolation

- PR #90 remains OPEN / UNMERGED; baseline `main@ce067d4e411948d68f4706f663eed83d253958a3`; branch `test/phase0-live-provider-ui-acceptance-20261210`. Current parent before this CI-policy checkpoint: `562a0a473f3462b3b86f337ab9a29bac087a61ca`.
- Added `tests/test_studio_cli_scene_contract.py` at `7505f8715a81a2a79cfa43682540560102ee6149`; the next Engine Tests run executes three direct Master CLI regressions for complete short-form scene metadata/deterministic seed, long-form chapter/source-priority behavior, and safe empty-script rejection.
- Engine Tests PR run `48676006329` and push run `48675998744` for source head `7505f871`: Python and Node/Bridge portions completed successfully. Exact log results from both jobs: Python **313 tests OK**, Node/Bridge **91 passed / 0 failed**. Kotlin compile was still running at last query; do not mark entire Engine Tests workflow terminal SUCCESS until job/run finishes.
- Android Emulator Acceptance `48675273503` on older head `3667a648` remained in instrumentation. No JUnit artifact had been published and job logs returned 404 while active; no outcome is claimed. New emulator run for scene-contract head `7505f871` was canceled while PENDING because the workflow concurrency key groups every commit for the same PR together. `cancel-in-progress: false` protects an already-running job but GitHub allows only one pending run in a concurrency group; a newer PR sync can replace the queued one.
- CI policy fix in this checkpoint: emulator concurrency group now includes `github.sha` in addition to PR/ref. This gives each exact commit its own queue key so a later PR sync cannot supersede a queued acceptance run for an earlier head. `cancel-in-progress: false` remains. This deliberately preserves test evidence per commit; avoid unnecessary commits while a costly emulator run is queued.
- Product changes being tested remain: Chat UI local-provider prompt performs eight Master CLI calls over three streaming turns and then checks actual render/Gallery; stale prompt assertions were fixed at `3667a648`. Scene contract and free-stock-first DNA default are at `b1a387d8`. Prior emulator failure `48581335371` on head `7a008659` was solely two stale phrase assertions and remains a FAIL, not acceptance.
- CLI TTS is already Bridge-backed via authenticated `POST /tts`, pinned Edge TTS verification in Bridge, and strict CLI validation of returned MP3 metadata/path/size. It is not an open source defect.
- Current integrated test still uses a deterministic local provider and a controlled W3C media URL, not an external live free provider or automatic stock-router `resolve-assets` for every scene. YouTube extractor remains NOT VERIFIED due the CI bot/sign-in challenge. Physical Android ARM64 acceptance remains open.
- Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; release APK deferred; numeric progress/readiness scores retired.
- Immediate next: validate Kotlin/Engine terminal outcome for `7505f871`; let the exact-head emulator acceptance run execute using the SHA-isolated concurrency key; inspect JUnit/logcat. Update this file and handoff immediately after every durable source/test batch.


## Durable checkpoint — 11 December 2026 (Jakarta) — automatic stock-router Chat integration

- Parent source/CI head: `25cc798f81700d0f0f9937fa1c4b0dc7bd11b5cb`, PR #90 branch `test/phase0-live-provider-ui-acceptance-20261210`; PR open/unmerged; baseline `main@ce067d4e411948d68f4706f663eed83d253958a3`.
- Exact-head Engine Tests for `25cc798f`: PR run `48676271312` and push run `48676264118` both terminal SUCCESS. Logs show Python **313/313**, Node/Bridge **91/91**, Kotlin production compile, JVM tests, and Android instrumentation-source compile succeeded. No release APK packaging.
- Emulator run `48676271217` on head `25cc798f` and older run `48675273503` on `3667a648` have entered instrumentation; no JUnit/artifacts yet; no runtime pass claimed.
- Current source batch changes local-provider Chat UI acceptance to run `resolve-assets` after `script split-scenes` on the same Chat-created project. First turn calls create, set script, split scenes and resolve assets; second turn calls TTS and render. It asserts 3 scenes resolved, 0 failed, and verified `project.json` write-back before rendering, then checks final render/Gallery/MediaStore. Manual media assignment remains covered separately in acquisition/CLI tests.
- Scene keyword extraction now filters structural beat labels Hook/Problem/Solution/Insight/Climax/Call/Action/Beat/CTA from stock-search keywords; Python regression verifies those labels are absent.
- This batch is committed with CI/runtime validation PENDING. Do not claim free-stock search/download, render or Gallery pass until exact-head emulator JUnit/logcat is inspected. Current queue policy uses commit SHA in emulator concurrency.
- Remaining gates: external zero-cost provider UI/Master CLI, physical Android ARM64, YouTube extraction outside CI bot challenge, playback/delete/retry plus app/Bridge restart in one integrated flow. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; release APK deferred.


## Durable runtime checkpoint — 11 December 2026 (Jakarta) — first integrated Chat UI acceptance pass

- Current PR #90 head: `1600227b4af2b63a65cd4674c903b472efa39e35`; baseline `main@ce067d4e411948d68f4706f663eed83d253958a3`; branch `test/phase0-live-provider-ui-acceptance-20261210`; PR remains OPEN / UNMERGED.
- A valid Android Emulator Acceptance result is now confirmed for earlier test head `3667a64893e2af53a7544e61590d8d40bf0439cc`: run `48675273503` terminal SUCCESS, artifact `16468583900` (2,144,169 bytes; SHA-256 `8ef34723f24dd39d3ac52d5154292b4da4d6b27ee68dcfd02854339ca9c6eb7e`). Device: Android API 35, ABI x86_64.
- JUnit XML: **7 tests, 0 failures, 0 errors, 0 skipped**. The Chat UI local-provider test `homePromptStreamsFromConfiguredLocalProviderAndPersistsSession` passed in 154.117 seconds. This test issued eight Master CLI calls over three streamed local-provider requests on one Chat-created project: project create, script set, split scenes, controlled W3C media assign, set visuals on remaining scenes, voice generate, and render start. It then verified Chat session persistence, the exact saved script, all scene visual files inside the workspace, real voiceover MP3 metadata/file, render job completion, FFprobe output validation, Gallery indexing, MediaStore export and playback-stream size. This proves the local/mock provider + Master CLI path on emulator; it does NOT prove an external provider.
- Other passing JUnit tests: Bridge cleartext loopback-only policy; Termux bootstrap with actual FFmpeg/FFprobe render and Gallery publish; rendered file/Gallery after app process restart; Bridge restart recovery; Edge neural TTS muxed into real render/Gallery; yt-dlp + stock scraper acquisition/Gallery.
- Full 84,778-line logcat scan found no `Scudo ERROR`, corrupted chunk header, `SIGABRT`, `SIGSEGV`, fatal signal, Compose deactivated-node measure crash, `FATAL EXCEPTION`, or ANR. Prior Compose LazyList and Python/yt-dlp teardown crash signatures did not reproduce in this API35 x86_64 acceptance run.
- Media boundary: yt-dlp `2026.12.06` installed. Its YouTube search was explicitly `[NOT-VERIFIED]` because CI public egress received YouTube's sign-in/bot challenge; do NOT count this as YouTube search/download pass. The separate Wikimedia stock search returned 5 candidates, a stock asset was downloaded and QA-checked, and the MediaAcquisition JUnit passed with Gallery assertions.
- This pass is older than current head `1600227b`. Current code batch at `1600227b` replaces the manual copied-visual part of the Chat flow with automatic `resolve-assets` for all three generated scenes; it asserts 3 resolved, 0 failed, successful write-back, followed by TTS and final render/Gallery. Exact-head CI `48676942557` (Engine PR), `48676934403` (Engine push) and `48676942465` (emulator PR) are currently in progress at last query; do not transfer the older run's pass to the new automatic-resolver code until its own evidence arrives.
- Parent head `25cc798f` Engine Tests runs `48676271312` and `48676264118`: terminal SUCCESS; Python 313/313, Node/Bridge 91/91, Kotlin production/JVM/instrumentation compile passed. The additional current-head changes still require exact-head validation.
- Still open: automatic `resolve-assets` in same Chat UI journey (new run pending); external live zero-cost provider UI/Master CLI; physical Android ARM64 acceptance; YouTube extraction under a non-bot-challenged network; playback/delete/retry in the same flow. App and Bridge restarts are currently validated in separate instrumentation tests, not yet the same generated-project journey.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; release APK deferred; no numeric readiness score.
- Keep working on this same PR branch. Continue updating this file and `SESSION_HANDOFF.md` after each durable batch.


## Native crash remediation — LOG checkpoint, 11 December 2026 (Jakarta)

- Baseline: main `ce067d4e411948d68f4706f663eed83d253958a3`. PR #90 remains OPEN / UNMERGED. Single branch: `test/phase0-live-provider-ui-acceptance-20261210`. Source parent: `f2e4e86829e3229e602ea48619052d10d105edb1`.
- Evidence: emulator run `48676065764` at older head `562a0a473f3462b3b86f337ab9a29bac087a61ca`, artifact `16470635705`, JUnit 7 total / 5 pass / 2 fail. One failure was a stale Chat test response assertion. The media updater and download produced genuine Python 3.14 native Scudo SIGABRT 134, corrupted chunk header, stack in `libcrypto.so.3` / `libssl.so.3` / `_ssl.cpython-314-x86_64-linux-android.so`.
- Source patch prepared in the new commit: remove every direct `engine.fetch`, `urllib.request`, and `_safe_urlopen` reference from `engine/media_fetcher.py` and `engine/assets/stock_worker.py`. URL validation uses the TLS-free `engine.public_network.resolve_public_http_target`.
- HTTPS metadata/search and asset downloads now use external `curl` through `PublicEgressProxy`, keeping public-address validation and proxy destination/redirect validation. API calls do not follow redirects so Authorization headers cannot leak to another host. File downloads allow HTTP(S) redirects only, enforce byte limits, stage in the destination directory, fsync and atomically replace. yt-dlp official URL, exact size, SHA-256 and executable/version checks remain.
- New tests: `tests/test_media_fetcher_curl_transport.py`; updated updater metadata, Wikimedia, stock-worker download-security and URL-guard tests. Exact-head tests have not run yet.
- Prior auto-router CI: head `1600227b` Engine Tests success (run `48676942557`); emulator `48676942465` remained in instrumentation at last query. Docs-head emulator `48677159475` remained in instrumentation; docs-head Engine run `48677159497` success. Do not infer run results from pending status.
- Required acceptance after this commit: exact-head Engine Tests; emulator updater + controlled W3C download + stock resolve path; inspect complete JUnit/logcat and confirm no Scudo/corrupted chunk/SIGABRT. Also confirm `curl` is actually available in the installed Termux bootstrap. No Python TLS fallback.
- Phase 0 IN PROGRESS / NOT ACCEPTED. Phase 1 unauthorized. No release APK. No numeric readiness claim.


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


## 11 December 2026 — latest emulator checkpoint at c520e481

- Head c520e481d2e367444459f3689ae32bf2b461ba2b; PR #90 remains open/unmerged. Engine Tests runs 48681485730 and 48681475872 both SUCCESS: Python 318, Node/Bridge 91, Kotlin production/JVM/instrumentation source compile pass.
- Android Emulator run 48681485632 failed, artifact 16471632773. JUnit 7 total / 6 failed / 0 errors / 0 skipped. Root blocker: app-private Termux FFmpeg payload extracted, but ffmpeg -version returned nonzero. First Chat test failed setup; five later runtime tests cascaded on same unusable FFmpeg/FFprobe; only cleartext loopback passed.
- Current verifier had suppressed stderr. New batch captures per-binary loader stderr, outputs ldd diagnostics, and makes existing-but-broken binaries trigger reinstall/repair. Unit tests added. This is a diagnostic improvement; actual FFmpeg fix remains PENDING the next emulator artifact.
- Latest emulator logcat had no Scudo error/corrupted header/SIGABRT/SIGSEGV/fatal exception. The new media-fetcher SSL isolation test did not execute because runtime readiness failed earlier. Therefore the native TLS remediation is not yet device-accepted.
- Media fetcher + stock worker use curl/public proxy transport with no engine.fetch, urllib.request or _safe_urlopen refs. Exact-head runtime check for curl and media network remains gated by FFmpeg setup.
- Keep Phase 0 NOT ACCEPTED, no APK release. Next: use new stderr/ldd output to fix FFmpeg dependency/loader; prove both binaries, real render/Gallery, then resume automatic asset resolve, TTS and delete/retry/restart.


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
## 11 December 2026 — FFmpeg/libcurl ABI mismatch and runtime repair

- Exact-head Android Emulator run `48681485632` (commit `c520e481d2e367444459f3689ae32bf2b461ba2b`, Android 15 x86_64) failed before Chat UI acceptance: JUnit 7 total, 6 failures, 0 errors, 0 skipped. Logcat identifies the direct loader fault: FFmpeg could not load because `libcurl.so` requested `ngtcp2_crypto_get_path_challenge_data2_cb`, which the installed `libngtcp2` did not provide. This is an ABI/version mismatch between the installed libcurl and its HTTP/3 dependencies, not a Chat UI/provider assertion.
- A subsequent source-repair sequence exposed and corrected malformed/duplicated `BootstrapInstaller.kt` edits. Failed Engine runs `48682920732` and `48683482820` are recorded as FAIL; the associated emulator execution was blocked at Kotlin compilation and is not product evidence.
- Commit `f35d7b3dfe4081d7828aba052798f5d02180d961` restores `BootstrapInstaller.kt` to one verifier helper, one package extractor, and one `BootstrapInstaller` object (606 lines). Its exact-head Engine run `48683682456` and emulator run `48683682236` were still in progress when the next source batch was committed; neither is treated as a validation result for the latest head.
- Commit `3a94c1e33bbfcd63c8955c30ff634f798757c428` applies the runtime correction on the same PR branch: remove the global `LD_LIBRARY_PATH=$PREFIX/lib` override from child-process environment; reinstall FFmpeg together with `libcurl libnghttp2 libnghttp3 libngtcp2 libssh2 openssl zlib` in one APT download/extraction transaction; add regression coverage for the package set and linker environment.
- The package set is a targeted repair for the loader error shown in logcat. Source changes do not prove the repair; exact-head Kotlin/JVM tests and Android x86_64 instrumentation must pass, then physical ARM64 Firebase acceptance and live-provider Chat UI/Master CLI acceptance remain mandatory.
- Latest source-fix commit: `3a94c1e33bbfcd63c8955c30ff634f798757c428`. No exact-head workflow run was returned at the time this checkpoint was written. Keep Phase 0 IN PROGRESS / NOT ACCEPTED, Phase 1 unauthorized, and release APK packaging deferred.

## 11 December 2026 — path-validation regression follow-up

- Source commit `3a94c1e33bbfcd63c8955c30ff634f798757c428` passed production Kotlin compilation (`:app:compileDebugKotlin BUILD SUCCESSFUL`) but its Android JVM suite reported 109 tests completed, 1 failed: `BootstrapAptSecurityTest.rejectsUnsafeExecutableVerificationPaths` at line 106. The failing case expected `/tmp/unsafe;prefix` to be rejected; the prior prefix guard did not reject semicolons. This is an actual test failure, not a product acceptance pass.
- The same commit's Android Emulator workflow `48683837608` built the debug/test APKs successfully and entered the x86_64 instrumentation step. Its final JUnit/logcat result was still pending at the time of this checkpoint.
- Commit `31b5d6e9947f46c869ec583ab80320d5270c9083` fixes the validator consistently with a shared absolute-path allowlist and explicit rejection of `.`/`..` path segments. The rule now applies to symlink relocation, executable verification, and package extraction; regression assertions cover semicolon metacharacters across those builders and parent traversal.
- Exact-head CI for `31b5d6e`: Engine run `48684255382` (PR) and emulator run `48684255355` (PR) were active when recorded; push Engine run `48684249507` was also active. Python deterministic tests were complete/pass in the PR Engine job, with remaining Node/Kotlin/JVM work still running. Do not mark the path regression fixed until the exact-head tests finish green.
- Current source head: `31b5d6e9947f46c869ec583ab80320d5270c9083`. Previous FFmpeg/libcurl ABI diagnosis and matched dependency refresh remain as documented above. Phase 0 IN PROGRESS / NOT ACCEPTED; physical ARM64/live-provider acceptance outstanding; release APK packaging deferred.

## 11 December 2026 — Termux linker environment correction and exact-head CI

- Exact-head Engine Tests for `31b5d6e9947f46c869ec583ab80320d5270c9083` completed **SUCCESS** in PR run `48684255382`: Python, production Kotlin compile, Android JVM tests, and instrumentation-source compilation all passed. This closes the earlier semicolon/traversal path-validator regression.
- Emulator run `48684255355` at the same source head `31b5d6e` was still executing when recorded. Its configured process environment had removed `LD_LIBRARY_PATH`; an earlier artifact on the same source delta (`48683837608`, exact source `3a94c1e`) proves this is not safe for the current Termux runtime: `apt-get` could not load `libandroid-glob.so`, and `rm` could not load `libandroid-support.so`. Bootstrap therefore stopped before FFmpeg verification, Chat UI, media or rendering. Do not classify that run as FFmpeg ABI pass/fail.
- Commit `81dab378fb5fedec0043eb0c832f1b6052e2e6de` corrects the over-broad linker change: restores `LD_LIBRARY_PATH=$PREFIX/lib` required by the app-private Termux executables; keeps the FFmpeg transaction that refreshes `ffmpeg`, `libcurl`, `libnghttp2`, `libnghttp3`, `libngtcp2`, `libssh2`, OpenSSL and zlib together; replaces the negative environment assertion with a positive runtime contract test. The earlier libcurl/ngtcp2 undefined symbol remains the package-version mismatch that the synchronized transaction is intended to correct.
- Exact-head workflows for `81dab378`: push Engine `48684751255`, PR Engine `48684762494`, PR Emulator `48684762181`. Python syntax/unit tests had completed successfully in both Engine runs; Kotlin/JVM/instrumentation compile and emulator acceptance remained in progress at checkpoint time.
- Current source head: `81dab378fb5fedec0043eb0c832f1b6052e2e6de`. Latest docs checkpoint is appended below. No physical ARM64 Firebase run or live OpenRouter provider Chat UI/Master CLI acceptance is claimed. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; release APK packaging deferred.

## 11 December 2026 — restored Termux path, Engine PASS, emulator rerun

- Exact-head push Engine run `48684751255` for code commit `81dab378fb5fedec0043eb0c832f1b6052e2e6de`: **SUCCESS**. Production Kotlin compile, Android JVM unit suite, and instrumentation-source compilation all completed with `BUILD SUCCESSFUL`; Python/Node/shell contract checks also completed successfully.
- Exact-head PR Engine run `48684762494`: **SUCCESS** for the same source SHA. Python syntax/unit tests passed, Android production compile passed, JVM suite passed, and Android instrumentation Kotlin source compile passed.
- PR Emulator run `48684255355` for source `31b5d6e` (the intentionally superseded no-`LD_LIBRARY_PATH` configuration) completed **FAILURE**, 6 of 7 tests failed. Every test that needed runtime readiness stopped at `Instalasi paket Node.js/Python/pip gagal`; this run did not reach FFmpeg, TTS, Gallery, media acquisition, Chat UI, or render assertions. Previous device logcat artifact `16472877915` for the same missing-path behavior recorded `apt-get` unable to load `libandroid-glob.so` and `rm` unable to load `libandroid-support.so`.
- Source commit `81dab378` restores `LD_LIBRARY_PATH=$PREFIX/lib` for Termux child processes and keeps the synchronized FFmpeg/libcurl/nghttp2/nghttp3/ngtcp2/libssh2/OpenSSL/zlib package refresh. Its regression test now positively asserts both `LD_LIBRARY_PATH` and `LD_PRELOAD`.
- Exact-head PR Emulator run `48684762181` for `81dab378`: build of emulator-only test APKs completed; instrumentation reached the running test stage and was still in progress at this checkpoint. This run is the first evidence capable of validating the restored linker environment and matched FFmpeg dependency transaction.
- Current source SHA `81dab378fb5fedec0043eb0c832f1b6052e2e6de`; current docs checkpoint follows in this branch. Physical ARM64 Firebase Test Lab and opt-in live OpenRouter Chat UI/Master CLI acceptance are still not complete. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; no release APK packaging.

## 11 December 2026 — stock worker minimum-size contract fix

- Production review of PR #90 found a concrete download-path defect: `engine/assets/stock_worker.py::_download()` calls `engine.media_fetcher._download_file(..., min_bytes=1024)`, but the helper previously did not accept or forward `min_bytes`. Real stock downloads therefore raised `TypeError: unexpected keyword argument 'min_bytes'` before curl ran. Existing stock tests mocked the helper with `**kwargs`, so they did not catch the real function-signature mismatch.
- Code commit `4dd08b7b0a073ba0ab9254d6982d903a99e380b9` fixes the helper contract: adds default `min_bytes=1` and forwards it to `_curl_download`, which already enforces the minimum before atomic publication. Adds a focused regression test for URL, destination, timeout, maximum size and minimum size forwarding.
- Exact-head workflows for `4dd08b7`: push Engine `48685951845`, PR Engine `48685958360`, and PR Android Emulator `48685958408` were running when this checkpoint was recorded. This source change is not yet claimed as tested.
- Prior emulator run `48684762181` was built from source `81dab378`, before this stock-worker correction, and was still running instrumentation. Its JUnit result must not be attributed to the newer source.
- Current main baseline stays `ce067d4e411948d68f4706f663eed83d253958a3`; current PR branch head `4dd08b7b0a073ba0ab9254d6982d903a99e380b9`. Phase 0 remains IN PROGRESS / NOT ACCEPTED. Physical ARM64 Firebase acceptance, opt-in live OpenRouter provider Chat UI/Master CLI acceptance, and complete production prompt-to-video workflow remain outstanding. Release APK packaging remains deferred.

## 11 December 2026 — media download contract and TTS mastering chain

- Exact-head code commit `4dd08b7b0a073ba0ab9254d6982d903a99e380b9` was tested: push Engine run `48685951845` completed **SUCCESS**, and PR Engine run `48685958360` completed **SUCCESS**. Their Python/Node/shell checks and Kotlin/JVM/instrumentation-source checks passed. PR Emulator run `48685958408` remained active on its x86_64 instrumentation job at checkpoint time; no emulator outcome claimed yet.
- Additional review of TTS/audio continuation found a workflow defect: Bridge `/tts` creates `audio/tts_<timestamp>.mp3` and CLI persists that path to `project.audio.vo_file`, while `cmd_voice_master()` still hard-coded `audio/vo.mp3`. The next mastering step therefore failed on the new TTS path.
- Code commit `2ee1b770644eb2f487512e0e78bef72d21d51d0f` fixes mastering input to use persisted `audio.vo_file` (with a legacy `audio/vo.mp3` fallback) and persists `audio.vo_source_file` so subsequent mastering does not reprocess an already-mastered output. Source paths are confined to a regular direct child of the workspace audio folder; symlinks/traversal are rejected. Presets are allowlisted, output is rendered to a same-directory temporary MP3, verified with FFprobe, then atomically published.
- New regression tests cover mastering the unique TTS output, source/master metadata persistence, symlink rejection, and untrusted preset rejection.
- Exact-head workflows for `2ee1b77`: push Engine `48686323518`, PR Engine `48686333446`, and PR Emulator `48686333431` started; final results pending. Prior min-bytes correction is covered by the previous successful Engine run at `4dd08b7`; the latest commit reruns the full suite including that coverage.
- Current branch head `2ee1b770644eb2f487512e0e78bef72d21d51d0f`. Do not merge PR #90 or claim end-to-end readiness from CI. Physical ARM64 Firebase Test Lab, opt-in live OpenRouter provider Chat UI/Master CLI, and complete stock asset → TTS → FFmpeg render → Gallery/MediaStore/restart acceptance remain outstanding. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; release APK packaging deferred.

## 11 December 2026 — TTS source metadata regression exact-head CI

- Follow-up fix 03c55dc182e0fa5567bfed797f9d257c91888670 prevents stale mastering source metadata after a voiceover is regenerated: cmd_voice_generate() now writes both audio.vo_file and audio.vo_source_file to the newly generated audio/tts_*.mp3. The regression test begins from a previously mastered project with an older source and confirms both fields point to the new TTS file.
- Exact-head Engine runs for 03c55dc: push 48686717228 and PR 48686724651 both SUCCESS. Python/Node/shell contracts, Android production Kotlin compile, JVM suite and instrumentation-source compile all completed successfully.
- Exact-head PR Emulator run 48686724692 (Android 15 x86_64, source 03c55dc) successfully completed bootstrap archive download/verification and emulator APK assembly; instrumentation step is still running. No final JUnit/logcat outcome is available, and no media/TTS/FFmpeg/Chat UI/Gallery result is claimed yet.
- Previous exact-head runs remain: 4dd08b7 push/PR Engine 48685951845/48685958360 SUCCESS for stock min_bytes wrapper fix; 2ee1b77 push/PR Engine 48686323518/48686333446 SUCCESS for TTS-to-mastering path fix; 03c55dc adds the source-metadata refresh and is now Engine-green.
- Live OpenRouter step remains skipped because workflow input include_live_provider was not enabled. No external live-provider Chat UI/Master CLI acceptance is claimed. Physical ARM64 Firebase Test Lab has not been run. Phase 0 remains IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; release APK packaging deferred.


## 11 December 2026 — stock ledger regression follow-up (PR #90)

- Current main baseline is still `ce067d4e411948d68f4706f663eed83d253958a3`; PR #90 remains the single active integration path on `test/phase0-live-provider-ui-acceptance-20261210`, OPEN / UNMERGED. Latest head: `e3c44ad1520a7e212320dcf549f6824a8cd3e7a3`.
- Exact Engine runs `48687473010` and `48687466212` on `1af637f` exposed two test errors (326 tests): workspace mock scope ended before the final ledger read, and ledger symlink open failure leaked raw `OSError(ELOOP)`. Both are now addressed: source fix `48ca4ccd` converts non-missing open errors into the fail-closed ledger `ValueError`; test fix `e3c44ad` keeps all workspace reads in scope and exercises concurrent writes of distinct assets under file lock.
- Latest exact-head workflow runs for `e3c44ad`: Engine push `48687809339`, Engine PR `48687816490`, Emulator PR `48687816525`. All were QUEUED at checkpoint creation; no pass/fail is claimed yet.
- Prior emulator run `48687473120` still used `1af637f` and was in Android instrumentation at the last query. It is not acceptance evidence for the current head. Earlier emulator runs on other SHAs remain historical only.
- The current ledger contract is fail-closed: missing ledger is an empty list only when workspace exists; malformed/symlinked ledger is rejected without overwriting; exclusive flock protects read-modify-write; write uses a same-directory temp, file fsync, atomic replace and directory fsync; duplicate asset identity is rejected.
- Still unaccepted: physical ARM64 behavior, live OpenRouter `:free` Chat UI + real tool execution, complete asset acquisition and scene assignment, TTS/mastering, real FFmpeg/FFprobe output, Gallery/MediaStore, playback/delete and app/Bridge restart. Emulator x86_64 is supplemental only.
- Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; release APK deferred; numeric readiness scores retired.


## 11 December 2026 — live workflow continuation (PR #90)

- Current integration remains single PR #90 / branch `test/phase0-live-provider-ui-acceptance-20261210`; main baseline `ce067d4e411948d68f4706f663eed83d253958a3`; branch head `dfe7cb0c5a7f628e9965d36223bcc0c6cff7b18c`. PR remains OPEN / UNMERGED.
- Stock ledger open-error fix `48ca4ccd` + workspace-scope/concurrent-write tests `e3c44ad` are validated by Engine runs `48687809339` and `48687816490` (both success, 329 Python tests and Kotlin/JVM/instrumentation-source compile).
- Media acquisition tests now fail closed on unverified YouTube search environment skips (`4fa7f50`). Live Chat UI tests now include voice generate + voice master + render with source/master file and FFprobe assertions (`8e91ca4`). Direct-model tool schema exposes voice/audio commands (`0775318`).
- Sequential Chat tool loop was insufficient at 8 rounds for the 9-step production sequence. It is now capped at 12 rounds, still bounded; non-stream 9-round test passed with Engine `e4fb202` (push/PR `48688702307` / `48688708194`, 331 Python tests, Kotlin/JVM/instrumentation source compile success). Streaming nine-round regression was added in `99644d0`; it has not completed CI yet. `ebef75e` supplies a deterministic non-empty config to that test.
- Emulator workflow now shares one concurrency group per PR and cancels obsolete runs (`dfe7cb0`). Current-head CI runs: Engine push `48689066040`, Engine PR `48689073392`, Emulator PR `48689073448`, all queued at checkpoint time.
- Ordinary PR emulator jobs do not run the actual OpenRouter live test; manual opt-in is required to protect the :free quota. Physical ARM64 Firebase Test Lab is also manual and not yet evidenced. Both remain acceptance gates.
- Other acceptance gaps: current-head emulator runtime/JUnit/logcat, real YouTube search without a bot-challenge skip, complete stock acquisition → TTS/mastering → FFmpeg/FFprobe → Gallery/MediaStore → playback/delete → restart/recovery. Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; release APK deferred; no percentage score.


## 11 December 2026 — PR #90 queue and YouTube verification update

- User requested that the stalled PR #90 work progress concretely and that checkpoints remain updated. Current single integration branch: `test/phase0-live-provider-ui-acceptance-20261210`; PR OPEN / UNMERGED; main baseline `ce067d4e411948d68f4706f663eed83d253958a3`; head `fe1c9640986bbf27095444831f06133bacaaaa0f`.
- `7b8621f`: media acceptance now downloads the same actual YouTube video ID obtained from yt-dlp search, validates its ID shape, and checks download QA + project/library copies. It no longer uses a third-party sample MP4 for the claimed YouTube-download gate. Unit suite: 333 tests PASS on Python job in runs `48690200707` / `48690207333`; Android Kotlin compile at that SHA was still in progress.
- `176ee0c`: corrected the Kotlin raw triple-quoted downloader command delimiter before accepting Android compilation.
- `fe1c964`: Engine Tests workflow now runs push-triggered checks only on `main`; PR branches continue to run the full unchanged `pull_request` checks. Regression is `tests/test_engine_workflow_scope.py`. This removes duplicate Engine runs on PR branches.
- Current exact-head runs: Engine PR `48690369685`, Emulator PR `48690369711`, both IN_PROGRESS when logged. No success claim for current head yet. Prior 7b emulator run `48690207236` was cancelled as superseded.
- Still open: exact-head Android runtime evidence; live YouTube access may be upstream-bot-challenged; opt-in OpenRouter :free Chat UI tool use; physical ARM64 Firebase Test Lab; complete stock-to-render/Gallery/playback/delete/restart test. Phase 0 NOT ACCEPTED; release APK deferred.


## 11 December 2026 — emulator workflow cancellation fix

- Checkpoint-only PR commits were cancelling Android emulator runs because workflow concurrency used `cancel-in-progress: true`; observed run `48690369711` stopped before instrumentation. Therefore no Android runtime pass can be claimed from it.
- Workflow is being corrected to keep one active run per PR and queue subsequent updates (`cancel-in-progress: false`); workflow regression test updated accordingly. The log update is bundled with this workflow change.
- The Engine workflow now triggers push checks only on main; feature PR checks remain intact on pull_request. Current single PR #90 / branch `test/phase0-live-provider-ui-acceptance-20261210` remains OPEN / UNMERGED.


## 11 December 2026 — latest CI checkpoint

- PR #90 remains the sole integration PR, OPEN / UNMERGED on `test/phase0-live-provider-ui-acceptance-20261210`; main baseline `ce067d4e411948d68f4706f663eed83d253958a3`; latest branch head `f6474f086c903786734f867f85a7402e6c299cbb`.
- Engine exact-head PR run `48690707816` passed: 334 Python/unit tests and Kotlin/JVM/instrumentation-source compile both SUCCESS.
- Emulator runtime run `48690477872` on code-equivalent SHA `c20c3b8` has built QA APKs and is at Android instrumentation. JUnit/logcat not uploaded yet. The exact-head emulator run `48690707917` is queued behind it because emulator concurrency now uses `cancel-in-progress: false`.
- The latest code validates download of the same YouTube video ID returned by yt-dlp search; YouTube challenge remains a failure, not a skip/pass.
- Live OpenRouter `:free` Chat UI remains unexecuted (manual opt-in + OPENROUTER_API_KEY). Physical ARM64 Firebase Test Lab remains unexecuted (Firebase service account/project, OpenRouter secret and quota required). Complete real production flow through TTS/master, FFmpeg/FFprobe, Gallery/MediaStore, playback/delete and process restart still needs runtime artifacts.
- Phase 0 IN PROGRESS / NOT ACCEPTED; Phase 1 unauthorized; release APK deferred; no readiness score.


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



## 11 Desember 2026 — PR #90: ARM64 acceptance dan fallback tanpa Firebase

- PR #90 tetap satu-satunya branch integrasi, OPEN / UNMERGED; head checkpoint 9f1185f83ead4f9c1491dac1c78a2d8958006bac. Main baseline ce067d4e411948d68f4706f663eed83d253958a3 tidak berubah.
- Firebase physical workflow tidak lagi bergantung pada keberhasilan live OpenRouter preflight untuk menjalankan ARM64 runtime/media tests. Kunci/provider 429 hanya membuat Chat UI provider test di-skip; statusnya tetap bukan PASS.
- Python/unit/contract suite exact head run 48712852915: 355 tests SUCCESS, termasuk Bash syntax, workflow contract, Bridge JS/auth checks. Kotlin/JVM compile masih running; emulator pending.
- Firebase run 48712733775 pada parent dd7d276: credential checks, OpenRouter preflight, SDK setup, Termux aarch64 bootstrap SUCCESS; debug/test APK build sedang berlangsung. Belum ada perangkat dialokasikan/hasil Firebase matrix saat dicatat.
- No-cost alternative: android/scripts/run-physical-device-acceptance.sh validates a real connected ARM64 device (rejects emulators), installs the aarch64 bootstrap, runs connected instrumentation, captures JUnit/logcat. CI shell syntax/contract checks passed; physical USB execution still requires an attached handset and is not yet evidenced.
- YouTube still NOT VERIFIED: historical emulator got a bot challenge and did not obtain a video ID, so no real YouTube download was run. App-private Netscape cookie support exists; ARM64 search/download proof remains mandatory.
- Phase 0 remains IN PROGRESS / NOT ACCEPTED; no release APK.

## 11 Desember 2026 — hasil acceptance emulator dan ARM64 / yt-dlp

- Branch tunggal PR #90 current head c03329c89f910b5c924aca30c982df0b5fc7d28e; PR tetap OPEN / UNMERGED, main ce067d4e411948d68f4706f663eed83d253958a3.
- Emulator run 48712737663 (app code through dd7d276) completed 7 tests: 6 passed, one failure in MediaAcquisitionAcceptanceTest. All Chat UI, runtime, real render+FFprobe, Gallery/restart, Bridge restart, and neural TTS tests passed. The stock Wikimedia scrape/download and Gallery indexing also worked.
- The single media failure is a real unmet YouTube condition: yt-dlp 2026.12.06 installed, but YouTube returned Sign in to confirm you're not a bot. No valid search result/video ID, so no YouTube download was run. Keep this FAILED / NOT VERIFIED, not pass. Artifact evidence: 16486783370 (android-emulator-acceptance-evidence).
- App-private Netscape cookie workflow is implemented in Settings and Python yt-dlp uses the same Termux HOME. Cookie contents remain private. Commit c03329c adds a boolean cookie readiness probe to diagnostics only; never logs cookie values/path.
- Firebase physical Test Lab run 48712733775: setup credentials, OpenRouter preflight, SDK, ARM64 bootstrap, debug/test QA APK, Google auth and gcloud all passed. Actual Firebase physical acceptance command remains in progress; no terminal outcome/quota error/artifact at checkpoint time.
- No-cost USB runner android/scripts/run-physical-device-acceptance.sh verifies one real ARM64 handset (not emulator), installs bootstrap aarch64, runs connectedDebugAndroidTest and captures evidence. This session has no adb/attached device, so local physical runner has not been executed.
- Phase 0 NOT ACCEPTED. Need exact-head CI, terminal Firebase result or USB test, then import own Netscape cookies into the physical app and prove YouTube search/download/FFprobe/project/library/Gallery. No release APK.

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


## 11 December 2026 — current PR #90 checkpoint (exact head d9dbf382)

- Active integration remains PR #90, branch `test/phase0-live-provider-ui-acceptance-20261210`, OPEN / UNMERGED. Baseline product `main@ce067d4e411948d68f4706f663eed83d253958a3`; exact source head `d9dbf3822839187102148da09b3e54de1a64f360`.
- Engine Tests run `48715024146`: **SUCCESS** — Python 356 tests, Node/Bridge 97/97, Android Kotlin production compile, JVM unit tests and instrumentation-source compile.
- Firebase physical run `48715016647`: preflight credentials/target, OpenRouter zero-cost availability, Android SDK and Termux aarch64 bootstrap SUCCESS. QA debug/instrumentation build IN PROGRESS; Google auth, gcloud and actual physical-device run not reached yet. No physical ARM64 result and no quota failure confirmed.
- Emulator run `48714542346` still in progress on an earlier head; exact-head run `48715024240` pending. No exact-head emulator result yet.
- YouTube actual download remains NOT VERIFIED. Prior x86_64 acceptance `48712737663` passed 6/7 and failed the YouTube leg because of bot/sign-in challenge; no valid ID, so no download. New acceptance requires search result ID → download same ID → FFprobe pass → project assets + library + Gallery. Secure Settings import for user-owned Netscape cookies exists; do not place cookies in repository, CI variables, chat or logs.
- Proxy socket teardown was hardened after the Termux Scudo abort; handler threads now own teardown. Source regressions pass, but device-level verification remains open.
- USB no-cost ARM64 fallback: `android/scripts/run-physical-device-acceptance.sh`; needs one real authorized ARM64 device (API 29+) attached to a workstation. No such ADB device is attached to this session.
- Phase 0 **IN PROGRESS / NOT ACCEPTED**; Phase 1 unauthorized; PR not merged; release APK/signing deferred; no progress percentage.


## 11 Desember 2026 — hasil Firebase fisik dan raw-result collector

- Current branch PR #90: test/phase0-live-provider-ui-acceptance-20261210, OPEN / UNMERGED; checkpoint head c774317e3543ff9d7fe1251932e78fcc0ea59e4b. Main baseline ce067d4e411948d68f4706f663eed83d253958a3.
- Firebase physical run 48715016647 allocated a real akita Android 35 device and finished instrumentation: 6 passed, 1 failed, 1 skipped. It was not a quota exhaustion. Artifact 16487907162 records firebase_test_exit=10, results_copy_exit=1, matrix ID matrix-34ozloclftg9j and raw GCS URI. Raw copy failed only because local destination directory did not exist.
- Commit c774317 fixes the raw Firebase GCS collector by creating artifacts/firebase-test-lab-results before gcloud storage cp --recursive and adds a Python contract test for ordering. A new run 48716464778 is executing the physical suite on c774317.
- Engine tests run 48716472364 on c774317: Python and Kotlin/JVM/instrumentation source compile both SUCCESS. Emulator 48716472375 and physical Firebase 48716464778 were in instrumentation/build sequence when checkpoint saved.
- Emulator run 48714542346 / artifact 16488551315 confirms 6/7 passed, one media acceptance failed because YTDLP_COOKIES_AVAILABLE=no and YouTube returned the bot/sign-in challenge. No YouTube video ID/download. Wikimedia stock scrape + Gallery succeeded.
- DeviceAcceptanceTest.test01 checks arm64-v8a in Android SUPPORTED_ABIS and Termux uname/dpkg aarch64. Physical Firebase run has executed on akita Android 35; wait for JUnit to attribute the single fail.
- USB fallback android/scripts/run-physical-device-acceptance.sh remains the no-cost local physical path; current session has no adb/attached phone.
- Do not upload or store user cookies in repository/GitHub/artifacts/chat. Import Netscape cookies in Settings on the same handset and preserve private app data.
- Firebase Spark quota may allow up to 5 physical runs/day; Developer Device Platform is the new successor but paid/billing-oriented. Firebase Test Lab shutdown date 2027-09-30. Keep local USB for zero-cost physical testing.
- Phase 0 remains NOT ACCEPTED; no release APK or merge.

## 11 December 2026 — latest PR #90 continuation: physical crash evidence collector

- Current single working branch: `test/phase0-live-provider-ui-acceptance-20261210`; PR #90 remains OPEN / UNMERGED; main baseline `ce067d4e411948d68f4706f663eed83d253958a3`. Current head `135ef014bc01017fb192f2c097c4d73078fac7a8`. Never create a parallel branch or merge before acceptance.
- Emulator run `48717199102` at `c4802965`: 6/7 instrumentation tests passed; the sole failure is YouTube acquisition because yt-dlp received the YouTube bot/sign-in challenge and there was no app-private cookie file. No video ID/download occurred. Wikimedia stock acquisition and Gallery, TTS/render/FFmpeg/FFprobe, Chat local-provider and restart checks passed in that x86_64 run; this does not replace physical ARM64 acceptance.
- Firebase physical run `48716464778` allocated `akita-35`, matrix `matrix-2biyicrbnm1x1`, and reported `Application crashed` (exit 10). GCS copy to runner succeeded, but GitHub artifact upload failed due to a colon in Firebase timestamp path. Therefore physical JUnit/logcat were not retained by GitHub; crash cause is unknown and not to be guessed.
- `884807a79235bb0eec1b30a636a45ee38e609819` packages the copied raw Firebase folder as `artifacts/firebase-test-lab-results.tar.gz` before upload, avoiding unsafe colon-bearing nested paths. `135ef014bc01017fb192f2c097c4d73078fac7a8` adds the regression contract to `tests/test_android_device_workflow_defaults.py`.
- Automatic post-fix CI: physical push run `48722531633`; Engine PR run `48722554216`; emulator run `48722536816`. On the latest Engine run, Python/unit/shell/Bridge checks passed, Kotlin/JVM source compile was still in progress. Physical job had passed Firebase credentials, provider preflight, SDK and Termux aarch64 bootstrap; QA build was running, no physical matrix yet. Emulator build was running. Must inspect terminal statuses and exact evidence before claiming results.
- YouTube cookie import remains user-controlled and private: Settings → Akses YouTube (opsional) → IMPOR COOKIES.TXT; Netscape file retained under app-private Termux HOME with 0600 permissions. Never request cookie upload through chat or place cookies in GitHub secrets, repository or logs. A YouTube PASS requires valid result ID, download of the same ID, FFprobe QA, workspace/project, library and Gallery all proven on ARM64.
- No local ADB-connected handset is available in this session. No-cost fallback is `android/scripts/run-physical-device-acceptance.sh` on a workstation with one real authorized ARM64 phone (API >=29).
- Phase 0 **IN PROGRESS / NOT ACCEPTED**. Phase 1 unauthorized. No release APK; no merge.

Next: verify the safe archive upload from physical run `48722531633`; inspect exact physical JUnit/logcat to diagnose crash; check Engine `48722554216` and emulator `48722536816`; correct concrete issues only; then perform private-cookie YouTube E2E on a retained-data physical handset and continue full Chat → tools → project/scenes/assets → TTS → render → Gallery/playback/delete → restart acceptance.

## 11 December 2026 — confirmed physical ARM64 Scudo abort and acceptance gaps

- PR #90 is still OPEN / UNMERGED on the single working branch `test/phase0-live-provider-ui-acceptance-20261210`; no release APK. Main baseline `ce067d4e411948d68f4706f663eed83d253958a3`.
- Firebase physical run `48722531633` on Pixel 9 / akita Android 15 / ARM64 completed and produced safe GitHub evidence artifact `16491940855`. Evidence archive fix worked: Firebase raw results copy and tar archive both exit 0, artifact upload succeeded. Matrix itself exited 10 due one failing test.
- JUnit: 8 tests, 1 failure, 1 skipped, 0 errors (six pass). Passing physical slice: Chat UI with configured local provider and persisted session/tool workflow; loopback cleartext policy; ARM64 Termux/bootstrap plus FFmpeg render/FFprobe/Gallery/MediaStore; app restart; Bridge restart; neural TTS muxed into render and Gallery. Live OpenRouter UI test was skipped after real preflight HTTP 429 / RATE_LIMITED.
- The failing media test is not a simple bot-challenge-only result. Device logcat at 2026-12-10 21:52:20.945 documents Termux parent process `python3` PID 4386 running `engine/media_fetcher.py search --source ytdlp` hit `Scudo ERROR: corrupted chunk header` then fatal SIGABRT (signal 6 / exit 134). Backtrace #06–#11 resolves only to `libpython3.14.so`; Android bionic Scudo is the allocator detecting corrupted memory. The yt-dlp child error output immediately beforehand also contains YouTube's "Sign in to confirm you're not a bot" challenge. These are two observations; do not assert the challenge caused the Scudo corruption without proof.
- No verified YouTube video ID was returned and no same-ID download happened. Therefore YouTube download, FFprobe of that file, project/library/Gallery copy are unverified. Do not mark YouTube PASS. Stock scraper did not create another JUnit failure in this test.
- Emulator run `48723294770`: 6/7 pass; sole failure is YouTube bot challenge with no private cookie in CI, no video ID, no download. No Scudo crash was found in emulator logcat.
- Engine run `48723294749` passed Python/unit/shell/Bridge checks and Android Kotlin/JVM/instrumentation source compile. The archive fix's Python contract passed; prior exact test run reported 357 deterministic Python tests green.
- OpenRouter external/free provider gate remains open: live preflight returned HTTP 429 and instrumentation was skipped by design. Local mock OpenAI-compatible provider Chat UI acceptance is not a substitute for successful remote OpenRouter testing.
- Secure cookie support is present: Settings imports a Netscape cookies file into app-private Termux HOME, validates format, applies owner-only permissions; engine receives the same HOME. No cookie contents go into repo/chat/logs/CI. Real test requires retained-data physical ARM64 handset and user-owned cookie import.
- No ADB-connected local phone is attached in this session. Remote Firebase can test ARM64 but lacks personal cookies; zero-cost local path remains `android/scripts/run-physical-device-acceptance.sh`.
- Product acceptance still needs the full user-driven production UI regression, not just the smoke flows: provider/settings errors and recovery, uploads/attachments, asset replacement/deletion, render retry/cancel/recovery, playback/export/delete, device restart, multiple Android OEM/API versions, and long renders. Current local-provider workflow proves a useful end-to-end slice (project/script/scenes/stock assets/TTS/render/Gallery), not every production path.
- Phase 0 **IN PROGRESS / NOT ACCEPTED**; Phase 1 unauthorized; no merge or release APK.

Priority order:
1. Diagnose/fix the ARM64 Python 3.14/Scudo heap corruption during yt-dlp search. Reproduce/isolate Python parent teardown, proxy handler threads/socket lifecycle and native imports rather than blind retry. Keep upstream challenge separate.
2. Run exact-head Engine/Kotlin tests, then one evidence-capturing Firebase ARM64 run after an actual code fix; inspect JUnit/tombstone/logcat and verify Python exits normally even on a handled upstream challenge.
3. On a retained-data ARM64 handset with a private imported cookie file, prove YouTube search → valid ID → download same ID → FFprobe → project asset → media library → Gallery.
4. Restore live zero-price provider verification after 429; run real OpenRouter Home/Chat/tool-call workflow. Skipped is not pass.
5. Expand user-driven UI regression across remaining settings/media/render/Gallery/recovery flows and broader device/version coverage before Phase 0 sign-off.
