'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const home = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-render-lifecycle-'));
process.env.HOME = home;
const { requestRenderCancellation, runRenderCommand } = require('../android/app/src/main/assets/studio-bridge');

test.after(() => {
  fs.rmSync(home, { recursive: true, force: true });
});

test('render cancellation is rejected when there is no running job', () => {
  const result = requestRenderCancellation('missing', new Map());
  assert.equal(result.ok, false);
  assert.equal(result.code, 'NO_ACTIVE_RENDER');
});

test('pre-cancelled render command never spawns a child process', async () => {
  const job = { id: 'pre-cancelled', cancel_requested: true };
  await assert.rejects(
    runRenderCommand(job, process.execPath, ['-e', 'process.exit(0)']),
    (error) => error.code === 'RENDER_CANCELLED',
  );
});

test('active render child receives TERM and command promise waits for exit', async () => {
  const job = { id: 'active-render', workspace: 'demo', status: 'running', cancel_requested: false };
  const jobs = new Map([['demo', job]]);
  const command = runRenderCommand(job, process.execPath, ['-e', 'setInterval(() => {}, 1000)']);

  for (let attempt = 0; attempt < 50; attempt += 1) {
    await new Promise((resolve) => setImmediate(resolve));
    const result = requestRenderCancellation('demo', jobs);
    if (result.ok && job.cancel_requested) break;
  }

  await assert.rejects(
    command,
    (error) => error.code === 'RENDER_CANCELLED',
  );
  assert.equal(job.cancel_requested, true);
});
