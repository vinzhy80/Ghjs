'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { resolveSafeMediaPath } = require('../android/app/src/main/assets/media-path');

function fixture(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-media-'));
  const outside = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-outside-'));
  t.after(() => {
    fs.rmSync(root, { recursive: true, force: true });
    fs.rmSync(outside, { recursive: true, force: true });
  });
  return { root, outside };
}

test('resolves regular files only within an allowed canonical root', (t) => {
  const { root } = fixture(t);
  fs.mkdirSync(path.join(root, 'exports'));
  fs.writeFileSync(path.join(root, 'exports', 'final.mp4'), 'video');
  assert.equal(
    resolveSafeMediaPath('exports/final.mp4', [root]),
    fs.realpathSync(path.join(root, 'exports', 'final.mp4'))
  );
});

test('rejects a symlink that escapes an allowed root', (t) => {
  const { root, outside } = fixture(t);
  const secret = path.join(outside, 'private.txt');
  fs.writeFileSync(secret, 'not for gallery');
  fs.symlinkSync(secret, path.join(root, 'leak.txt'));
  assert.equal(resolveSafeMediaPath('leak.txt', [root]), null);
});

test('rejects a nested directory symlink that escapes an allowed root', (t) => {
  const { root, outside } = fixture(t);
  fs.writeFileSync(path.join(outside, 'private.mp4'), 'not for gallery');
  fs.symlinkSync(outside, path.join(root, 'linked'));
  assert.equal(resolveSafeMediaPath('linked/private.mp4', [root]), null);
});

test('allows symlinks whose canonical target remains inside the allowed root', (t) => {
  const { root } = fixture(t);
  fs.mkdirSync(path.join(root, 'real'));
  fs.writeFileSync(path.join(root, 'real', 'clip.mp4'), 'video');
  fs.symlinkSync(path.join(root, 'real'), path.join(root, 'alias'));
  assert.equal(
    resolveSafeMediaPath('alias/clip.mp4', [root]),
    fs.realpathSync(path.join(root, 'real', 'clip.mp4'))
  );
});

test('rejects traversal, malformed encoding, missing files, directories, and dangling links', (t) => {
  const { root, outside } = fixture(t);
  fs.mkdirSync(path.join(root, 'folder'));
  fs.symlinkSync(path.join(outside, 'missing'), path.join(root, 'dangling'));
  assert.equal(resolveSafeMediaPath('../outside.txt', [root]), null);
  assert.equal(resolveSafeMediaPath('%E0%A4%A', [root]), null);
  assert.equal(resolveSafeMediaPath('missing.mp4', [root]), null);
  assert.equal(resolveSafeMediaPath('folder', [root]), null);
  assert.equal(resolveSafeMediaPath('dangling', [root]), null);
});
