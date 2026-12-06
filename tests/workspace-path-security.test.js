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
