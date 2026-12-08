# Phase 0 — Accelerated Closeout Checkpoint (2026-12-08)

Repository: `vinzhy80/Ghjs`
Baseline: `main` at `5eb3c75c0e42ec3d232be77fcf9c1acf5fa75951`
Working branch: `phase-0/accelerated-closeout-2026-12-08`
Phase status: **IN PROGRESS — 84/100 (unchanged; no percentage inflation)**

## Why this checkpoint exists

The previous audit working branch `phase-0/audit-progress` is now heavily diverged from current main (114 commits ahead / 103 behind; merge base `a3c24864851aad70155d4c580ac560daf840bb52`). Do not use it as the base for new work. Its audit evidence remains useful as a reference, but new work must start from current main to avoid repeating or importing stale history.

A clean closeout branch was created from current main:
`phase-0/accelerated-closeout-2026-12-08`.

## Reconciled pull-request inventory

All PRs below are currently OPEN and DRAFT; none is merged. A green CI run does not mean a candidate is approved or that device/E2E acceptance is complete.

| PR | Scope | Current comparison to main | CI / disposition |
|---|---|---:|---|
| #3 | Project metadata persistence, render artifact isolation, runtime contracts | 76 ahead / 53 behind; diverged | Do not merge as-is; extract/rebase scoped changes and rerun CI |
| #4 | Usage-ledger persistence (AUD-121) | 3 ahead / 24 behind; diverged | Rebase/port before review |
| #5 | Session deletion lifecycle (AUD-054) | 2 ahead / 24 behind; diverged | Rebase/port before review |
| #6 | Chat history persistence (AUD-053) | 2 ahead / 24 behind; diverged | Rebase/port before review |
| #7 | Multimodal attachment loss (AUD-122) | 6 ahead / 24 behind; diverged | Rebase/port before review |
| #8 | Render output validation before Gallery publish (AUD-123) | 5 ahead / 24 behind; diverged | CI run 47974375225 SUCCESS on the candidate head; still rebase/port and rerun CI |
| #9 | Quota fail-closed routing (AUD-128) | 8 ahead / 0 behind; cleanly based on current main | CI run 48007338604 SUCCESS on exact current PR head `5472fca78f27bbd09a95259ca94bec151a84ad77`; Python/unit and Android Kotlin compile jobs both PASS. Still OPEN/DRAFT; live provider/quota test is not claimed |

Legacy PR #1 and #2 are also OPEN/DRAFT and target an old base/branch. They must not be merged wholesale. Their unique changes need explicit inventory before any cleanup or closure.

## Confirmed work and evidence

- Latest `main` is `5eb3c75c0e42ec3d232be77fcf9c1acf5fa75951`.
- PR #9 AUD-128 implementation was reviewed at diff level: router fallback now applies quota checks; unknown/failed quota lookups fail closed; execution skips an exhausted last candidate. Regression tests cover final fallback, unavailable/unknown quota, tracker exception, and last-candidate execution.
- PR #9 exact-head CI run 48007338604 is SUCCESS: Python syntax/unit tests PASS and Android Kotlin compile PASS. No APK packaging, live provider calls, or physical-device test.
- PR #8 run 47974375225 is SUCCESS on its candidate head, but branch is 24 commits behind current main and must be reconciled before merge.
- Existing audit report documents AUD-01 through AUD-131, including security, persistence, provider, render, session, Gallery, and media path findings. Source-level evidence is not device proof.
- No physical Android device is available through this repository connection. Real FFmpeg/FFprobe, Gallery/MediaStore restart, and full UI-to-final-video acceptance remain blocked pending a device test environment.

## Accelerated execution rules

1. Work in parallel by audit domain (Android/runtime/security; Bridge/API/session/Gallery; AI/provider/quota; media/render/FFmpeg; UI/workflow/storage).
2. Reuse existing AUD IDs and PR evidence. Do not create duplicate findings; add evidence or status to the existing finding.
3. For each candidate fix: isolate scope, add deterministic regression tests, run CI on the exact resulting head, then review against current main. Never merge a diverged PR without rebase/port and fresh CI.
4. Keep production fixes on focused remediation branches/PRs. Do not silently treat a source-only fix as runtime acceptance.
5. Run hardware-dependent tests when a device becomes available; until then mark them BLOCKED, not PASS.
6. Update the phase percentage only when a defined Phase 0 deliverable is complete and independently verified.
7. Do not start Phase 1 without owner approval. Do not build/package APK as a substitute for product validation.

## Next execution batch (ordered)

- Batch A — Reconcile PRs #3–#8: identify unique hunks, rebase/port only scoped changes onto current main, run CI on each final head, and preserve draft status until reviewed. Prioritize P0/P1 persistence/session/render fixes.
- Batch B — AUD-131: inspect and harden canonical media path resolution; add symlink escape, nested symlink, dangling link, encoded traversal, and race-oriented tests.
- Batch C — AUD-129/AUD-130: coordinate active child-process cancellation before session/workspace deletion; preserve Gallery last-known-good state and surface explicit refresh errors/retry.
- Batch D — Complete source trace matrices for every UI action, Bridge endpoint, worker/provider, output artifact, and persistence destination; close the remaining endpoint/worker/provider inventory.
- Batch E — Finish security/provider/media audit and publish a prioritized backlog with evidence and repeatable commands.
- Batch F — Execute device-only acceptance once an Android device/test runner is available; no inferred pass.

## Acceptance state

- Full endpoint/bridge/worker/provider/storage trace: OPEN.
- Security audit: OPEN.
- Free-provider live behavior and quota/fallback verification: OPEN (deterministic PR #9 tests pass; live verification absent).
- Media pipeline source audit: OPEN.
- Android physical-device FFmpeg/FFprobe and Gallery/restart tests: BLOCKED (no device evidence).
- Full UI → API/Bridge → engine → media output → Gallery persistence E2E: OPEN/BLOCKED on device.
- Prioritized bug backlog and Phase 1 recommendation: OPEN.
- Phase 1 authorization: NOT GRANTED.
- APK packaging: NOT RUN / NOT PRIORITIZED.

The phase remains **84/100 IN PROGRESS** until these gates are closed. This checkpoint improves execution control and avoids duplicate work; it does not itself increase the completion percentage.


## Immediate source recheck — AUD-131 remains open
- Re-fetched `android/app/src/main/assets/studio-bridge.js` from both current `main` and the branch named `phase-0/remediate-aud-131-media-realpath`. Both resolve to the same blob SHA `6ff7fd27cef1996a8b4deb08276536047c804fff`; the resolver still uses lexical `path.resolve` containment and `fs.statSync` without canonical `realpath` containment. The branch name is not evidence of a fix; no code delta exists there for this file.
- Therefore AUD-131 remains OPEN. Do not close it or cite the branch as remediation. Next step is a focused implementation branch from current main with canonical root/target validation, symlink policy, and regression tests, followed by CI.


## Batch B execution — AUD-131 candidate added
- Replaced lexical-only media path validation with canonical realpath containment for stream/thumb lookup. Malformed encodings and explicit dot segments are rejected; symlink escapes outside canonical roots are rejected; returned path is canonical.
- Deletion resolver now checks canonical containment and refuses final symlink entries.
- Added deterministic Node tests for regular files, encoded traversal, malformed encoding, direct/nested symlink escape, internal symlink targets, and deletion symlink rejection.
- Exact-head CI is pending. This is a remediation candidate, not a closed finding. Review must still assess filesystem TOCTOU between validation and open/delete, and device-level media behavior.
- Next batch: inspect/repair active chat child-process deletion race (AUD-129), then reconcile the focused Android PRs and their exact-head CI. Phase 0 remains 84/100; physical device acceptance remains blocked; Phase 1 unauthorized; APK deferred.


## Batch C execution — AUD-129 candidate added
- Session deletion now marks the ID as deleted before terminating its tracked child process. The persistence function rejects writes to tombstoned IDs, preventing late child-process completion from recreating deleted history.
- Workspace deletion now stops associated active chat processes and removes session history before deleting workspace files. Late process exit no longer persists or emits a completion for a deleted session.
- Added regression tests for late-save resurrection and tombstone isolation.
- Pending exact-head CI and deeper lifecycle review. A remaining question is whether tombstones should be durable across Bridge process restarts to cover process/OS-level delayed writers; assess before closure.
- PR #15 scope now includes AUD-131 media canonicalization and AUD-129 session deletion race. Phase 0 remains 84/100; Phase 1 unauthorized; physical-device acceptance blocked; APK deferred.

- AUD-129 follow-up: upgraded the deletion tombstone from process-local memory to durable marker files in `SESSIONS_DIR/.deleted`. The save path checks durable markers, and the DELETE endpoint refuses to unlink history unless the marker is secured. Workspace deletion aborts on tombstone failure. Regression test reloads the Bridge module to simulate restart and verifies that a late save remains blocked.
- CI workflow now runs every `tests/*.test.js` Node test, not only the Bridge auth test; this ensures new security/lifecycle regression suites are actually executed.

- Media path policy clarification: the resolver rejects all symlink components, not only external symlink targets. The Gallery index does not enumerate symlink entries; rejecting internal links too keeps the stream/delete boundary consistent with the index and reduces path alias/race surface.

- Refactor: canonical media path validation now lives in reusable `android/app/src/main/assets/media-path.js`; Bridge stream/thumb resolution delegates to it, and deletion shares its canonical containment/symlink-component guards. All symlink path components are denied, including internal-root symlinks.

- AUD-129 additional state consistency: deleting a workspace now clears both `active_workspace` and `active_session_id` when the active session belongs to that workspace. Regression test asserts the durable tombstone, removed session/workspace files, and cleared state.
