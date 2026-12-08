'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const home = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-render-delete-test-'));
process.env.HOME = home;
const { assertWorkspaceNotRendering } = require('../android/app/src/main/assets/studio-bridge');

test.after(() => {
  fs.rmSync(home, { recursive: true, force: true });
});

test('workspace deletion guard rejects an active render with conflict code', () => {
  const jobs = new Map([['demo', { status: 'running', progress: 42 }]]);
  assert.throws(
    () => assertWorkspaceNotRendering('demo', jobs),
    (error) => error.code === 'RENDER_IN_PROGRESS' && /sedang dirender/.test(error.message),
  );
});

test('workspace deletion guard allows completed, failed and absent render jobs', () => {
  for (const status of ['done', 'error', 'cancelled']) {
    assert.equal(assertWorkspaceNotRendering('demo', new Map([['demo', { status }]])), true);
  }
  assert.equal(assertWorkspaceNotRendering('demo', new Map()), true);
});

test('render start guard rejects a workspace while deletion is in progress', () => {
  const deleting = new Set(['demo']);
  assert.throws(
    () => assertWorkspaceNotRendering('demo', new Map(), deleting),
    (error) => error.code === 'WORKSPACE_DELETING' && /sedang dihapus/.test(error.message),
  );
});
