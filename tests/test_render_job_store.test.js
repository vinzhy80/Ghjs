'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {
  safeWorkspaceKey,
  persistRenderJob,
  createTrackedRenderJob,
  updateRenderJobInMemory,
  recoverRenderJobs,
} = require('../android/app/src/main/assets/render-job-store');

let root;
let directory;

test.beforeEach(() => {
  root = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-render-store-'));
  directory = path.join(root, 'render-jobs');
});

test.afterEach(() => {
  fs.rmSync(root, { recursive: true, force: true });
});

test('render job manifest is written atomically and omits runtime-only fields', () => {
  const job = {
    id: 'render-1',
    workspace: 'demo',
    status: 'running',
    progress: 20,
    step: 'encoding',
    created_at: new Date().toISOString(),
    process: { pid: 1234 },
    secretRuntimeObject: 'not persisted',
  };
  const file = persistRenderJob(job, directory);
  const saved = JSON.parse(fs.readFileSync(file, 'utf8'));
  assert.equal(saved.status, 'running');
  assert.equal(saved.progress, 20);
  assert.equal('process' in saved, false);
  assert.equal('secretRuntimeObject' in saved, false);
  assert.deepEqual(fs.readdirSync(directory), ['demo.json']);
});

test('tracked job persists status and progress transitions', () => {
  const job = createTrackedRenderJob({
    id: 'render-2',
    workspace: 'demo',
    status: 'running',
    progress: 5,
    step: 'starting',
  }, directory);
  job.progress = 55;
  job.step = 'muxing';
  const saved = JSON.parse(fs.readFileSync(path.join(directory, 'demo.json'), 'utf8'));
  assert.equal(saved.progress, 55);
  assert.equal(saved.step, 'muxing');
});

test('startup recovery marks running jobs interrupted and preserves terminal jobs', () => {
  persistRenderJob({
    id: 'render-running',
    workspace: 'running_ws',
    status: 'running',
    progress: 61,
    step: 'encoding',
  }, directory);
  persistRenderJob({
    id: 'render-done',
    workspace: 'done_ws',
    status: 'done',
    progress: 100,
    step: 'complete',
  }, directory);

  const recovered = recoverRenderJobs(directory);
  assert.equal(recovered.get('running_ws').status, 'interrupted');
  assert.equal(recovered.get('running_ws').progress, 61);
  assert.match(recovered.get('running_ws').error, /Bridge restart/);
  assert.equal(recovered.get('done_ws').status, 'done');
});

test('workspace manifest names cannot escape the render job directory', () => {
  assert.throws(() => safeWorkspaceKey('../outside'), /tidak valid/);
  assert.throws(() => safeWorkspaceKey('folder/name'), /tidak valid/);
  assert.equal(safeWorkspaceKey('project_1'), 'project_1');
});


test('startup recovery invokes interrupted-output cleanup before marking job interrupted', () => {
  persistRenderJob({
    id: 'render-pending',
    workspace: 'pending_ws',
    status: 'running',
    progress: 91,
    pending_output_file: 'renders/final_partial.mp4',
    previous_output_file: 'renders/final_previous.mp4',
  }, directory);
  let recoveredJob = null;
  const recovered = recoverRenderJobs(directory, (job) => {
    recoveredJob = job;
    assert.equal(job.pending_output_file, 'renders/final_partial.mp4');
  });
  assert.equal(recoveredJob.workspace, 'pending_ws');
  assert.equal(recovered.get('pending_ws').status, 'interrupted');
});


test('startup recovery removes abandoned atomic manifest temporary files', () => {
  fs.mkdirSync(directory, { recursive: true });
  const abandoned = path.join(directory, 'demo.json.1234.abcd.tmp');
  fs.writeFileSync(abandoned, '{partial');
  recoverRenderJobs(directory);
  assert.equal(fs.existsSync(abandoned), false);
});


test('failed manifest replacement leaves the last durable in-memory snapshot unchanged', () => {
  const job = createTrackedRenderJob({
    id: 'render-write-failure',
    workspace: 'demo',
    status: 'running',
    progress: 5,
    step: 'starting',
  }, directory);
  const manifest = path.join(directory, 'demo.json');
  const originalRename = fs.renameSync;

  fs.renameSync = function (source, target) {
    if (path.resolve(String(target)) === path.resolve(manifest)) {
      const error = new Error('simulated storage full');
      error.code = 'ENOSPC';
      throw error;
    }
    return originalRename.call(fs, source, target);
  };

  try {
    assert.throws(() => { job.progress = 80; }, (error) => error.code === 'ENOSPC');
    assert.equal(job.progress, 5);
    assert.equal(
      JSON.parse(fs.readFileSync(manifest, 'utf8')).progress,
      5,
    );
    assert.deepEqual(fs.readdirSync(directory), ['demo.json']);
  } finally {
    fs.renameSync = originalRename;
  }
});


test('terminal render failure remains visible when manifest persistence is unavailable', () => {
  const job = createTrackedRenderJob({
    id: 'render-terminal-fallback',
    workspace: 'demo',
    status: 'running',
    progress: 25,
    step: 'encoding',
  }, directory);
  const manifest = path.join(directory, 'demo.json');
  const originalRename = fs.renameSync;

  fs.renameSync = function (source, target) {
    if (path.resolve(String(target)) === path.resolve(manifest)) {
      const error = new Error('simulated storage full');
      error.code = 'ENOSPC';
      throw error;
    }
    return originalRename.call(fs, source, target);
  };

  try {
    assert.throws(() => { job.status = 'error'; }, (error) => error.code === 'ENOSPC');
    updateRenderJobInMemory(job, {
      status: 'error',
      error: 'Render gagal; status tidak dapat disimpan',
      step: 'Gagal menyimpan status render',
      persistence_error: true,
    });

    assert.equal(job.status, 'error');
    assert.equal(job.persistence_error, true);
    const persisted = JSON.parse(fs.readFileSync(manifest, 'utf8'));
    assert.equal(persisted.status, 'running');
    assert.equal(persisted.progress, 25);
  } finally {
    fs.renameSync = originalRename;
  }

  // Once storage recovers, the next successful transition becomes durable and
  // clears the in-memory-only persistence warning.
  job.step = 'failure recorded';
  assert.equal(job.persistence_error, undefined);
  const saved = JSON.parse(fs.readFileSync(manifest, 'utf8'));
  assert.equal(saved.status, 'error');
  assert.equal(saved.step, 'failure recorded');
  assert.equal('persistence_error' in saved, false);
});


test('startup recovery keeps an interrupted job visible when manifest persistence fails', () => {
  persistRenderJob({
    id: 'render-recovery-write-failure',
    workspace: 'recovery_ws',
    status: 'running',
    progress: 72,
    step: 'encoding',
  }, directory);
  const manifest = path.join(directory, 'recovery_ws.json');
  const originalRename = fs.renameSync;

  fs.renameSync = function (source, target) {
    if (path.resolve(String(target)) === path.resolve(manifest)) {
      const error = new Error('simulated storage full');
      error.code = 'ENOSPC';
      throw error;
    }
    return originalRename.call(fs, source, target);
  };

  let recovered;
  try {
    recovered = recoverRenderJobs(directory);
  } finally {
    fs.renameSync = originalRename;
  }

  const inMemory = recovered.get('recovery_ws');
  assert.ok(inMemory);
  assert.equal(inMemory.status, 'interrupted');
  assert.equal(inMemory.persistence_error, true);
  assert.match(inMemory.error, /gagal disimpan/);
  assert.equal(JSON.parse(fs.readFileSync(manifest, 'utf8')).status, 'running');

  // A later restart can complete the recovery write once storage is healthy.
  const retried = recoverRenderJobs(directory);
  assert.equal(retried.get('recovery_ws').status, 'interrupted');
  assert.equal(retried.get('recovery_ws').persistence_error, undefined);
  assert.equal(JSON.parse(fs.readFileSync(manifest, 'utf8')).status, 'interrupted');
});
