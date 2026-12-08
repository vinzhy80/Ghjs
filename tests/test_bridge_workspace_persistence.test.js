'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const home = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-bridge-test-'));
process.env.HOME = home;
process.env.PORT = '0';
const bridge = require('../android/app/src/main/assets/studio-bridge.js');
const workspaces = path.join(home, 'ContentStudio', 'workspaces');

function makeWorkspace(name = 'sample') {
  const dir = path.join(workspaces, name);
  fs.mkdirSync(dir, { recursive: true });
  return { dir, file: path.join(dir, 'project.json') };
}

test.after(() => {
  fs.rmSync(home, { recursive: true, force: true });
});

test('new workspace receives default project metadata', () => {
  const { file } = makeWorkspace();
  const project = bridge.readWorkspaceProject('sample');
  assert.equal(project.name, 'sample');
  assert.deepEqual(project.scenes, []);
  assert.equal(JSON.parse(fs.readFileSync(file, 'utf8')).name, 'sample');
});

test('malformed existing project metadata fails closed', () => {
  const { file } = makeWorkspace('malformed');
  fs.writeFileSync(file, '{"scenes":[', 'utf8');
  assert.throws(() => bridge.readWorkspaceProject('malformed'), /metadata rusak/);
  assert.equal(fs.readFileSync(file, 'utf8'), '{"scenes":[');
});

test('non-object project JSON is rejected', () => {
  const { file } = makeWorkspace('array');
  fs.writeFileSync(file, '[]', 'utf8');
  assert.throws(() => bridge.readWorkspaceProject('array'), /harus object JSON/);
});

test('writes refuse to overwrite malformed metadata', () => {
  const { file } = makeWorkspace('protected');
  const original = '{"title":"preserve this",';
  fs.writeFileSync(file, original, 'utf8');
  assert.throws(() => bridge.writeWorkspaceProject('protected', { scenes: [] }), /metadata rusak/);
  assert.equal(fs.readFileSync(file, 'utf8'), original);
});

test('atomic rename failure preserves prior metadata and removes temporary file', () => {
  const { file } = makeWorkspace('atomic');
  const original = JSON.stringify({ name: 'atomic', scenes: [{ title: 'keep' }] });
  fs.writeFileSync(file, original, 'utf8');
  const rename = fs.renameSync;
  try {
    fs.renameSync = () => { throw new Error('simulated rename failure'); };
    assert.throws(
      () => bridge.writeWorkspaceProject('atomic', { scenes: [{ title: 'replace' }] }),
      /secara atomik/
    );
  } finally {
    fs.renameSync = rename;
  }
  assert.equal(fs.readFileSync(file, 'utf8'), original);
  assert.deepEqual(fs.readdirSync(path.dirname(file)), ['project.json']);
});

test('workspace listing surfaces metadata errors instead of fabricating an empty project', () => {
  const { file } = makeWorkspace('listed-corrupt');
  fs.writeFileSync(file, '{broken', 'utf8');
  const entry = bridge.listWorkspaces().find((item) => item.name === 'listed-corrupt');
  assert.ok(entry);
  assert.equal(entry.project, null);
  assert.match(entry.project_error, /metadata rusak/);
});
