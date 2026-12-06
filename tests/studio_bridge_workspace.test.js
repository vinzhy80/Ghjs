"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const home = fs.mkdtempSync(path.join(os.tmpdir(), "contentstudio-bridge-test-"));
const prefix = fs.mkdtempSync(path.join(os.tmpdir(), "contentstudio-prefix-test-"));
const binDir = path.join(prefix, "bin");
fs.mkdirSync(binDir, { recursive: true });
const fakeFfmpeg = path.join(binDir, "ffmpeg");
fs.writeFileSync(fakeFfmpeg, `#!/usr/bin/env node
const fs = require("fs");
const path = require("path");
const output = process.argv[process.argv.length - 1];
fs.mkdirSync(path.dirname(output), { recursive: true });
fs.writeFileSync(output, Buffer.from("fake-mp4-output"));
`);
fs.chmodSync(fakeFfmpeg, 0o755);
const fakeFfprobe = path.join(binDir, "ffprobe");
fs.writeFileSync(fakeFfprobe, `#!/usr/bin/env node
const invalid = process.env.TEST_FFPROBE_INVALID === "1";
const result = {
  streams: invalid ? [] : [{
    codec_type: "video",
    width: Number(process.env.TEST_RENDER_WIDTH || 720),
    height: Number(process.env.TEST_RENDER_HEIGHT || 1280)
  }],
  format: { duration: invalid ? "0" : "1.0" }
};
process.stdout.write(JSON.stringify(result));
`);
fs.chmodSync(fakeFfprobe, 0o755);
process.env.HOME = home;
process.env.PREFIX = prefix;
process.env.CONTENTSTUDIO_BRIDGE_TOKEN = "test-bridge-token";
const bridge = require("../android/app/src/main/assets/studio-bridge.js");

test("workspace creation persists project metadata", () => {
  const created = bridge.createWorkspace("wildlife_test");
  const projectPath = path.join(home, "ContentStudio", "workspaces", "wildlife_test", "project.json");
  assert.equal(created.name, "wildlife_test");
  assert.equal(fs.existsSync(projectPath), true);
  const project = JSON.parse(fs.readFileSync(projectPath, "utf8"));
  assert.equal(project.name, "wildlife_test");
});

test("workspace creation refuses to overwrite an existing workspace", () => {
  const workspace = bridge.createWorkspace("broken_test");
  const projectPath = path.join(home, "ContentStudio", "workspaces", "broken_test", "project.json");
  const original = fs.readFileSync(projectPath, "utf8");
  assert.throws(() => bridge.createWorkspace("broken_test"), /sudah ada/);
  assert.equal(fs.readFileSync(projectPath, "utf8"), original);
  assert.equal(workspace.name, "broken_test");
});

test("render job state is atomically persisted and restored", () => {
  const job = {
    id: "render_persist_test",
    workspace: "wildlife_test",
    status: "running",
    progress: 42,
    step: "Memproses adegan",
    output_file: null,
    size: 0,
    error: null,
    created_at: new Date().toISOString(),
  };
  bridge.renderJobs.set("wildlife_test", new Proxy(job, {
    set(target, key, value) {
      target[key] = value;
      bridge.persistRenderJobs();
      return true;
    },
  }));
  const workspacePath = path.join(home, "ContentStudio", "workspaces", "wildlife_test");
  const tempRenderPath = path.join(workspacePath, ".tmp_render");
  const rendersPath = path.join(workspacePath, "renders");
  fs.mkdirSync(tempRenderPath, { recursive: true });
  fs.mkdirSync(rendersPath, { recursive: true });
  fs.writeFileSync(path.join(tempRenderPath, "segment.tmp"), "partial");
  fs.writeFileSync(path.join(rendersPath, "final_123.part.mp4"), "partial");
  assert.equal(bridge.persistRenderJobs(), true);
  bridge.renderJobs.clear();
  bridge.restoreRenderJobs();
  const restored = bridge.renderJobs.get("wildlife_test");
  assert.ok(restored);
  assert.equal(restored.status, "interrupted");
  assert.match(restored.error, /Runtime berhenti/);
  assert.equal(restored.progress, 42);
  assert.equal(fs.existsSync(tempRenderPath), false);
  assert.equal(fs.existsSync(path.join(rendersPath, "final_123.part.mp4")), false);
});

test("corrupt render history is preserved and surfaced instead of overwritten", async () => {
  const file = bridge.RENDER_JOBS_FILE;
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const corrupt = "{ broken render history";
  fs.writeFileSync(file, corrupt, "utf8");

  bridge.restoreRenderJobs();

  assert.match(bridge.getRenderRestoreError(), /Data riwayat render rusak/);
  assert.equal(bridge.persistRenderJobs(), false);
  assert.equal(fs.readFileSync(file, "utf8"), corrupt);

  await new Promise((resolve, reject) => {
    bridge.server.once("error", reject);
    bridge.server.listen(0, "127.0.0.1", resolve);
  });
  const port = bridge.server.address().port;
  try {
    const response = await fetch(`http://127.0.0.1:${port}/workspaces/render_history_corrupt_status_test/render/status`, {
      headers: { "X-ContentStudio-Token": process.env.CONTENTSTUDIO_BRIDGE_TOKEN },
    });
    const status = await response.json();
    assert.equal(status.status, "idle");
    assert.match(status.restore_error, /Data riwayat render rusak/);
  } finally {
    await new Promise((resolve) => bridge.server.close(resolve));
  }

  fs.unlinkSync(file);
  bridge.restoreRenderJobs();
  assert.equal(bridge.getRenderRestoreError(), null);
});

test("render cancellation marks the job and rejects terminal states", () => {
  const job = {
    id: "render_cancel_test",
    workspace: "wildlife_test",
    status: "running",
    cancelRequested: false,
  };
  bridge.renderJobs.set("wildlife_test", job);
  const result = bridge.requestRenderCancellation("wildlife_test");
  assert.equal(result.httpStatus, 202);
  assert.equal(result.body.cancel_requested, true);
  assert.equal(job.cancelRequested, true);
  assert.equal(job.status, "cancelling");

  const terminal = bridge.requestRenderCancellation("missing_workspace");
  assert.equal(terminal.httpStatus, 404);
});

test("render command returns stdout and stderr from a successful process", async () => {
  const job = { id: "render_command_test", cancelRequested: false };
  const result = await bridge.runRenderCommand(job, process.execPath, [
    "-e", "process.stdout.write('render-ok')"
  ]);
  assert.equal(result.stdout, "render-ok");
});

test("render command refuses to start after cancellation was requested", async () => {
  const job = { id: "render_pre_cancel_test", cancelRequested: true };
  await assert.rejects(
    bridge.runRenderCommand(job, process.execPath, ["-e", "process.exit(0)"]),
    (err) => err.code === "RENDER_CANCELLED"
  );
});


test("render cancellation terminates the active child process", async () => {
  const job = {
    id: "render_live_cancel_test",
    workspace: "wildlife_test",
    status: "running",
    cancelRequested: false,
  };
  bridge.renderJobs.set("wildlife_test", job);
  const running = bridge.runRenderCommand(job, process.execPath, [
    "-e", "setTimeout(() => process.exit(0), 30000)"
  ]);
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(bridge.renderProcesses.has(job.id), true);
  const cancelled = bridge.requestRenderCancellation("wildlife_test");
  assert.equal(cancelled.httpStatus, 202);
  await assert.rejects(running, (err) => err.code === "RENDER_CANCELLED");
  assert.equal(bridge.renderProcesses.has(job.id), false);
});


test("render cancel HTTP endpoint enforces workspace isolation and returns cancellation", async () => {
  const job = {
    id: "render_http_cancel_test",
    workspace: "api_cancel_test",
    status: "running",
    cancelRequested: false,
  };
  bridge.renderJobs.set("api_cancel_test", job);
  await new Promise((resolve) => bridge.server.listen(0, "127.0.0.1", resolve));
  const port = bridge.server.address().port;
  try {
    const unauthorized = await fetch(`http://127.0.0.1:${port}/workspaces/api_cancel_test/render/cancel`, {
      method: "POST",
      headers: { "content-type": "application/json", connection: "close" },
      body: "{}",
    });
    assert.equal(unauthorized.status, 401);

    const unsafeStream = await fetch(`http://127.0.0.1:${port}/api/media/stream?path=..%2F..%2Fetc%2Fpasswd`, {
      headers: { connection: "close" },
    });
    assert.equal(unsafeStream.status, 403);

    const malformed = await fetch(`http://127.0.0.1:${port}/channels`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-contentstudio-token": "test-bridge-token", connection: "close" },
      body: "{ invalid json",
    });
    assert.equal(malformed.status, 400);

    const invalid = await fetch(`http://127.0.0.1:${port}/workspaces/folder%2F..%2Foutside/render/cancel`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-contentstudio-token": "test-bridge-token", connection: "close" },
      body: "{}",
    });
    assert.equal(invalid.status, 400);

    const response = await fetch(`http://127.0.0.1:${port}/workspaces/api_cancel_test/render/cancel`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-contentstudio-token": "test-bridge-token", connection: "close" },
      body: "{}",
    });
    const payload = await response.json();
    assert.equal(response.status, 202);
    assert.equal(payload.status, "ok");
    assert.equal(job.status, "cancelling");
  } finally {
    await new Promise((resolve) => bridge.server.close(resolve));
    bridge.renderJobs.delete("api_cancel_test");
    bridge.persistRenderJobs();
  }
});


test("render pipeline publishes only FFprobe-validated output", async () => {
  const workspace = "render_pipeline_valid_test";
  bridge.createWorkspace(workspace);
  const project = bridge.readWorkspaceProject(workspace);
  project.aspect_ratio = "9:16";
  project.scenes = [{ duration: 1, narration: "Test narration", visual: "" }];
  project.audio = {};
  bridge.writeWorkspaceProject(workspace, project);
  const dims = bridge.resolveRenderDimensions("9:16", "720p");
  process.env.TEST_RENDER_WIDTH = String(dims.width);
  process.env.TEST_RENDER_HEIGHT = String(dims.height);
  delete process.env.TEST_FFPROBE_INVALID;

  const job = {
    id: "render_pipeline_valid_job",
    workspace,
    status: "running",
    cancelRequested: false,
    warnings: [],
  };
  await bridge.executeRenderPipeline(workspace, project, {
    resolution: "720p",
    motion: false,
    burn_subtitles: false,
  }, job);

  assert.equal(job.status, "done", job.error || "pipeline did not finish");
  assert.ok(job.output_file);
  const output = path.join(home, "ContentStudio", "workspaces", workspace, job.output_file);
  assert.equal(fs.existsSync(output), true);
  assert.ok(fs.statSync(output).size > 0);
  assert.equal(output.endsWith(".part"), false);
});

test("render pipeline rejects invalid FFprobe output and never publishes it", async () => {
  const workspace = "render_pipeline_invalid_test";
  bridge.createWorkspace(workspace);
  const project = bridge.readWorkspaceProject(workspace);
  project.aspect_ratio = "9:16";
  project.scenes = [{ duration: 1, narration: "Test narration", visual: "" }];
  project.audio = {};
  bridge.writeWorkspaceProject(workspace, project);
  const dims = bridge.resolveRenderDimensions("9:16", "720p");
  process.env.TEST_RENDER_WIDTH = String(dims.width);
  process.env.TEST_RENDER_HEIGHT = String(dims.height);
  process.env.TEST_FFPROBE_INVALID = "1";

  const job = {
    id: "render_pipeline_invalid_job",
    workspace,
    status: "running",
    cancelRequested: false,
    warnings: [],
  };
  await bridge.executeRenderPipeline(workspace, project, {
    resolution: "720p",
    motion: false,
    burn_subtitles: false,
  }, job);

  assert.equal(job.status, "error");
  assert.match(job.error, /Validasi output gagal/);
  const renders = path.join(home, "ContentStudio", "workspaces", workspace, "renders");
  const published = fs.readdirSync(renders).filter((name) => name.endsWith(".mp4") && !name.endsWith(".part.mp4"));
  assert.deepEqual(published, []);
  const partial = fs.readdirSync(renders).filter((name) => name.endsWith(".mp4.part"));
  assert.deepEqual(partial, []);
  delete process.env.TEST_FFPROBE_INVALID;
});


test("chat rejects an unsafe workspace stored in a persisted session before starting AI", async () => {
  const session = bridge.createSession("Unsafe workspace session");
  session.workspace = "../outside";
  const sessionFile = path.join(home, ".contentstudio", "sessions", `${session.id}.json`);
  fs.writeFileSync(sessionFile, JSON.stringify(session));

  await new Promise((resolve, reject) => {
    bridge.server.once("error", reject);
    bridge.server.listen(0, "127.0.0.1", resolve);
  });
  const port = bridge.server.address().port;
  try {
    const response = await fetch(`http://127.0.0.1:${port}/chat`, {
      method: "POST",
      headers: {
        "content-type": "application/json",
        "X-ContentStudio-Token": process.env.CONTENTSTUDIO_BRIDGE_TOKEN,
        connection: "close",
      },
      body: JSON.stringify({ message: "test", session_id: session.id }),
    });
    const body = await response.json();
    assert.equal(response.status, 400);
    assert.match(body.error, /Workspace sesi tidak valid/);
  } finally {
    await new Promise((resolve) => bridge.server.close(resolve));
  }
});

test("workspace symlinks cannot alias or access another workspace", () => {
  const target = bridge.createWorkspace("workspace_isolation_target");
  const workspacesDir = path.join(home, "ContentStudio", "workspaces");
  const linkPath = path.join(workspacesDir, "workspace_isolation_link");
  fs.symlinkSync(path.join(workspacesDir, target.name), linkPath, "dir");
  assert.throws(() => bridge.readWorkspaceProject("workspace_isolation_link"), /symlink/i);
  assert.throws(() => bridge.createWorkspace("workspace_isolation_link"), /symlink/i);
  assert.equal(bridge.scanWorkspaceFiles("workspace_isolation_link"), null);
  fs.unlinkSync(linkPath);
});

test("TTS and audio mastering reject workspace and file path traversal over HTTP", async () => {
  const workspace = "wildlife_test";
  const outsideFile = path.join(home, "outside-audio.mp3");
  fs.writeFileSync(outsideFile, "not audio");
  await new Promise((resolve) => bridge.server.listen(0, "127.0.0.1", resolve));
  const port = bridge.server.address().port;
  try {
    const tts = await fetch(`http://127.0.0.1:${port}/tts`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-contentstudio-token": "test-bridge-token", connection: "close" },
      body: JSON.stringify({ workspace: "../wildlife_test", text: "hello" }),
    });
    assert.equal(tts.status, 400);

    const invalidVoice = await fetch(`http://127.0.0.1:${port}/tts`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-contentstudio-token": "test-bridge-token", connection: "close" },
      body: JSON.stringify({ workspace, text: "hello", voice: "unknown-voice" }),
    });
    assert.equal(invalidVoice.status, 400);

    const invalidRate = await fetch(`http://127.0.0.1:${port}/tts`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-contentstudio-token": "test-bridge-token", connection: "close" },
      body: JSON.stringify({ workspace, text: "hello", voice: "brian", rate: "fast" }),
    });
    assert.equal(invalidRate.status, 400);

    const master = await fetch(`http://127.0.0.1:${port}/audio/master`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-contentstudio-token": "test-bridge-token", connection: "close" },
      body: JSON.stringify({ workspace, file: outsideFile, preset: "natural" }),
    });
    assert.equal(master.status, 403);
  } finally {
    await new Promise((resolve) => bridge.server.close(resolve));
    fs.rmSync(outsideFile, { force: true });
  }
});


test("corrupt project metadata is preserved and never silently replaced", () => {
  const workspace = "corrupt_project_test";
  bridge.createWorkspace(workspace);
  const projectPath = path.join(home, "ContentStudio", "workspaces", workspace, "project.json");
  const corrupt = "{ this is not valid JSON";
  fs.writeFileSync(projectPath, corrupt);
  assert.throws(() => bridge.readWorkspaceProject(workspace), /rusak dan tidak akan ditimpa/);
  assert.throws(() => bridge.writeWorkspaceProject(workspace, { scenes: [] }), /project.json rusak/);
  assert.equal(fs.readFileSync(projectPath, "utf8"), corrupt);
});

test("project metadata writes atomically and does not leave temporary files", () => {
  const workspace = "atomic_project_test";
  bridge.createWorkspace(workspace);
  const project = bridge.readWorkspaceProject(workspace);
  project.scenes = [{ title: "Persisted scene", duration: 3 }];
  bridge.writeWorkspaceProject(workspace, project);
  const dir = path.join(home, "ContentStudio", "workspaces", workspace);
  const saved = JSON.parse(fs.readFileSync(path.join(dir, "project.json"), "utf8"));
  assert.equal(saved.scenes[0].title, "Persisted scene");
  assert.equal(fs.existsSync(path.join(dir, "project.json.tmp")), false);
  assert.throws(() => bridge.createWorkspace(workspace), /sudah ada/);
  const afterDuplicate = JSON.parse(fs.readFileSync(path.join(dir, "project.json"), "utf8"));
  assert.equal(afterDuplicate.scenes[0].title, "Persisted scene");
});


test("corrupt pattern library is preserved instead of silently replaced by defaults", () => {
  const patternsPath = path.join(home, "ContentStudio", "patterns.json");
  fs.mkdirSync(path.dirname(patternsPath), { recursive: true });
  const corrupt = "{ broken patterns";
  fs.writeFileSync(patternsPath, corrupt);
  assert.throws(() => bridge.readPatterns(), /patterns.json rusak/);
  assert.equal(fs.readFileSync(patternsPath, "utf8"), corrupt);
});


test("sessions are atomically persisted and corrupted sessions are not replaced", () => {
  bridge.writeState({ active_session_id: "", active_workspace: "" });
  const session = bridge.createSession("Persistence test", "wildlife_test");
  session.messages.push({ role: "user", content: "Keep this message", timestamp: Date.now() });
  bridge.saveSession(session);
  const restored = bridge.loadSession(session.id);
  assert.equal(restored.messages[0].content, "Keep this message");

  const sessionPath = path.join(home, ".contentstudio", "sessions", `${session.id}.json`);
  const corrupt = "{ broken session";
  fs.writeFileSync(sessionPath, corrupt);
  assert.throws(() => bridge.loadSession(session.id), /rusak dan tidak akan ditimpa/);
  assert.equal(fs.readFileSync(sessionPath, "utf8"), corrupt);
});

test("corrupt app state, channels and workspace memory are surfaced without reset", () => {
  const statePath = path.join(home, ".contentstudio", "state.json");
  fs.mkdirSync(path.dirname(statePath), { recursive: true });
  fs.writeFileSync(statePath, "{ broken state");
  assert.throws(() => bridge.readState(), /state.json rusak/);
  bridge.writeState({ active_session_id: "", active_workspace: "" });

  const channelsPath = path.join(home, "ContentStudio", "channels.json");
  fs.writeFileSync(channelsPath, "{ broken channels");
  assert.throws(() => bridge.readChannels(), /channels.json rusak/);
  assert.equal(fs.readFileSync(channelsPath, "utf8"), "{ broken channels");
  fs.rmSync(channelsPath, { force: true });

  const workspace = "memory_corrupt_test";
  bridge.createWorkspace(workspace);
  const memoryPath = path.join(home, "ContentStudio", "workspaces", workspace, "memory.json");
  fs.writeFileSync(memoryPath, "{ broken memory");
  assert.throws(() => bridge.readMemory(workspace), /memory rusak/);
  assert.equal(fs.readFileSync(memoryPath, "utf8"), "{ broken memory");
});


test("media provider keys are private, masked and not overwritten when config is corrupt", () => {
  const saved = bridge.saveMediaConfig({
    pexelsKey: "pexels-secret-value",
    pixabayKey: "pixabay-secret-value",
  });
  assert.equal(saved.pexelsConfigured, true);
  assert.equal(saved.pixabayConfigured, true);
  assert.equal(JSON.stringify(saved).includes("secret-value"), false);
  const mediaKeysPath = path.join(home, "ContentStudio", ".cache", "media_keys.json");
  const mode = fs.statSync(mediaKeysPath).mode & 0o777;
  assert.equal(mode, 0o600);

  const corrupt = "{ broken media keys";
  fs.writeFileSync(mediaKeysPath, corrupt);
  assert.throws(() => bridge.getMediaConfig(), /media_keys.json rusak/);
  assert.throws(() => bridge.saveMediaConfig({ pexelsKey: "new-key" }), /penyimpanan dibatalkan/);
  assert.equal(fs.readFileSync(mediaKeysPath, "utf8"), corrupt);
});

test.after(() => {
  fs.rmSync(home, { recursive: true, force: true });
  fs.rmSync(prefix, { recursive: true, force: true });
  delete process.env.PREFIX;
  delete process.env.CONTENTSTUDIO_BRIDGE_TOKEN;
  delete process.env.TEST_RENDER_WIDTH;
  delete process.env.TEST_RENDER_HEIGHT;
  delete process.env.TEST_FFPROBE_INVALID;
});
