'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const tempHome = fs.mkdtempSync(path.join(os.tmpdir(), 'contentstudio-path-tests-'));
process.env.HOME = tempHome;
const bridge = require('../android/app/src/main/assets/studio-bridge.js');

const workspaceRoot = path.join(tempHome, 'ContentStudio', 'workspaces');
const workspace = path.join(workspaceRoot, 'safe-project');
const audioDir = path.join(workspace, 'audio');
fs.mkdirSync(audioDir, { recursive: true });
const audioFile = path.join(audioDir, 'voice.mp3');
fs.writeFileSync(audioFile, Buffer.from('test-audio'));

test('accepts an existing file inside the selected workspace', () => {
  assert.equal(
    bridge.resolveWorkspaceInputFile(workspace, 'audio/voice.mp3'),
    fs.realpathSync(audioFile),
  );
});

test('rejects relative traversal outside the workspace', () => {
  assert.throws(
    () => bridge.resolveWorkspaceInputFile(workspace, '../outside.mp3'),
    (error) => error.statusCode === 400,
  );
});

test('rejects absolute file paths', () => {
  assert.throws(
    () => bridge.resolveWorkspaceInputFile(workspace, audioFile),
    (error) => error.statusCode === 400,
  );
});

test('rejects symlinks that resolve outside the workspace', () => {
  const outside = path.join(tempHome, 'private.mp3');
  const link = path.join(audioDir, 'outside.mp3');
  fs.writeFileSync(outside, Buffer.from('private'));
  fs.symlinkSync(outside, link);
  assert.throws(
    () => bridge.resolveWorkspaceInputFile(workspace, 'audio/outside.mp3'),
    (error) => error.statusCode === 400,
  );
});

test('rejects a workspace symlink that resolves outside the workspaces root', () => {
  const externalWorkspace = path.join(tempHome, 'external-workspace');
  fs.mkdirSync(externalWorkspace, { recursive: true });
  fs.symlinkSync(externalWorkspace, path.join(workspaceRoot, 'linked-project'));
  assert.throws(
    () => bridge.resolveWorkspaceRoot('linked-project'),
    (error) => error.statusCode === 400,
  );
});

test('workspace project APIs reject dot-dot workspace names and duplicate creation', async () => {
  assert.throws(() => bridge.readWorkspaceProject('..'));
  assert.throws(() => bridge.writeWorkspaceProject('..', { scenes: [] }));
  assert.equal(bridge.scanWorkspaceFiles('..'), null);
  await assert.rejects(() => bridge.deleteWorkspace('..'));
  assert.throws(() => bridge.createWorkspace('safe-project'), /sudah ada/);
});

test('render dimensions preserve all supported aspect ratios', () => {
  const expected = {
    '16:9': [1920, 1080],
    '9:16': [1080, 1920],
    '1:1': [1080, 1080],
    '4:5': [1080, 1350],
  };
  for (const [ratio, [width, height]] of Object.entries(expected)) {
    const result = bridge.resolveRenderDimensions(ratio, '1080p');
    assert.equal(result.width, width, ratio);
    assert.equal(result.height, height, ratio);
    assert.equal(result.ratio, ratio, ratio);
  }
});

test('render dimensions accept exact DNA WxH resolutions', () => {
  const result = bridge.resolveRenderDimensions('16:9', '1920x1080');
  assert.deepEqual(result, { width: 1920, height: 1080, ratio: '16:9' });
});

test('render dimensions reject an invalid ratio instead of silently defaulting', () => {
  assert.throws(() => bridge.resolveRenderDimensions('3:2', '1080p'), /Rasio output tidak didukung/);
});

test('workspace and library asset resolvers reject traversal and external symlinks', () => {
  const outside = path.join(tempHome, 'outside-video.mp4');
  fs.writeFileSync(outside, Buffer.from('outside'));
  assert.throws(() => bridge.resolveWorkspaceAssetFile(workspace, '../outside-video.mp4'));
  assert.throws(() => bridge.resolveLibraryInputFile('../outside-video.mp4'));

  const libraryDir = path.join(tempHome, 'ContentStudio', 'library', 'video');
  fs.mkdirSync(libraryDir, { recursive: true });
  const externalLink = path.join(libraryDir, 'external.mp4');
  fs.symlinkSync(outside, externalLink);
  assert.throws(() => bridge.resolveLibraryInputFile('video/external.mp4'));
});

test('media stream only exposes approved media roots and blocks symlink escapes', () => {
  assert.equal(
    bridge.resolveSafeMediaPath('workspaces/safe-project/audio/voice.mp3'),
    fs.realpathSync(audioFile),
  );
  assert.equal(bridge.resolveSafeMediaPath('config/providers.json'), null);
  assert.equal(bridge.resolveSafeMediaPath('state/render-jobs.json'), null);
  assert.equal(bridge.resolveSafeMediaPath('workspaces/safe-project/audio/outside.mp3'), null);
});

test('running render jobs are recovered as interrupted after bridge restart', () => {
  const workspaceName = 'recovery-workspace';
  bridge.renderJobs.set(workspaceName, {
    id: 'render-recovery-test',
    workspace: workspaceName,
    status: 'running',
    progress: 42,
    step: 'Rendering',
    output_file: null,
    size: 0,
    error: null,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
    cancel_requested: false,
  });
  bridge.persistRenderJobs();

  const modulePath = require.resolve('../android/app/src/main/assets/studio-bridge.js');
  delete require.cache[modulePath];
  const restartedBridge = require(modulePath);
  const recovered = restartedBridge.renderJobs.get(workspaceName);
  assert.ok(recovered);
  assert.equal(recovered.status, 'interrupted');
  assert.match(recovered.error, /Runtime berhenti/);
});
