'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { PassThrough } = require('node:stream');

const tempHome = fs.mkdtempSync(path.join(os.tmpdir(), 'contentstudio-phase1-'));
process.env.HOME = tempHome;
process.env.CONTENT_STUDIO_BRIDGE_TOKEN = 'phase1-test-token';
const bridge = require('../android/app/src/main/assets/studio-bridge.js');

const studioRoot = path.join(tempHome, 'ContentStudio');
const workspace = path.join(studioRoot, 'workspaces', 'project-one');
const audioDir = path.join(workspace, 'audio');
fs.mkdirSync(audioDir, { recursive: true });
const mediaFile = path.join(audioDir, 'voice.mp3');
fs.writeFileSync(mediaFile, Buffer.from('audio'));

test('media stream accepts files in approved workspace roots', () => {
  assert.equal(
    bridge.resolveSafeMediaPath('workspaces/project-one/audio/voice.mp3'),
    fs.realpathSync(mediaFile),
  );
});

test('media stream rejects secrets and non-media private files', () => {
  const secrets = path.join(studioRoot, '.cache');
  fs.mkdirSync(secrets, { recursive: true });
  fs.writeFileSync(path.join(secrets, 'media_keys.json'), '{"pexelsKey":"secret"}');
  assert.equal(bridge.resolveSafeMediaPath('.cache/media_keys.json'), null);
  assert.equal(bridge.resolveSafeMediaPath('config/providers.json'), null);
  assert.equal(bridge.resolveSafeMediaPath('../.cache/media_keys.json'), null);
});

test('media stream and delete reject symlink components', () => {
  const outside = path.join(tempHome, 'outside.mp3');
  fs.writeFileSync(outside, Buffer.from('private'));
  const linked = path.join(audioDir, 'outside.mp3');
  fs.symlinkSync(outside, linked);
  assert.equal(bridge.resolveSafeMediaPath('workspaces/project-one/audio/outside.mp3'), null);
  assert.equal(bridge.resolveDeletableMediaPath('workspaces/project-one/audio/outside.mp3'), null);
});

test('media delete only resolves files inside approved roots', () => {
  const result = bridge.resolveDeletableMediaPath('workspaces/project-one/audio/voice.mp3');
  assert.equal(result.full, fs.realpathSync(mediaFile));
  assert.equal(result.rel, 'workspaces/project-one/audio/voice.mp3');
  assert.equal(bridge.resolveDeletableMediaPath('.cache/media_keys.json'), null);
});

test('JSON body reader rejects oversized chunked requests with 413 and drains without buffering', async () => {
  const req = new PassThrough();
  req.headers = {};
  const parsed = bridge.readJsonBody(req);
  req.write(Buffer.alloc(1024 * 1024, 0x61));
  req.write(Buffer.alloc(1024 * 1024, 0x61));
  req.end(Buffer.from('x'));
  await assert.rejects(parsed, (error) => error.statusCode === 413);
});

test('JSON body reader rejects oversized declared content length', async () => {
  const req = new PassThrough();
  req.headers = { 'content-length': String(3 * 1024 * 1024) };
  const parsed = bridge.readJsonBody(req);
  req.end();
  await assert.rejects(parsed, (error) => error.statusCode === 413);
});

test('media API keys are stored atomically with private file and directory permissions', () => {
  const result = bridge.saveMediaConfig({ pexelsKey: 'pexels-test-secret', pixabayKey: 'pixabay-test-secret' });
  assert.equal(result.pexelsConfigured, true);
  assert.equal(result.pixabayConfigured, true);
  const keyPath = path.join(studioRoot, '.cache', 'media_keys.json');
  const stat = fs.statSync(keyPath);
  if (process.platform !== 'win32') {
    assert.equal(stat.mode & 0o777, 0o600);
    assert.equal(fs.statSync(path.dirname(keyPath)).mode & 0o777, 0o700);
  }
  const parsed = JSON.parse(fs.readFileSync(keyPath, 'utf8'));
  assert.equal(parsed.pexelsKey, 'pexels-test-secret');
  assert.equal(parsed.pixabayKey, 'pixabay-test-secret');
  assert.equal(fs.readdirSync(path.dirname(keyPath)).some((name) => name.endsWith('.tmp')), false);
});
