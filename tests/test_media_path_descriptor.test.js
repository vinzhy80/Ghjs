'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {
  resolveSafeMediaPath,
  openContainedMediaFile,
  unlinkContainedMediaFile,
} = require('../android/app/src/main/assets/media-path');

const home = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-media-fd-'));
const contentRoot = path.join(home, 'ContentStudio');
fs.mkdirSync(path.join(contentRoot, 'workspaces'), { recursive: true });

test.after(() => fs.rmSync(home, { recursive: true, force: true }));

test('canonical media resolver accepts regular files and rejects traversal/encoding errors', () => {
  const file = path.join(contentRoot, 'workspaces', 'ok.mp4');
  fs.writeFileSync(file, 'video');
  assert.equal(resolveSafeMediaPath('workspaces/ok.mp4', [contentRoot, home]), file);
  assert.equal(resolveSafeMediaPath('../outside.mp4', [contentRoot, home]), null);
  assert.equal(resolveSafeMediaPath('%E0%A4%A', [contentRoot, home]), null);
  assert.equal(resolveSafeMediaPath('workspaces/%252e%252e/private.mp4', [contentRoot, home]), null);
});

test('canonical media resolver rejects direct, nested and internal symlink components', () => {
  const outside = path.join(home, 'private.mp4');
  const dir = path.join(contentRoot, 'workspaces', 'links');
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(outside, 'private');
  fs.symlinkSync(outside, path.join(dir, 'direct.mp4'));
  fs.symlinkSync(home, path.join(dir, 'nested'), 'dir');
  assert.equal(resolveSafeMediaPath('workspaces/links/direct.mp4', [contentRoot, home]), null);
  assert.equal(resolveSafeMediaPath('workspaces/links/nested/private.mp4', [contentRoot, home]), null);

  const internal = path.join(contentRoot, 'workspaces', 'internal-target.mp4');
  fs.writeFileSync(internal, 'video');
  fs.symlinkSync(internal, path.join(dir, 'internal.mp4'));
  assert.equal(resolveSafeMediaPath('workspaces/links/internal.mp4', [contentRoot, home]), null);
});

test('opened media descriptor remains pinned when the pathname is replaced', () => {
  const dir = path.join(contentRoot, 'workspaces', 'pin-test');
  const file = path.join(dir, 'source.mp4');
  const moved = path.join(dir, 'opened-inode.mp4');
  const outside = path.join(home, 'outside.mp4');
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(file, 'trusted-media');
  fs.writeFileSync(outside, 'private-outside');

  const opened = openContainedMediaFile('workspaces/pin-test/source.mp4', [contentRoot, home]);
  assert.ok(opened);
  try {
    fs.renameSync(file, moved);
    fs.symlinkSync(outside, file);
    assert.equal(fs.readFileSync(opened.fd, 'utf8'), 'trusted-media');
    assert.equal(opened.stat.size, Buffer.byteLength('trusted-media'));
  } finally {
    fs.closeSync(opened.fd);
  }
});

test('descriptor-relative deletion removes a regular file and refuses final symlinks', () => {
  const dir = path.join(contentRoot, 'workspaces', 'delete-test');
  fs.mkdirSync(dir, { recursive: true });
  const target = path.join(dir, 'target.mp4');
  const link = path.join(dir, 'link.mp4');
  fs.writeFileSync(target, 'video');
  fs.symlinkSync(target, link);

  assert.equal(unlinkContainedMediaFile('workspaces/delete-test/link.mp4', contentRoot, ['workspaces']), false);
  assert.equal(fs.existsSync(target), true);
  assert.equal(unlinkContainedMediaFile('workspaces/delete-test/target.mp4', contentRoot, ['workspaces']), true);
  assert.equal(fs.existsSync(target), false);
});

test('descriptor-relative deletion refuses a symlinked parent without touching outside files', () => {
  const outsideDir = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-outside-'));
  const workspaceDir = path.join(contentRoot, 'workspaces', 'delete-parent');
  fs.mkdirSync(workspaceDir, { recursive: true });
  fs.writeFileSync(path.join(outsideDir, 'secret.mp4'), 'private');
  fs.symlinkSync(outsideDir, path.join(workspaceDir, 'linked'), 'dir');

  assert.equal(unlinkContainedMediaFile('workspaces/delete-parent/linked/secret.mp4', contentRoot, ['workspaces']), false);
  assert.equal(fs.readFileSync(path.join(outsideDir, 'secret.mp4'), 'utf8'), 'private');
});
