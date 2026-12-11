'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const home = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-media-readiness-'));
const prefix = path.join(home, 'termux-prefix');
process.env.HOME = home;
process.env.PREFIX = prefix;

const {
  getMediaConfig,
  findExecutableYtDlpPath,
  parseYtDlpVersionOutput,
  ensureYtDlpReady,
  shouldEnsureYtDlpBeforeSearch,
} = require('../android/app/src/main/assets/studio-bridge');

test.after(() => {
  fs.rmSync(home, { recursive: true, force: true });
});

test('yt-dlp readiness checks the same canonical cache path used by media_fetcher', () => {
  const wrongLegacyPath = path.join(home, 'ContentStudio', '.cache', 'bin', 'yt-dlp');
  const canonicalPath = path.join(home, '.cache', 'bin', 'yt-dlp');
  fs.mkdirSync(path.dirname(wrongLegacyPath), { recursive: true });
  fs.mkdirSync(path.dirname(canonicalPath), { recursive: true });
  fs.writeFileSync(wrongLegacyPath, Buffer.alloc(12000));
  fs.chmodSync(wrongLegacyPath, 0o755);

  assert.equal(getMediaConfig().ytdlpReady, false);
  assert.equal(findExecutableYtDlpPath(), null);

  fs.writeFileSync(canonicalPath, Buffer.alloc(12000));
  fs.chmodSync(canonicalPath, 0o755);
  assert.equal(findExecutableYtDlpPath(), canonicalPath);
  assert.equal(getMediaConfig().ytdlpReady, true);
});

test('a Termux-prefix yt-dlp binary is not reported ready when the engine does not use it', () => {
  fs.rmSync(path.join(home, '.cache'), { recursive: true, force: true });
  const unusedFallback = path.join(prefix, 'bin', 'yt-dlp');
  fs.mkdirSync(path.dirname(unusedFallback), { recursive: true });
  fs.writeFileSync(unusedFallback, Buffer.alloc(12000));
  fs.chmodSync(unusedFallback, 0o755);

  assert.equal(findExecutableYtDlpPath(), null);
  assert.equal(getMediaConfig().ytdlpReady, false);
});


test('Bridge installs yt-dlp in a separate process before first media search or download', async () => {
  const canonical = path.join(home, '.cache', 'bin', 'yt-dlp');
  fs.rmSync(path.dirname(canonical), { recursive: true, force: true });
  let updateCalls = 0;
  const resolved = await ensureYtDlpReady(async () => {
    updateCalls += 1;
    fs.mkdirSync(path.dirname(canonical), { recursive: true });
    fs.writeFileSync(canonical, Buffer.alloc(12000));
    fs.chmodSync(canonical, 0o755);
  });
  assert.equal(updateCalls, 1);
  assert.equal(resolved, canonical);
});

test('Bridge does not re-run updater when a verified-size executable already exists', async () => {
  const canonical = path.join(home, '.cache', 'bin', 'yt-dlp');
  fs.mkdirSync(path.dirname(canonical), { recursive: true });
  fs.writeFileSync(canonical, Buffer.alloc(12000));
  fs.chmodSync(canonical, 0o755);
  let updateCalls = 0;
  const resolved = await ensureYtDlpReady(async () => { updateCalls += 1; });
  assert.equal(updateCalls, 0);
  assert.equal(resolved, canonical);
});

test('Bridge fails closed when updater returns without an executable yt-dlp binary', async () => {
  fs.rmSync(path.join(home, '.cache'), { recursive: true, force: true });
  await assert.rejects(
    ensureYtDlpReady(async () => {}),
    /belum tersedia setelah proses pembaruan/,
  );
});

test('Bridge updater version verification accepts only a single valid yt-dlp version', () => {
  assert.equal(parseYtDlpVersionOutput('2026.12.08\n'), '2026.12.08');
  assert.throws(() => parseYtDlpVersionOutput(''), /versi yang valid/);
  assert.throws(() => parseYtDlpVersionOutput('yt-dlp 2026.12.08'), /versi yang valid/);
  assert.throws(() => parseYtDlpVersionOutput('2026.12.08 extra'), /versi yang valid/);
});

test('auto video search does not require yt-dlp before alternative providers are tried', () => {
  assert.equal(shouldEnsureYtDlpBeforeSearch('video', 'auto'), false);
  assert.equal(shouldEnsureYtDlpBeforeSearch('video', 'wikimedia'), false);
  assert.equal(shouldEnsureYtDlpBeforeSearch('video', 'pexels'), false);
  assert.equal(shouldEnsureYtDlpBeforeSearch('photo', 'ytdlp'), false);
  assert.equal(shouldEnsureYtDlpBeforeSearch('video', 'ytdlp'), true);
});
