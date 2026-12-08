# Phase 0 Supplemental Audit — Render Failure Artifact Isolation

Date: 2026-12-08  
Repository: `vinzhy80/Ghjs`  
Baseline: `main`  
Source file: `android/app/src/main/assets/studio-bridge.js`  
Source blob: `6ff7fd27cef1996a8b4deb08276536047c804fff`

## AUD-118 — P1: Failed final mux can leave a partial MP4 in the Gallery's finished-render collection

### Evidence

1. `executeRenderPipeline()` creates a final filename `final_<timestamp>.mp4` directly inside the project's `renders/` directory and passes that final path directly to FFmpeg. It does not render to a temporary sibling and atomically rename after validation.
2. If FFmpeg throws during the final mux, the catch block removes only the hidden `.tmp_render` directory. It does not remove `finalOutPath` or otherwise quarantine the partially written final MP4.
3. `buildGalleryTree()` recursively scans workspace folders, treats `renders` as a finished-output directory, and includes any non-hidden file with a supported media extension. It does not require a completed render job, a project metadata reference, a positive size, or successful FFprobe validation before including the item.
4. Therefore a partially written `final_<timestamp>.mp4` can remain visible as a finished render after the job is marked error. The file is not a completed output, but Gallery classifies it as finished based on directory and extension.

### Impact

A failed render may leave a broken video in the user's finished-render collection. The UI can present that artifact as an output even though the render job failed. This is distinct from P0-065: P0-065 concerns invalid/non-playable media being marked job done due to missing final FFprobe validation; AUD-118 concerns failed jobs leaving partial files that Gallery can still surface as finished media.

### Reproduction status

Static source finding only. No FFmpeg failure injection or Gallery runtime test was performed. Deterministic reproduction should make the final mux command create a partial target file and then exit non-zero; assert that the render job becomes error, the partial target is removed/quarantined, and Gallery does not list it as finished.

### Acceptance criteria

1. Render into a unique temporary file in the same filesystem as the final destination.
2. Run FFprobe and required output-integrity checks on the temporary artifact.
3. Atomically publish to `renders/final_<id>.mp4` only after validation succeeds.
4. On any exception, remove the temporary artifact and never leave an unvalidated file under a Gallery-finished directory.
5. Gallery finished collection must rely on an explicit completed-output contract or independently validate candidate outputs; extension and directory alone are insufficient.
6. Add regression tests for FFmpeg non-zero exit after partial output, missing output, corrupt MP4, FFprobe failure, and successful atomic publication.

### Verification boundary

Source-level only. No production source changed, no tests or runtime fault injection were executed, no provider was contacted, no PR was merged, and no APK was built. Phase 0 remains **84/100 (84%)**; Fase 1 remains NOT STARTED.
