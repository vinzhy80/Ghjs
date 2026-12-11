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

test('Termux bin fallback is accepted only when yt-dlp is an executable regular file', () => {
  // Start clean so the canonical cache from the preceding test cannot win lookup.
  fs.rmSync(path.join(home, '.cache'), { recursive: true, force: true });
  const fallback = path.join(prefix, 'bin', 'yt-dlp');
  fs.mkdirSync(path.dirname(fallback), { recursive: true });
  fs.writeFileSync(fallback, Buffer.alloc(12000));
  fs.chmodSync(fallback, 0o755);

  assert.equal(findExecutableYtDlpPath(), fallback);
  fs.chmodSync(fallback, 0o644);
  assert.equal(findExecutableYtDlpPath(), null);
});

test('Bridge updater version verification accepts only a single valid yt-dlp version', () => {
  assert.equal(parseYtDlpVersionOutput('2026.12.08\n'), '2026.12.08');
  assert.throws(() => parseYtDlpVersionOutput(''), /versi yang valid/);
  assert.throws(() => parseYtDlpVersionOutput('yt-dlp 2026.12.08'), /versi yang valid/);
  assert.throws(() => parseYtDlpVersionOutput('2026.12.08 extra'), /versi yang valid/);
});
