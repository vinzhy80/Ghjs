'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const home = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-catalog-memory-'));
process.env.HOME = home;

const bridge = require('../android/app/src/main/assets/studio-bridge');

const contentStudioDir = path.join(home, 'ContentStudio');
const channelsFile = path.join(contentStudioDir, 'channels.json');
const patternsFile = path.join(contentStudioDir, 'patterns.json');
const globalMemoryFile = path.join(contentStudioDir, '.cache', 'user_preferences.json');
const workspaceDir = path.join(contentStudioDir, 'workspaces', 'memory-test');
const projectMemoryFile = path.join(workspaceDir, 'memory.json');

function resetFile(filePath) {
  fs.rmSync(filePath, { force: true });
  fs.rmSync(path.dirname(filePath), { recursive: true, force: true });
}

function withRenameFailure(targetPath, callback, code = 'ENOSPC') {
  const originalRename = fs.renameSync;
  fs.renameSync = function (source, destination) {
    if (path.resolve(String(destination)) === path.resolve(targetPath)) {
      const error = new Error('simulated storage failure');
      error.code = code;
      throw error;
    }
    return originalRename.call(fs, source, destination);
  };
  try {
    return callback();
  } finally {
    fs.renameSync = originalRename;
  }
}

test.beforeEach(() => {
  fs.rmSync(contentStudioDir, { recursive: true, force: true });
  fs.mkdirSync(workspaceDir, { recursive: true });
});

test.after(() => {
  fs.rmSync(home, { recursive: true, force: true });
});

test('missing channel catalog is a valid empty state, but corrupt catalog is preserved and rejected', () => {
  assert.deepEqual(bridge.readChannels(), []);
  const original = '[{"id":';
  fs.writeFileSync(channelsFile, original);
  assert.throws(
    () => bridge.readChannels(),
    (error) => error.code === 'PERSISTENCE_READ_FAILED',
  );
  assert.equal(fs.readFileSync(channelsFile, 'utf8'), original);
});

test('channel writer preserves the last good catalog when atomic replacement fails', () => {
  const original = [{ id: 'existing', name: 'Keep this channel' }];
  bridge.writeChannels(original);
  const originalBytes = fs.readFileSync(channelsFile, 'utf8');

  assert.throws(
    () => withRenameFailure(channelsFile, () => bridge.createChannel({ name: 'New channel' })),
    (error) => error.code === 'PERSISTENCE_WRITE_FAILED',
  );

  assert.equal(fs.readFileSync(channelsFile, 'utf8'), originalBytes);
  assert.deepEqual(fs.readdirSync(contentStudioDir).sort(), ['channels.json', 'workspaces']);
});

test('channel reader rejects symlinked persistent catalogs', () => {
  const outside = path.join(home, 'outside-channels.json');
  fs.writeFileSync(outside, '[]');
  fs.symlinkSync(outside, channelsFile);
  assert.throws(
    () => bridge.readChannels(),
    (error) => error.code === 'PERSISTENCE_READ_FAILED',
  );
  assert.equal(fs.readFileSync(outside, 'utf8'), '[]');
});

test('missing pattern catalog is initialized atomically, but corrupt data is not replaced by defaults', () => {
  const defaults = bridge.readPatterns();
  assert.ok(defaults.length > 0);
  assert.ok(fs.statSync(patternsFile).size > 0);

  const original = '{broken-pattern-json';
  fs.writeFileSync(patternsFile, original);
  assert.throws(
    () => bridge.readPatterns(),
    (error) => error.code === 'PERSISTENCE_READ_FAILED',
  );
  assert.equal(fs.readFileSync(patternsFile, 'utf8'), original);
});

test('pattern creation fails explicitly and preserves prior patterns when storage is full', () => {
  const original = [{ id: 'keep', name: 'Keep pattern', beats: [] }];
  bridge.writePatterns(original);
  const originalBytes = fs.readFileSync(patternsFile, 'utf8');

  assert.throws(
    () => withRenameFailure(patternsFile, () => bridge.createPattern({ name: 'New pattern' })),
    (error) => error.code === 'PERSISTENCE_WRITE_FAILED',
  );
  assert.equal(fs.readFileSync(patternsFile, 'utf8'), originalBytes);
  assert.deepEqual(fs.readdirSync(contentStudioDir).sort(), ['patterns.json', 'workspaces']);
});

test('memory readers distinguish absent files from corrupt or malformed memory data', () => {
  assert.deepEqual(bridge.readMemory(''), []);
  const malformed = '[{"id":"keep"},null]';
  fs.mkdirSync(path.dirname(globalMemoryFile), { recursive: true });
  fs.writeFileSync(globalMemoryFile, malformed);

  assert.throws(
    () => bridge.readMemory(''),
    (error) => error.code === 'PERSISTENCE_READ_FAILED',
  );
  assert.equal(fs.readFileSync(globalMemoryFile, 'utf8'), malformed);
});

test('memory writer reports storage failure and preserves previous entries', () => {
  const original = [{ id: 'keep', note: 'Do not erase' }];
  bridge.writeMemory('', original);
  const originalBytes = fs.readFileSync(globalMemoryFile, 'utf8');

  assert.throws(
    () => withRenameFailure(globalMemoryFile, () => bridge.writeMemory('', [])),
    (error) => error.code === 'PERSISTENCE_WRITE_FAILED',
  );
  assert.equal(fs.readFileSync(globalMemoryFile, 'utf8'), originalBytes);
  assert.deepEqual(fs.readdirSync(path.dirname(globalMemoryFile)), ['user_preferences.json']);
});

test('project memory write failure does not replace existing project memory', () => {
  const original = [{ id: 'keep-project-entry', note: 'Keep project memory' }];
  bridge.writeMemory('memory-test', original);
  const originalBytes = fs.readFileSync(projectMemoryFile, 'utf8');

  assert.throws(
    () => withRenameFailure(projectMemoryFile, () => bridge.writeMemory('memory-test', [])),
    (error) => error.code === 'PERSISTENCE_WRITE_FAILED',
  );
  assert.equal(fs.readFileSync(projectMemoryFile, 'utf8'), originalBytes);
});
