'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const tempHome = fs.mkdtempSync(path.join(os.tmpdir(), 'contentstudio-project-integrity-'));
process.env.HOME = tempHome;
process.env.CONTENT_STUDIO_BRIDGE_TOKEN = 'phase1-project-test-token';
const bridge = require('../android/app/src/main/assets/studio-bridge.js');

const workspaceRoot = path.join(tempHome, 'ContentStudio', 'workspaces');

test('workspace creation rejects duplicate names without overwriting project data', () => {
  const existing = path.join(workspaceRoot, 'existing-project');
  fs.mkdirSync(existing, { recursive: true });
  const projectPath = path.join(existing, 'project.json');
  const original = JSON.stringify({ name: 'existing-project', scenes: [{ id: 'keep-me' }] });
  fs.writeFileSync(projectPath, original);
  assert.throws(() => bridge.createWorkspace('existing-project'), /sudah ada/);
  assert.equal(fs.readFileSync(projectPath, 'utf8'), original);
});

test('corrupt project JSON is preserved and read fails explicitly', () => {
  const broken = path.join(workspaceRoot, 'broken-project');
  fs.mkdirSync(broken, { recursive: true });
  const projectPath = path.join(broken, 'project.json');
  const original = '{invalid-json';
  fs.writeFileSync(projectPath, original);
  assert.throws(() => bridge.readWorkspaceProject('broken-project'), /rusak atau tidak valid/);
  assert.equal(fs.readFileSync(projectPath, 'utf8'), original);
});

test('workspace resolver rejects symlinked workspace roots', () => {
  const outside = path.join(tempHome, 'outside-workspace');
  fs.mkdirSync(outside, { recursive: true });
  fs.symlinkSync(outside, path.join(workspaceRoot, 'linked-project'), 'dir');
  assert.throws(() => bridge.resolveWorkspaceRoot('linked-project'), /symlink/);
});

test('new project metadata is atomically created and project updates preserve existing scenes', () => {
  const created = bridge.createWorkspace('fresh-project');
  assert.equal(created.name, 'fresh-project');
  const projectPath = path.join(workspaceRoot, 'fresh-project', 'project.json');
  assert.ok(fs.existsSync(projectPath));
  const first = bridge.readWorkspaceProject('fresh-project');
  first.scenes = [{ id: 'scene-1', title: 'Forest' }];
  bridge.writeWorkspaceProject('fresh-project', first);
  const updated = bridge.readWorkspaceProject('fresh-project');
  assert.equal(updated.scenes[0].id, 'scene-1');
  assert.equal(fs.readdirSync(path.dirname(projectPath)).some((name) => name.endsWith('.part')), false);
});
