'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const home = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-render-delete-test-'));
process.env.HOME = home;
const bridge = require('../android/app/src/main/assets/studio-bridge');
const { assertWorkspaceNotRendering, createWorkspace, deleteWorkspace, trackChatProcess } = bridge;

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


test('workspace deletion lock blocks recreate/render until linked chat exits', async () => {
  const { EventEmitter } = require('node:events');
  const workspace = 'delete_lock_waits_for_chat';
  const sessionId = 'session_delete_lock_waits_for_chat';
  const workspaceDir = path.join(home, 'ContentStudio', 'workspaces', workspace);
  const sessionsDir = path.join(home, '.contentstudio', 'sessions');
  fs.mkdirSync(workspaceDir, { recursive: true });
  fs.writeFileSync(
    path.join(sessionsDir, sessionId + '.json'),
    JSON.stringify({ id: sessionId, workspace, messages: [] }),
  );

  const proc = new EventEmitter();
  proc.exitCode = null;
  proc.signalCode = null;
  proc.kill = () => {};
  assert.equal(trackChatProcess(sessionId, proc), true);

  let settled = false;
  const pending = deleteWorkspace(workspace).then((value) => {
    settled = true;
    return value;
  });
  await new Promise((resolve) => setImmediate(resolve));

  assert.equal(settled, false);
  assert.throws(
    () => assertWorkspaceNotRendering(workspace),
    (error) => error.code === 'WORKSPACE_DELETING',
  );
  assert.throws(
    () => createWorkspace(workspace),
    (error) => error.code === 'WORKSPACE_DELETING',
  );
  assert.equal(fs.existsSync(workspaceDir), true);

  proc.signalCode = 'SIGTERM';
  proc.emit('exit', null, 'SIGTERM');
  const result = await pending;
  assert.equal(result.deleted, workspace);
  assert.equal(fs.existsSync(workspaceDir), false);
  assert.doesNotThrow(() => assertWorkspaceNotRendering(workspace));
});
