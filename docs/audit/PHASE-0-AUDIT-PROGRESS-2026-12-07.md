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

### AUD-05 — Android globally permits cleartext traffic (P1)
`AndroidManifest.xml` sets `android:usesCleartextTraffic="true"`. No matching `network_security_config.xml` was found at the inspected path in `main`.

Required remediation: deny cleartext by default. If local bridge HTTP is needed, scope exceptions narrowly and verify that provider credentials cannot traverse cleartext.

### AUD-06 — QA acceptance criteria are inconsistent when dependencies are missing (P1)
`qa_gate.py` rejects video when ffprobe is unavailable, but audio can pass without ffprobe. Image dimensions are not checked if Pillow is missing, and visual-frame checks are reported as skipped while the asset still passes.

Required remediation: define mandatory checks per media type; fail closed for required structural validation; make optional visual heuristics explicit and visible to the caller. Add tests for missing Pillow/ffprobe/ffmpeg and corrupt files.

### AUD-07 — Free-provider claims and actual routing need end-to-end proof (P1)
`provider_config.py`, `llm_hub.py`, and `usage_tracker.py` expose a mixture of provider registries and static quota baselines. The code includes direct providers and model discovery, but static quota values do not establish current free eligibility. The final route, model pricing/eligibility, fallback behavior, and user-facing failure state must be traced together.

Required remediation: allowlist only verified zero-cost model routes; do not silently fall back to paid/credit-based providers; verify both input and output pricing where applicable; distinguish a free-tier limit from a guaranteed unlimited service; test quota exhaustion, 401/403, 429, 5xx, timeout, and restart persistence.

### AUD-08 — Runtime bridge retains legacy package-path fallbacks (P1)
`studio-bridge.js` contains legacy `/data/user/0/com.agy/...` candidates for Python and PTY bridge lookup even though the Android package is `com.contentstudio.app`. Current-prefix candidates are tried first, but stale fallbacks increase ambiguity and can mask packaging/configuration defects.

Required remediation: remove stale hardcoded paths or make all runtime paths injected and verifiable; test cold install and upgrade paths.

### AUD-09 — QA and usage/config persistence need failure-path verification (P2)
`usage_tracker.py` writes JSON through a fixed `.tmp` path and swallows save errors; `provider_config.py` contains atomic-write helpers, but its behavior and key storage protections require a complete trace. The UI must not report quota/config changes as persisted when writes fail.

Required remediation: test interrupted writes, malformed JSON, concurrent writes, permissions, app restart, and storage-full behavior. Verify key redaction in logs and private file permissions on Android.

## 3. Review of existing draft PR changes

### PR #1
The inspected diff attempts to add canonical ZIP entry checks, symlink target validation, remove insecure APT configuration and preserve HTTPS, correct FFmpeg/FFprobe lookup via `PREFIX`, and make ffprobe mandatory for audio as well as video.

However, the bootstrap loop still catches symlink creation/validation exceptions and continues. The inspected patch does not add archive expansion limits. The QA patch does not make Pillow-based image decoding/dimensions mandatory. These gaps mean the draft is not sufficient to close AUD-01, AUD-02, or AUD-06. No test result was available to validate it.

### PR #2
The inspected diff attempts to disable global cleartext and introduce a network security config, tighten provider free-model allowlists and key-file permissions, and disable unsafe CLI execution by default.

However, the referenced `network_security_config.xml` was not present at the inspected `main` path; the PR changed-file list includes it, so its branch content must be inspected before judging whether the manifest reference resolves. Provider model IDs and free-tier status require live authoritative verification; a static allowlist alone does not prove that a model remains free or available. The CLI opt-in and workspace checks also need path/symlink and execution-sandbox review. No tests were run.

## 4. Not yet audited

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

## 5. Verification status

- Repository source inspection: partial.
- Draft PR diff review: partial.
- Automated tests: not run.
- Android build/install: not run.
- End-to-end workflows: not run.
- Production fixes: none applied.
- Main branch: unchanged by this audit note.
- APK/build: intentionally deferred.

**Phase 0 remains IN PROGRESS. Do not start Phase 1 or declare any finding fixed until the remaining audit and evidence-based verification are complete.**
