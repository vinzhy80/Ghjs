'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { Writable } = require('node:stream');
const { openContainedMediaFile, unlinkContainedMediaFile } = require('../android/app/src/main/assets/media-path');

const home = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-media-test-'));
process.env.HOME = home;
const contentRoot = path.join(home, 'ContentStudio');
fs.mkdirSync(contentRoot, { recursive: true });

const {
  resolveSafeMediaPath,
  resolveDeletableMediaPath,
  handleMediaStream,
  buildGalleryTree,
  handleMediaIndexSafely,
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

test('rejects symlinks even when their canonical target is inside ContentStudio', () => {
  const target = path.join(contentRoot, 'library', 'video', 'source.mp4');
  const link = path.join(contentRoot, 'workspaces', 'demo', 'output', 'linked-internal.mp4');
  fs.mkdirSync(path.dirname(target), { recursive: true });
  fs.mkdirSync(path.dirname(link), { recursive: true });
  fs.writeFileSync(target, 'video');
  fs.symlinkSync(target, link);
  assert.equal(resolveSafeMediaPath('workspaces/demo/output/linked-internal.mp4'), null);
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


test('opened media descriptor remains pinned when the pathname is replaced', () => {
  const dir = path.join(contentRoot, 'workspaces', 'pin-test');
  const file = path.join(dir, 'source.mp4');
  const moved = path.join(dir, 'opened-inode.mp4');
  const outside = path.join(home, 'outside.mp4');
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(file, 'trusted-media');
  fs.writeFileSync(outside, 'private-outside');
  const opened = openContainedMediaFile('workspaces/pin-test/source.mp4', [contentRoot]);
  assert.ok(opened);
  try {
    fs.renameSync(file, moved);
    fs.symlinkSync(outside, file);
    assert.equal(fs.readFileSync(opened.fd, 'utf8'), 'trusted-media');
    assert.equal(opened.stat.isFile(), true);
    assert.equal(fs.readFileSync(outside, 'utf8'), 'private-outside');
  } finally {
    fs.closeSync(opened.fd);
  }
});

test('descriptor-relative deletion rejects a swapped symlink parent', () => {
  const parent = path.join(contentRoot, 'workspaces', 'swap-parent');
  const moved = path.join(contentRoot, 'workspaces', 'swap-parent-moved');
  const outside = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-delete-outside-'));
  fs.mkdirSync(parent, { recursive: true });
  fs.writeFileSync(path.join(parent, 'target.mp4'), 'inside');
  fs.writeFileSync(path.join(outside, 'target.mp4'), 'outside');
  fs.renameSync(parent, moved);
  fs.symlinkSync(outside, parent, 'dir');
  assert.equal(unlinkContainedMediaFile('workspaces/swap-parent/target.mp4', contentRoot, ['workspaces']), false);
  assert.equal(fs.readFileSync(path.join(outside, 'target.mp4'), 'utf8'), 'outside');
  assert.equal(fs.readFileSync(path.join(moved, 'target.mp4'), 'utf8'), 'inside');
  fs.rmSync(outside, { recursive: true, force: true });
});

test('descriptor-relative deletion removes only the file under its pinned parent', () => {
  const dir = path.join(contentRoot, 'workspaces', 'safe-delete');
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, 'target.mp4'), 'video');
  assert.equal(unlinkContainedMediaFile('workspaces/safe-delete/target.mp4', contentRoot, ['workspaces']), true);
  assert.equal(fs.existsSync(path.join(dir, 'target.mp4')), false);
});


test('descriptor-relative deletion remains anchored if the parent is swapped after open', () => {
  const parent = path.join(contentRoot, 'workspaces', 'race-parent');
  const moved = path.join(contentRoot, 'workspaces', 'race-parent-pinned');
  const outside = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-race-outside-'));
  fs.mkdirSync(parent, { recursive: true });
  fs.writeFileSync(path.join(parent, 'target.mp4'), 'inside-pinned-parent');
  fs.writeFileSync(path.join(outside, 'target.mp4'), 'outside-must-survive');
  let swapped = false;
  const raceFs = new Proxy(fs, {
    get(target, property) {
      if (property === 'lstatSync') {
        return (filePath, ...args) => {
          if (!swapped && String(filePath).startsWith('/proc/self/fd/')) {
            fs.renameSync(parent, moved);
            fs.symlinkSync(outside, parent, 'dir');
            swapped = true;
          }
          return fs.lstatSync(filePath, ...args);
        };
      }
      const value = Reflect.get(target, property, target);
      return typeof value === 'function' ? value.bind(target) : value;
    },
  });
  assert.equal(
    unlinkContainedMediaFile('workspaces/race-parent/target.mp4', contentRoot, ['workspaces'], raceFs),
    true,
  );
  assert.equal(swapped, true);
  assert.equal(fs.existsSync(path.join(moved, 'target.mp4')), false);
  assert.equal(fs.readFileSync(path.join(outside, 'target.mp4'), 'utf8'), 'outside-must-survive');
  fs.rmSync(outside, { recursive: true, force: true });
});


test('media streaming reads the pinned descriptor after pathname replacement and honors byte ranges', async () => {
  const directory = path.join(contentRoot, 'workspaces', 'stream-race');
  const file = path.join(directory, 'video.mp4');
  const moved = path.join(directory, 'pinned-original.mp4');
  const outside = path.join(home, 'outside-video.mp4');
  fs.mkdirSync(directory, { recursive: true });
  fs.writeFileSync(file, 'TRUSTED_MEDIA_BYTES');
  fs.writeFileSync(outside, 'PRIVATE_OUTSIDE_BYTES');

  const chunks = [];
  const response = new Writable({
    write(chunk, encoding, callback) {
      chunks.push(Buffer.from(chunk));
      callback();
    },
  });
  response.statusCode = 200;
  response.headersSent = false;
  response.headers = {};
  response.setHeader = (name, value) => { response.headers[name.toLowerCase()] = value; };

  const originalCreateReadStream = fs.createReadStream;
  let swapped = false;
  fs.createReadStream = function (streamPath, options) {
    assert.equal(streamPath, null, 'stream must consume the already-open descriptor');
    if (!swapped) {
      fs.renameSync(file, moved);
      fs.symlinkSync(outside, file);
      swapped = true;
    }
    return originalCreateReadStream.call(fs, streamPath, options);
  };

  try {
    handleMediaStream(
      { headers: { range: 'bytes=1-5' } },
      response,
      new URL('http://127.0.0.1/api/media?path=workspaces%2Fstream-race%2Fvideo.mp4'),
    );
    await new Promise((resolve, reject) => {
      response.once('finish', resolve);
      response.once('error', reject);
    });
  } finally {
    fs.createReadStream = originalCreateReadStream;
  }

  assert.equal(swapped, true);
  assert.equal(response.statusCode, 206);
  assert.equal(response.headers['content-range'], 'bytes 1-5/19');
  assert.equal(Buffer.concat(chunks).toString('utf8'), 'RUSTE');
  assert.equal(fs.readFileSync(outside, 'utf8'), 'PRIVATE_OUTSIDE_BYTES');
  fs.rmSync(path.join(directory, 'video.mp4'), { force: true });
});


test('Gallery scan fails closed on inaccessible workspace directories instead of returning empty media', () => {
  const workspaceRoot = path.join(contentRoot, 'workspaces');
  fs.mkdirSync(workspaceRoot, { recursive: true });
  const originalReadDir = fs.readdirSync;
  fs.readdirSync = function (directory, options) {
    if (path.resolve(String(directory)) === path.resolve(workspaceRoot)) {
      const error = new Error('permission denied during Gallery scan');
      error.code = 'EACCES';
      throw error;
    }
    return originalReadDir.call(fs, directory, options);
  };
  try {
    assert.throws(() => buildGalleryTree(), /Gallery scan failed.*permission denied/);
  } finally {
    fs.readdirSync = originalReadDir;
  }
});

test('Gallery scan tolerates a genuinely missing optional library media directory', () => {
  const tree = buildGalleryTree();
  assert.ok(Array.isArray(tree.projects));
  assert.ok(Array.isArray(tree.general));
});


test('Gallery index returns an explicit service error when scanning fails', () => {
  const workspaceRoot = path.join(contentRoot, 'workspaces');
  const originalReadDir = fs.readdirSync;
  fs.readdirSync = function (directory, options) {
    if (path.resolve(String(directory)) === path.resolve(workspaceRoot)) {
      const error = new Error('gallery storage is not readable');
      error.code = 'EACCES';
      throw error;
    }
    return originalReadDir.call(fs, directory, options);
  };
  const response = {
    statusCode: null,
    headers: null,
    body: null,
    writeHead(statusCode, headers) {
      this.statusCode = statusCode;
      this.headers = headers;
    },
    end(body) {
      this.body = body;
    },
  };
  try {
    handleMediaIndexSafely(
      { method: 'GET' },
      response,
      new URL('http://127.0.0.1/api/gallery/tree'),
    );
  } finally {
    fs.readdirSync = originalReadDir;
  }
  assert.equal(response.statusCode, 503);
  const body = JSON.parse(response.body);
  assert.equal(body.status, 'error');
  assert.equal(body.code, 'GALLERY_SCAN_FAILED');
});
