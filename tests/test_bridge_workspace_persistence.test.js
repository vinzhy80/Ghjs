'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { EventEmitter } = require('node:events');

const home = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-bridge-test-'));
process.env.HOME = home;
process.env.PORT = '0';
const prefix = path.join(home, 'prefix');
process.env.PREFIX = prefix;
const binDir = path.join(prefix, 'bin');
fs.mkdirSync(binDir, { recursive: true });
const ffmpegPath = path.join(binDir, 'ffmpeg');
const ffprobePath = path.join(binDir, 'ffprobe');
fs.writeFileSync(ffmpegPath, '#!/bin/sh\nfor arg in "$@"; do output="$arg"; done\nprintf "fake-mp4" > "$output"\n', 'utf8');
fs.chmodSync(ffmpegPath, 0o755);
function writeProbe(valid = true) {
  const data = valid
    ? { format: { duration: '1.0' }, streams: [{ codec_type: 'video', width: 720, height: 1280 }] }
    : { format: { duration: '0' }, streams: [] };
  fs.writeFileSync(ffprobePath, `#!/bin/sh\necho '${JSON.stringify(data)}'\n`, 'utf8');
  fs.chmodSync(ffprobePath, 0o755);
}
writeProbe();
const bridge = require('../android/app/src/main/assets/studio-bridge.js');
const workspaces = path.join(home, 'ContentStudio', 'workspaces');


function writeAudioProbe(valid = true, exitCode = 0) {
  const data = valid
    ? { format: { duration: '2.5' }, streams: [{ codec_type: 'audio', codec_name: 'mp3', sample_rate: '24000', channels: 1 }] }
    : { format: { duration: '0' }, streams: [] };
  fs.writeFileSync(
    ffprobePath,
    `#!/bin/sh\nif [ ${exitCode} -ne 0 ]; then exit ${exitCode}; fi\necho '${JSON.stringify(data)}'\n`,
    'utf8'
  );
  fs.chmodSync(ffprobePath, 0o755);
}

function installFakeTtsPython() {
  const pythonPath = path.join(binDir, 'python3');
  fs.writeFileSync(
    pythonPath,
    '#!/bin/sh\nif [ "$1" = "-c" ]; then exit 0; fi\nnext=0\nfor arg in "$@"; do if [ "$next" = "1" ]; then output="$arg"; next=0; elif [ "$arg" = "--write-media" ]; then next=1; fi; done\nprintf "fake-mp3-data" > "$output"\n',
    'utf8'
  );
  fs.chmodSync(pythonPath, 0o755);
}

function makeTtsRequest(body) {
  const req = new EventEmitter();
  process.nextTick(() => {
    req.emit('data', Buffer.from(JSON.stringify(body)));
    req.emit('end');
  });
  return req;
}

function runTts(body) {
  return new Promise((resolve) => {
    const res = {
      writableEnded: false,
      writeHead(statusCode) { this.statusCode = statusCode; },
      end(raw) {
        this.body = JSON.parse(raw);
        this.writableEnded = true;
        resolve(this);
      },
    };
    bridge.handleTts(makeTtsRequest(body), res);
  });
}

function makeWorkspace(name = 'sample') {
  const dir = path.join(workspaces, name);
  fs.mkdirSync(dir, { recursive: true });
  return { dir, file: path.join(dir, 'project.json') };
}

test('running render jobs persist and recover as interrupted after Bridge restart', () => {
  const job = bridge.createTrackedRenderJob({
    id: 'render-recovery-test',
    workspace: 'recovery',
    status: 'running',
    progress: 42,
    step: 'Menggabungkan segmen video...',
    output_file: null,
    size: 0,
    error: null,
    created_at: new Date().toISOString(),
  });
  bridge.renderJobs.set('recovery', job);
  assert.equal(bridge.persistRenderJobs(), true);
  const stateFile = path.join(home, '.contentstudio', 'render-jobs.json');
  job.progress = 47;
  let saved = JSON.parse(fs.readFileSync(stateFile, 'utf8'));
  assert.equal(saved.recovery.status, 'running');
  assert.equal(saved.recovery.progress, 47);

  assert.equal(bridge.recoverRenderJobs(), 1);
  const recovered = bridge.renderJobs.get('recovery');
  assert.equal(recovered.status, 'interrupted');
  assert.match(recovered.error, /Bridge dimulai ulang/);
  assert.equal(JSON.parse(fs.readFileSync(stateFile, 'utf8')).recovery.status, 'interrupted');
});

test('render publishes only after FFprobe validates the temporary artifact', async () => {
  const { dir } = makeWorkspace('render-valid');
  fs.mkdirSync(path.join(dir, 'renders'), { recursive: true });
  const job = { status: 'running', progress: 0 };
  await bridge.executeRenderPipeline('render-valid', {
    aspect_ratio: '9:16',
    scenes: [{ duration: 1, narration: 'Forest' }],
    audio: {},
  }, {}, job);
  assert.equal(job.status, 'done', job.error || job.step);
  assert.match(job.output_file, /^renders\/final_.*\.mp4$/);
  assert.ok(fs.statSync(path.join(dir, job.output_file)).size > 0);
});

test('FFprobe rejection leaves no published final MP4', async () => {
  const { dir } = makeWorkspace('render-probe-fail');
  fs.mkdirSync(path.join(dir, 'renders'), { recursive: true });
  writeProbe(false);
  const job = { status: 'running', progress: 0 };
  await bridge.executeRenderPipeline('render-probe-fail', {
    aspect_ratio: '9:16', scenes: [{ duration: 1 }], audio: {},
  }, {}, job);
  assert.equal(job.status, 'error');
  assert.ok(job.error);
  assert.equal(fs.readdirSync(path.join(dir, 'renders')).filter((name) => /^final_.*\.mp4$/.test(name)).length, 0);
  writeProbe(true);
});

test('metadata persistence failure rolls back published render artifact', async () => {
  const { dir, file } = makeWorkspace('render-metadata-fail');
  fs.mkdirSync(path.join(dir, 'renders'), { recursive: true });
  fs.writeFileSync(file, '{broken', 'utf8');
  const job = { status: 'running', progress: 0 };
  await bridge.executeRenderPipeline('render-metadata-fail', {
    aspect_ratio: '9:16', scenes: [{ duration: 1 }], audio: {},
  }, {}, job);
  assert.equal(job.status, 'error');
  assert.equal(fs.readdirSync(path.join(dir, 'renders')).filter((name) => /^final_.*\.mp4$/.test(name)).length, 0);
});


test('TTS validates MP3 stream and duration before publishing the audio file', async () => {
  const { dir } = makeWorkspace('tts-valid');
  installFakeTtsPython();
  writeAudioProbe(true);
  const response = await runTts({ workspace: 'tts-valid', text: 'A quiet forest at dawn', voice: 'brian' });
  assert.equal(response.statusCode, 200, response.body.error);
  assert.equal(response.body.status, 'ok');
  assert.ok(fs.existsSync(path.join(dir, response.body.file.rel_path)));
  assert.deepEqual(fs.readdirSync(path.join(dir, 'audio')), [response.body.file.name]);
  writeProbe(true);
});

test('TTS rejects non-empty output without a valid audio stream and removes temporary files', async () => {
  const { dir } = makeWorkspace('tts-invalid');
  installFakeTtsPython();
  writeAudioProbe(false);
  const response = await runTts({ workspace: 'tts-invalid', text: 'Invalid audio fixture', voice: 'brian' });
  assert.equal(response.statusCode, 500);
  assert.match(response.body.error, /audio stream|durasi/i);
  assert.deepEqual(fs.readdirSync(path.join(dir, 'audio')), []);
  writeProbe(true);
});

test('TTS fails closed when FFprobe cannot inspect the generated audio', async () => {
  const { dir } = makeWorkspace('tts-probe-fail');
  installFakeTtsPython();
  writeAudioProbe(true, 19);
  const response = await runTts({ workspace: 'tts-probe-fail', text: 'Probe failure fixture', voice: 'brian' });
  assert.equal(response.statusCode, 500);
  assert.match(response.body.error, /FFprobe|Validasi audio/i);
  assert.deepEqual(fs.readdirSync(path.join(dir, 'audio')), []);
  writeProbe(true);
});

test.after(() => {
  fs.rmSync(home, { recursive: true, force: true });
});

test('new workspace receives default project metadata', () => {
  const { file } = makeWorkspace();
  const project = bridge.readWorkspaceProject('sample');
  assert.equal(project.name, 'sample');
  assert.deepEqual(project.scenes, []);
  assert.equal(JSON.parse(fs.readFileSync(file, 'utf8')).name, 'sample');
});

test('malformed existing project metadata fails closed', () => {
  const { file } = makeWorkspace('malformed');
  fs.writeFileSync(file, '{"scenes":[', 'utf8');
  assert.throws(() => bridge.readWorkspaceProject('malformed'), /metadata rusak/);
  assert.equal(fs.readFileSync(file, 'utf8'), '{"scenes":[');
});

test('non-object project JSON is rejected', () => {
  const { file } = makeWorkspace('array');
  fs.writeFileSync(file, '[]', 'utf8');
  assert.throws(() => bridge.readWorkspaceProject('array'), /harus object JSON/);
});

test('writes refuse to overwrite malformed metadata', () => {
  const { file } = makeWorkspace('protected');
  const original = '{"title":"preserve this",';
  fs.writeFileSync(file, original, 'utf8');
  assert.throws(() => bridge.writeWorkspaceProject('protected', { scenes: [] }), /metadata rusak/);
  assert.equal(fs.readFileSync(file, 'utf8'), original);
});

test('atomic rename failure preserves prior metadata and removes temporary file', () => {
  const { file } = makeWorkspace('atomic');
  const original = JSON.stringify({ name: 'atomic', scenes: [{ title: 'keep' }] });
  fs.writeFileSync(file, original, 'utf8');
  const rename = fs.renameSync;
  try {
    fs.renameSync = () => { throw new Error('simulated rename failure'); };
    assert.throws(
      () => bridge.writeWorkspaceProject('atomic', { scenes: [{ title: 'replace' }] }),
      /secara atomik/
    );
  } finally {
    fs.renameSync = rename;
  }
  assert.equal(fs.readFileSync(file, 'utf8'), original);
  assert.deepEqual(fs.readdirSync(path.dirname(file)), ['project.json']);
});

test('workspace listing initializes missing legacy metadata with defaults', () => {
  makeWorkspace('legacy-missing');
  const entry = bridge.listWorkspaces().find((item) => item.name === 'legacy-missing');
  assert.ok(entry);
  assert.equal(entry.project.name, 'legacy-missing');
  assert.deepEqual(entry.project.scenes, []);
  assert.equal(fs.existsSync(path.join(workspaces, 'legacy-missing', 'project.json')), true);
});

test('workspace listing surfaces metadata errors instead of fabricating an empty project', () => {
  const { file } = makeWorkspace('listed-corrupt');
  fs.writeFileSync(file, '{broken', 'utf8');
  const entry = bridge.listWorkspaces().find((item) => item.name === 'listed-corrupt');
  assert.ok(entry);
  assert.equal(entry.project, null);
  assert.match(entry.project_error, /metadata rusak/);
});


test('FFmpeg failure after writing a partial output never publishes a final MP4', async () => {
  const { dir } = makeWorkspace('render-ffmpeg-partial-fail');
  const rendersDir = path.join(dir, 'renders');
  fs.mkdirSync(rendersDir, { recursive: true });
  const originalFfmpeg = fs.readFileSync(ffmpegPath, 'utf8');
  try {
    fs.writeFileSync(
      ffmpegPath,
      '#!/bin/sh\\nfor arg in "$@"; do output="$arg"; done\\nprintf "partial-mp4" > "$output"\\nexit 17\\n',
      'utf8'
    );
    fs.chmodSync(ffmpegPath, 0o755);
    const job = { status: 'running', progress: 0 };
    await bridge.executeRenderPipeline('render-ffmpeg-partial-fail', {
      aspect_ratio: '9:16',
      scenes: [{ duration: 1, narration: 'Forest' }],
      audio: {},
    }, {}, job);
    assert.equal(job.status, 'error');
    assert.match(job.error, /FFmpeg|kode|17/i);
    assert.equal(
      fs.readdirSync(rendersDir).filter((name) => /^final_.*\\.mp4$/.test(name)).length,
      0
    );
    assert.equal(fs.existsSync(path.join(dir, '.tmp_render')), false);
  } finally {
    fs.writeFileSync(ffmpegPath, originalFfmpeg, 'utf8');
    fs.chmodSync(ffmpegPath, 0o755);
  }
});


test('corrupt render job state is preserved and surfaced as a recovery error', () => {
  const stateFile = path.join(home, '.contentstudio', 'render-jobs.json');
  const corrupt = '{"recovery":';
  fs.writeFileSync(stateFile, corrupt, 'utf8');
  assert.equal(bridge.recoverRenderJobs(), 0);
  assert.match(bridge.getRenderJobsRecoveryError(), /tidak dapat dibaca/);
  assert.equal(fs.readFileSync(stateFile, 'utf8'), corrupt);
});

test('invalid render job entries are reported while valid entries remain recoverable', () => {
  const stateFile = path.join(home, '.contentstudio', 'render-jobs.json');
  fs.writeFileSync(stateFile, JSON.stringify({
    good: { id: 'good-job', status: 'done', progress: 100 },
    bad: null,
  }), 'utf8');
  assert.equal(bridge.recoverRenderJobs(), 1);
  assert.equal(bridge.renderJobs.get('good').status, 'done');
  assert.match(bridge.getRenderJobsRecoveryError(), /entri status render tidak valid/);
});


test('render job mutation rolls back when durable persistence fails', () => {
  const job = bridge.createTrackedRenderJob({
    id: 'render-persist-fail',
    workspace: 'persist-fail',
    status: 'running',
    progress: 10,
  });
  bridge.renderJobs.set('persist-fail', job);
  assert.equal(bridge.persistRenderJobs(), true);
  const rename = fs.renameSync;
  try {
    fs.renameSync = () => { throw new Error('simulated render state disk failure'); };
    job.progress = 55;
  } finally {
    fs.renameSync = rename;
  }
  assert.equal(job.progress, 55);
  assert.match(bridge.getRenderJobPersistenceError('persist-fail'), /tidak dapat disimpan/);
  job.progress = 20;
  assert.equal(job.progress, 20);
  assert.equal(bridge.getRenderJobPersistenceError('persist-fail'), null);
  const saved = JSON.parse(fs.readFileSync(path.join(home, '.contentstudio', 'render-jobs.json'), 'utf8'));
  assert.equal(saved['persist-fail'].progress, 20);
});


test('published render remains referenced when final job-state persistence fails', async () => {
  const { dir, file } = makeWorkspace('render-state-fail-after-metadata');
  fs.mkdirSync(path.join(dir, 'renders'), { recursive: true });
  const project = {
    name: 'render-state-fail-after-metadata',
    scenes: [{ duration: 1, narration: 'Forest' }],
    audio: {},
  };
  fs.writeFileSync(file, JSON.stringify(project), 'utf8');
  const job = bridge.createTrackedRenderJob({
    id: 'render-state-final-failure',
    workspace: 'render-state-fail-after-metadata',
    status: 'running',
    progress: 0,
    output_file: null,
  });
  bridge.renderJobs.set(job.workspace, job);
  assert.equal(bridge.persistRenderJobs(), true);

  const rename = fs.renameSync;
  try {
    fs.renameSync = (source, destination) => {
      if (String(destination).endsWith(path.join('.contentstudio', 'render-jobs.json'))) {
        throw new Error('simulated final job-state persistence failure');
      }
      return rename(source, destination);
    };
    await bridge.executeRenderPipeline(job.workspace, project, {}, job);
  } finally {
    fs.renameSync = rename;
  }

  const savedProject = JSON.parse(fs.readFileSync(file, 'utf8'));
  assert.match(savedProject.output_file, /^renders\/final_.*\.mp4$/);
  assert.equal(fs.existsSync(path.join(dir, savedProject.output_file)), true);
  assert.match(bridge.getRenderJobPersistenceError(job.workspace), /tidak dapat disimpan/);
  assert.equal(job.status, 'error');
});


test('downloadMedia rejects non-JSON CLI output instead of reporting success', async () => {
  const engineDir = path.join(home, 'ContentStudio', 'engine');
  fs.mkdirSync(engineDir, { recursive: true });
  fs.writeFileSync(path.join(engineDir, 'media_fetcher.py'), '# test fixture\\n', 'utf8');
  const pythonPath = path.join(binDir, 'python3');
  fs.writeFileSync(pythonPath, `#!/bin/sh\nprintf '%s' "$FAKE_DOWNLOAD_STDOUT"\n`, 'utf8');
  fs.chmodSync(pythonPath, 0o755);
  const previous = process.env.FAKE_DOWNLOAD_STDOUT;
  process.env.FAKE_DOWNLOAD_STDOUT = 'unexpected output';
  try {
    await assert.rejects(bridge.downloadMedia({ url: 'https://example.test/video' }), /bukan JSON yang valid/);
  } finally {
    if (previous === undefined) delete process.env.FAKE_DOWNLOAD_STDOUT;
    else process.env.FAKE_DOWNLOAD_STDOUT = previous;
  }
});

test('downloadMedia accepts only a structured result with a verified artifact and passing QA', async () => {
  const engineDir = path.join(home, 'ContentStudio', 'engine');
  fs.mkdirSync(engineDir, { recursive: true });
  fs.writeFileSync(path.join(engineDir, 'media_fetcher.py'), '# test fixture\\n', 'utf8');
  const pythonPath = path.join(binDir, 'python3');
  fs.writeFileSync(pythonPath, `#!/bin/sh\nprintf '%s' "$FAKE_DOWNLOAD_STDOUT"\n`, 'utf8');
  fs.chmodSync(pythonPath, 0o755);
  const previous = process.env.FAKE_DOWNLOAD_STDOUT;
  process.env.FAKE_DOWNLOAD_STDOUT = JSON.stringify({
    status: 'ok', file: 'library/media/download-test.mp4', qa: { passed: true }
  });
  try {
    const result = await bridge.downloadMedia({ url: 'https://example.test/video' });
    assert.equal(result.status, 'ok');
    assert.equal(result.qa.passed, true);
  } finally {
    if (previous === undefined) delete process.env.FAKE_DOWNLOAD_STDOUT;
    else process.env.FAKE_DOWNLOAD_STDOUT = previous;
  }
});

test('downloadMedia rejects success-shaped JSON without a passing QA result', async () => {
  const engineDir = path.join(home, 'ContentStudio', 'engine');
  fs.mkdirSync(engineDir, { recursive: true });
  fs.writeFileSync(path.join(engineDir, 'media_fetcher.py'), '# test fixture\\n', 'utf8');
  const pythonPath = path.join(binDir, 'python3');
  fs.writeFileSync(pythonPath, `#!/bin/sh\nprintf '%s' "$FAKE_DOWNLOAD_STDOUT"\n`, 'utf8');
  fs.chmodSync(pythonPath, 0o755);
  const previous = process.env.FAKE_DOWNLOAD_STDOUT;
  process.env.FAKE_DOWNLOAD_STDOUT = JSON.stringify({
    status: 'ok', file: 'library/media/download-test.mp4', qa: { passed: false, issues: ['invalid'] }
  });
  try {
    await assert.rejects(bridge.downloadMedia({ url: 'https://example.test/video' }), /QA tidak lulus/);
  } finally {
    if (previous === undefined) delete process.env.FAKE_DOWNLOAD_STDOUT;
    else process.env.FAKE_DOWNLOAD_STDOUT = previous;
  }
});


test('library copy rejects traversal outside the workspace', () => {
  const { dir } = makeWorkspace('copy-traversal');
  const categoryDir = path.join(home, 'ContentStudio', 'library', 'video');
  fs.mkdirSync(categoryDir, { recursive: true });
  fs.writeFileSync(path.join(categoryDir, 'safe.mp4'), 'safe-media');
  assert.throws(
    () => bridge.copyLibraryAssetToWorkspace('video', 'safe.mp4', 'copy-traversal', '../../outside'),
    /harus berada di dalam workspace/
  );
  assert.equal(fs.existsSync(path.join(home, 'ContentStudio', 'outside', 'safe.mp4')), false);
  assert.equal(fs.existsSync(path.join(dir, 'assets', 'safe.mp4')), false);
});

test('library copy rejects a workspace target symlink that escapes the workspace', () => {
  const { dir } = makeWorkspace('copy-symlink-escape');
  const categoryDir = path.join(home, 'ContentStudio', 'library', 'video');
  const outsideDir = path.join(home, 'outside-library-target');
  fs.mkdirSync(categoryDir, { recursive: true });
  fs.mkdirSync(outsideDir, { recursive: true });
  fs.writeFileSync(path.join(categoryDir, 'safe.mp4'), 'safe-media');
  fs.symlinkSync(outsideDir, path.join(dir, 'escape'), 'dir');
  assert.throws(
    () => bridge.copyLibraryAssetToWorkspace('video', 'safe.mp4', 'copy-symlink-escape', 'escape'),
    /Symlink direktori tujuan keluar dari workspace/
  );
  assert.equal(fs.existsSync(path.join(outsideDir, 'safe.mp4')), false);
});

test('library copy rejects a source symlink outside its library category', () => {
  makeWorkspace('copy-source-symlink');
  const categoryDir = path.join(home, 'ContentStudio', 'library', 'video');
  const outsideDir = path.join(home, 'outside-library-source');
  fs.mkdirSync(categoryDir, { recursive: true });
  fs.mkdirSync(outsideDir, { recursive: true });
  fs.writeFileSync(path.join(outsideDir, 'secret.mp4'), 'outside-secret');
  fs.symlinkSync(path.join(outsideDir, 'secret.mp4'), path.join(categoryDir, 'linked.mp4'));
  assert.throws(
    () => bridge.copyLibraryAssetToWorkspace('video', 'linked.mp4', 'copy-source-symlink'),
    /Sumber library berada di luar kategori yang diizinkan/
  );
});

test('library copy atomically copies a valid asset into its workspace folder', () => {
  const { dir } = makeWorkspace('copy-valid');
  const categoryDir = path.join(home, 'ContentStudio', 'library', 'video');
  fs.mkdirSync(categoryDir, { recursive: true });
  fs.writeFileSync(path.join(categoryDir, 'valid.mp4'), 'valid-media');
  const result = bridge.copyLibraryAssetToWorkspace('video', 'valid.mp4', 'copy-valid');
  assert.equal(result.rel_path, 'assets/valid.mp4');
  assert.equal(fs.readFileSync(path.join(dir, 'assets', 'valid.mp4'), 'utf8'), 'valid-media');
  assert.equal(fs.readdirSync(path.join(dir, 'assets')).some((name) => name.endsWith('.part')), false);
});


test('library copy rejects a workspace root symlink outside workspaces', () => {
  const outsideDir = path.join(home, 'outside-workspace-root');
  const linkedWorkspace = path.join(workspaces, 'copy-workspace-root-link');
  const categoryDir = path.join(home, 'ContentStudio', 'library', 'video');
  fs.mkdirSync(outsideDir, { recursive: true });
  fs.mkdirSync(categoryDir, { recursive: true });
  fs.writeFileSync(path.join(categoryDir, 'safe.mp4'), 'safe-media');
  fs.symlinkSync(outsideDir, linkedWorkspace, 'dir');
  try {
    assert.throws(
      () => bridge.copyLibraryAssetToWorkspace('video', 'safe.mp4', 'copy-workspace-root-link'),
      /Workspace berada di luar root workspaces/
    );
    assert.equal(fs.existsSync(path.join(outsideDir, 'assets', 'safe.mp4')), false);
  } finally {
    fs.unlinkSync(linkedWorkspace);
  }
});

test('library copy rejects a category root symlink outside library', () => {
  const libraryRoot = path.join(home, 'ContentStudio', 'library');
  const categoryDir = path.join(libraryRoot, 'other');
  const backupDir = path.join(libraryRoot, 'other-test-backup');
  const outsideDir = path.join(home, 'outside-library-category');
  makeWorkspace('copy-category-symlink');
  fs.mkdirSync(outsideDir, { recursive: true });
  fs.writeFileSync(path.join(outsideDir, 'linked.bin'), 'outside-category');
  fs.renameSync(categoryDir, backupDir);
  fs.symlinkSync(outsideDir, categoryDir, 'dir');
  try {
    assert.throws(
      () => bridge.copyLibraryAssetToWorkspace('other', 'linked.bin', 'copy-category-symlink'),
      /Kategori sumber library berada di luar root library/
    );
  } finally {
    fs.unlinkSync(categoryDir);
    fs.renameSync(backupDir, categoryDir);
  }
});


function runAudioMasterRequest(body) {
  return new Promise((resolve) => {
    const req = new EventEmitter();
    process.nextTick(() => {
      req.emit('data', Buffer.from(JSON.stringify(body)));
      req.emit('end');
    });
    const res = {
      statusCode: 0,
      writeHead(code) { this.statusCode = code; },
      end(raw) { this.body = JSON.parse(raw); resolve(this); },
    };
    bridge.handleAudioMaster(req, res);
  });
}

test('audio mastering rejects relative traversal outside the workspace', async () => {
  const { dir } = makeWorkspace('audio-master-traversal');
  fs.mkdirSync(path.join(dir, 'audio'), { recursive: true });
  const result = await runAudioMasterRequest({
    workspace: 'audio-master-traversal',
    file: '../../outside.mp3',
  });
  assert.equal(result.statusCode, 403);
  assert.match(result.body.error, /keluar dari workspace/);
});

test('audio mastering rejects absolute input paths', async () => {
  makeWorkspace('audio-master-absolute');
  const result = await runAudioMasterRequest({
    workspace: 'audio-master-absolute',
    file: path.join(home, 'outside.mp3'),
  });
  assert.equal(result.statusCode, 400);
  assert.match(result.body.error, /harus relatif/);
});

test('audio mastering rejects a symlink input that escapes the workspace', async () => {
  const { dir } = makeWorkspace('audio-master-symlink');
  const audioDir = path.join(dir, 'audio');
  const outsideDir = path.join(home, 'outside-audio-master');
  fs.mkdirSync(audioDir, { recursive: true });
  fs.mkdirSync(outsideDir, { recursive: true });
  fs.writeFileSync(path.join(outsideDir, 'secret.mp3'), 'outside-audio');
  fs.symlinkSync(path.join(outsideDir, 'secret.mp3'), path.join(audioDir, 'escape.mp3'));
  const result = await runAudioMasterRequest({
    workspace: 'audio-master-symlink',
    file: 'audio/escape.mp3',
  });
  assert.equal(result.statusCode, 403);
  assert.match(result.body.error, /berada di luar workspace/);
});

test('audio mastering accepts a regular audio file and writes output inside workspace', async () => {
  const { dir } = makeWorkspace('audio-master-valid');
  const audioDir = path.join(dir, 'audio');
  fs.mkdirSync(audioDir, { recursive: true });
  fs.writeFileSync(path.join(audioDir, 'voice.mp3'), 'valid-audio-input');
  const result = await runAudioMasterRequest({
    workspace: 'audio-master-valid',
    file: 'audio/voice.mp3',
  });
  assert.equal(result.statusCode, 200);
  assert.equal(result.body.status, 'ok');
  assert.equal(result.body.file.rel_path, 'audio/voice_master.m4a');
  assert.equal(fs.existsSync(path.join(dir, result.body.file.rel_path)), true);
});
