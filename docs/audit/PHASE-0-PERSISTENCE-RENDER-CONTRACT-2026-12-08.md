# Phase 0 Supplemental Audit — Project Persistence Result Contract

Date: 2026-12-08  
Repository: `vinzhy80/Ghjs`  
Baseline: `main`  
Source file: `engine/studio_cli.py`  
Source blob: `5640dd7e0d43e2e7e4459e3b578a558b2fadba7a`

## AUD-117 — P1: CLI mutators report success when project metadata persistence fails

### Evidence

- `write_json_file()` writes to a temporary sibling file and calls `os.replace()`, returning `True` on success and `False` on any exception (source lines 88–101).
- `write_project_json()` returns that boolean to its caller (source lines 116–121).
- Multiple mutating commands ignore the return value and continue to emit UI sync events and return `status: ok`. Confirmed examples:
  - `cmd_project_create()`: ignores save result before returning success (around lines 165–175).
  - `cmd_channel_link()`, `cmd_template_apply()`, `cmd_script_set()`, `cmd_script_split_scenes()`, `cmd_scene_set_visual()`, and `cmd_scene_set_prompt()`: call `write_project_json()` without checking its result (source lines 220 onward and subsequent mutator implementations).
  - `cmd_voice_generate()`: persists the voiceover reference and scene durations without checking the metadata write result (around lines 470–490).
  - `cmd_voice_master()`, `cmd_audio_set_bgm()`, `cmd_media_assign()`, and `cmd_publish_set()`: likewise ignore the persistence result before returning success (around lines 500–590).
- `read_project_json()` delegates to `read_json_file()`; malformed or unreadable JSON is converted to an empty/default project object. A later mutator can therefore attempt to persist a reduced/default object over an existing project file. This is related to, but distinct from, Bridge-side recovery finding AUD-115.

### Impact

The CLI can tell the Android/UI layer that project changes were saved even when the atomic replace failed (for example, storage full, permission failure, or filesystem error). The UI may then refresh and display stale state while the user believes the update is durable. Because the project metadata is shared by scripts, scenes, audio references, render output, and publish metadata, the false-success contract can affect multiple workflows.

### Reproduction status

Static source finding only. No filesystem fault injection was run. The expected deterministic reproduction is to patch/mock `write_json_file()` or `os.replace()` to fail, invoke a mutating CLI command, and assert that the command returns an error and does not emit a successful UI sync event. Also test truncated/unreadable `project.json` and verify no existing metadata is overwritten by defaults.

### Acceptance criteria

1. Every project metadata mutation must check and propagate the persistence result; a failed write must return an explicit error and must not emit success synchronization.
2. Existing malformed/unreadable project metadata must be distinguished from a new project; preserve the original file and provide a recoverable error state.
3. Keep atomic replacement, but add the required durability/read-back guarantees for the supported platform and report failures accurately.
4. Add regression tests for failed temp write, failed replace, permission/storage errors, malformed existing JSON, and successful persistence.
5. Verify the Android UI displays the failure and does not optimistically treat stale project state as saved.

### Verification boundary

This finding is source-level and has not been reproduced at runtime. No production source was changed, no tests were run, no provider was contacted, no PR was merged, and no APK was built. It does not change the Fase 0 score: **84/100 (84%)**. Fase 0 remains IN PROGRESS; Fase 1 remains NOT STARTED pending completion and explicit owner approval.
