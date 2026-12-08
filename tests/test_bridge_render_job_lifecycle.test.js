'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const home = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-render-lifecycle-'));
process.env.HOME = home;
const { requestRenderCancellation, runRenderCommand, validateRenderProbe, readProcessStartTime, killOrphanRenderProcess } = require('../android/app/src/main/assets/studio-bridge');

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


test('render output probe requires video, audio, positive dimensions and duration', () => {
  const valid = validateRenderProbe(JSON.stringify({
    streams: [
      { codec_type: 'video', codec_name: 'h264', width: 1280, height: 720 },
      { codec_type: 'audio', codec_name: 'aac' },
    ],
    format: { duration: '12.5' },
  }));
  assert.equal(valid.video_codec, 'h264');
  assert.equal(valid.audio_codec, 'aac');
  assert.equal(valid.duration, 12.5);

  for (const invalid of [
    { streams: [{ codec_type: 'video', width: 1280, height: 720 }], format: { duration: '12' } },
    { streams: [{ codec_type: 'audio' }], format: { duration: '12' } },
    { streams: [{ codec_type: 'video', width: 0, height: 720 }, { codec_type: 'audio' }], format: { duration: '12' } },
    { streams: [{ codec_type: 'video', width: 1280, height: 720 }, { codec_type: 'audio' }], format: { duration: '0' } },
  ]) {
    assert.throws(() => validateRenderProbe(JSON.stringify(invalid)), /Output render tidak valid/);
  }
});


test('process start time parser handles command names containing spaces', () => {
  const procRoot = path.join(home, 'fake-proc');
  const statDir = path.join(procRoot, '4321');
  fs.mkdirSync(statDir, { recursive: true });
  const rest = ['S', ...Array.from({ length: 18 }, (_, index) => String(index + 1)), '987654'];
  fs.writeFileSync(path.join(statDir, 'stat'), `4321 (node process with spaces) ${rest.join(' ')}`);
  assert.equal(readProcessStartTime(4321, procRoot), '987654');
});


test('orphan render cleanup kills only the matching PID generation', () => {
  const procRoot = path.join(home, 'fake-proc');
  const statDir = path.join(procRoot, '4321');
  fs.mkdirSync(statDir, { recursive: true });
  const rest = ['S', ...Array.from({ length: 18 }, (_, index) => String(index + 1)), '987654'];
  fs.writeFileSync(path.join(statDir, 'stat'), `4321 (ffmpeg worker) ${rest.join(' ')}`);

  const signals = [];
  const killFn = (pid, signal) => signals.push({ pid, signal });
  assert.equal(
    killOrphanRenderProcess({ process_pid: 4321, process_start_time: '987654' }, procRoot, killFn),
    true,
  );
  assert.deepEqual(signals, [{ pid: -4321, signal: 'SIGKILL' }]);

  signals.length = 0;
  assert.equal(
    killOrphanRenderProcess({ process_pid: 4321, process_start_time: 'old-generation' }, procRoot, killFn),
    false,
  );
  assert.deepEqual(signals, []);
});


test('render cancellation signals detached process-group descendants', async () => {
  const marker = path.join(home, 'render-descendant-terminated.txt');
  const readyFile = path.join(home, 'render-descendant-ready.txt');
  const childPidFile = path.join(home, 'render-descendant.pid');
  const childScript = [
    "const fs = require('node:fs');",
    `process.on('SIGTERM', () => { fs.writeFileSync(${JSON.stringify(marker)}, 'SIGTERM'); process.exit(0); });`,
    `fs.writeFileSync(${JSON.stringify(readyFile)}, 'ready');`,
    "setInterval(() => {}, 1000);",
  ].join('');
  const parentScript = [
    "const { spawn } = require('node:child_process');",
    "const fs = require('node:fs');",
    `const child = spawn(process.execPath, ['-e', ${JSON.stringify(childScript)}], { stdio: 'ignore' });`,
    `fs.writeFileSync(${JSON.stringify(childPidFile)}, String(child.pid));`,
    "setInterval(() => {}, 1000);",
  ].join('');

  const job = { id: 'render-with-descendant', workspace: 'descendant-demo', status: 'running', cancel_requested: false };
  const jobs = new Map([['descendant-demo', job]]);
  const command = runRenderCommand(job, process.execPath, ['-e', parentScript]);

  for (let attempt = 0; attempt < 200 && !fs.existsSync(readyFile); attempt += 1) {
    await new Promise((resolve) => setTimeout(resolve, 10));
  }
  assert.equal(fs.existsSync(readyFile), true, 'render descendant must install its signal handler before cancellation');
  assert.equal(fs.existsSync(childPidFile), true, 'render child should start a descendant');
  const descendantPid = Number(fs.readFileSync(childPidFile, 'utf8'));
  assert.ok(descendantPid > 1);

  const result = requestRenderCancellation('descendant-demo', jobs);
  assert.equal(result.ok, true);
  await assert.rejects(command, (error) => error.code === 'RENDER_CANCELLED');

  for (let attempt = 0; attempt < 200 && !fs.existsSync(marker); attempt += 1) {
    await new Promise((resolve) => setTimeout(resolve, 10));
  }
  assert.equal(fs.existsSync(marker), true, 'descendant must receive SIGTERM from the process group');
  assert.equal(fs.readFileSync(marker, 'utf8'), 'SIGTERM');
});
