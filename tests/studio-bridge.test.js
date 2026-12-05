'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { Readable } = require('node:stream');

// Give the bridge an isolated HOME so tests never touch real user data.
const testHome = fs.mkdtempSync(path.join(os.tmpdir(), 'contentstudio-bridge-test-'));
process.env.HOME = testHome;
process.env.PORT = '0';

const bridge = require('../android/app/src/main/assets/studio-bridge.js');

test('global memory uses the ContentStudio cache directory and persists', () => {
  const item = {
    id: 'mem_test_global',
    note: 'Catatan global',
    category: 'decision',
    createdAt: '2026-12-05T00:00:00.000Z',
  };

  bridge.writeMemory('', [item]);

  assert.equal(
    bridge.getMemoryFilePath(''),
    path.join(testHome, 'ContentStudio', '.cache', 'user_preferences.json'),
  );
  assert.deepEqual(bridge.readMemory(''), [item]);
  bridge.writeMemory('', []);
});

test('project memory stays isolated from global memory', () => {
  const projectItem = {
    id: 'mem_test_project',
    note: 'Catatan proyek',
    category: 'fact',
    createdAt: '2026-12-05T00:00:00.000Z',
  };

  bridge.writeMemory('project-alpha', [projectItem]);

  assert.deepEqual(bridge.readMemory('project-alpha'), [projectItem]);
  assert.deepEqual(bridge.readMemory(''), []);
});

test('JSON request parser preserves UTF-8 split across chunks', async () => {
  const expected = { note: 'Harimau sumatera 🐅 — hutan hujan' };
  const bytes = Buffer.from(JSON.stringify(expected), 'utf8');
  const chunks = Array.from(bytes, (byte) => Buffer.from([byte]));

  const parsed = await bridge.readJsonBody(Readable.from(chunks));

  assert.deepEqual(parsed, expected);
});

test('JSON request parser treats an empty body as an empty object', async () => {
  const parsed = await bridge.readJsonBody(Readable.from([]));
  assert.deepEqual(parsed, {});
});

test('JSON request parser rejects malformed JSON', async () => {
  await assert.rejects(
    bridge.readJsonBody(Readable.from([Buffer.from('{invalid json}') ])),
    SyntaxError,
  );
});

test('JSON request parser rejects payloads over 2 MiB', async () => {
  const oversized = Buffer.alloc((2 * 1024 * 1024) + 1, 0x20);

  await assert.rejects(
    bridge.readJsonBody(Readable.from([oversized])),
    /Body terlalu besar/,
  );
});

test.after(() => {
  fs.rmSync(testHome, { recursive: true, force: true });
});
