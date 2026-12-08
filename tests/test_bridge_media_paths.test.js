'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const home = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-media-test-'));
process.env.HOME = home;
const contentRoot = path.join(home, 'ContentStudio');
fs.mkdirSync(contentRoot, { recursive: true });

const {
  resolveSafeMediaPath,
  resolveDeletableMediaPath,
} = require('../android/app/src/main/assets/studio-bridge');

test.after(() => {
  fs.rmSync(home, { recursive: true, force: true });
});

test('resolves a regular media file inside the ContentStudio root', () => {
  const media = path.join(contentRoot, 'workspaces', 'demo', 'output', 'final.mp4');
  fs.mkdirSync(path.dirname(media), { recursive: true });
  fs.writeFileSync(media, 'video');
  assert.equal(resolveSafeMediaPath('workspaces/demo/output/final.mp4'), media);
});

test('rejects traversal and malformed percent-encoding', () => {
  assert.equal(resolveSafeMediaPath('../outside.mp4'), null);
  assert.equal(resolveSafeMediaPath('%2e%2e%2foutside.mp4'), null);
  assert.equal(resolveSafeMediaPath('%E0%A4%A'), null);
});

test('rejects a media symlink that resolves outside ContentStudio', () => {
  const outside = path.join(home, 'private.mp4');
  const link = path.join(contentRoot, 'workspaces', 'demo', 'output', 'linked.mp4');
  fs.mkdirSync(path.dirname(link), { recursive: true });
  fs.writeFileSync(outside, 'private');
  fs.symlinkSync(outside, link);
  assert.equal(resolveSafeMediaPath('workspaces/demo/output/linked.mp4'), null);
});

test('rejects nested directory symlink escape', () => {
  const outsideDir = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-outside-'));
  const linkDir = path.join(contentRoot, 'workspaces', 'demo', 'assets');
  fs.mkdirSync(path.dirname(linkDir), { recursive: true });
  fs.writeFileSync(path.join(outsideDir, 'secret.mp4'), 'private');
  fs.symlinkSync(outsideDir, linkDir, 'dir');
  assert.equal(resolveSafeMediaPath('workspaces/demo/assets/secret.mp4'), null);
  fs.rmSync(outsideDir, { recursive: true, force: true });
});

test('allows a symlink whose canonical target remains inside ContentStudio', () => {
  const target = path.join(contentRoot, 'library', 'video', 'source.mp4');
  const link = path.join(contentRoot, 'workspaces', 'demo', 'output', 'linked.mp4');
  fs.mkdirSync(path.dirname(target), { recursive: true });
  fs.mkdirSync(path.dirname(link), { recursive: true });
  fs.writeFileSync(target, 'video');
  if (fs.existsSync(link)) fs.unlinkSync(link);
  fs.symlinkSync(target, link);
  assert.equal(resolveSafeMediaPath('workspaces/demo/output/linked.mp4'), target);
});

test('deletion resolver refuses symlinks and paths outside allowed media roots', () => {
  const target = path.join(contentRoot, 'library', 'video', 'source.mp4');
  const link = path.join(contentRoot, 'library', 'video', 'linked.mp4');
  fs.mkdirSync(path.dirname(target), { recursive: true });
  fs.writeFileSync(target, 'video');
  fs.symlinkSync(target, link);
  assert.equal(resolveDeletableMediaPath('library/video/source.mp4').full, target);
  assert.equal(resolveDeletableMediaPath('library/video/linked.mp4'), null);
  assert.equal(resolveDeletableMediaPath('../private.mp4'), null);
});
