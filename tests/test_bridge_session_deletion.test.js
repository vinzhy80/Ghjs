'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const home = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-session-test-'));
process.env.HOME = home;
const {
  saveSession,
  terminateChatSession,
  deleteWorkspace,
} = require('../android/app/src/main/assets/studio-bridge');

test.after(() => {
  fs.rmSync(home, { recursive: true, force: true });
});

test('a terminated session cannot be recreated by a late process completion', () => {
  const id = 'ses_delete_race_test';
  const sessionsDir = path.join(home, '.contentstudio', 'sessions');
  const file = path.join(sessionsDir, id + '.json');
  const session = { id, workspace: 'demo', messages: [] };

  assert.equal(saveSession(session), true);
  assert.equal(fs.existsSync(file), true);

  assert.equal(terminateChatSession(id), true);
  fs.unlinkSync(file);
  assert.equal(fs.existsSync(path.join(sessionsDir, '.deleted', id)), true);

  session.messages.push({ role: 'assistant', content: 'late completion' });
  assert.equal(saveSession(session), false);
  assert.equal(fs.existsSync(file), false);

  // Simulate a Bridge process restart: a fresh module instance must still
  // respect the durable tombstone, not only its in-memory Set.
  const bridgePath = require.resolve('../android/app/src/main/assets/studio-bridge');
  delete require.cache[bridgePath];
  const restartedBridge = require('../android/app/src/main/assets/studio-bridge');
  assert.equal(restartedBridge.saveSession(session), false);
  assert.equal(fs.existsSync(file), false);
});

test('session deletion tombstones are isolated by session ID', () => {
  const first = { id: 'ses_deleted_one', messages: [] };
  const second = { id: 'ses_still_active', messages: [] };

  terminateChatSession(first.id);
  assert.equal(saveSession(first), false);
  assert.equal(saveSession(second), true);
  assert.equal(
    fs.existsSync(path.join(home, '.contentstudio', 'sessions', second.id + '.json')),
    true,
  );
});


test('workspace deletion stops linked sessions and clears active session state', () => {
  const workspace = 'delete_workspace_test';
  const id = 'ses_workspace_delete_test';
  const workspaceDir = path.join(home, 'ContentStudio', 'workspaces', workspace);
  const sessionsDir = path.join(home, '.contentstudio', 'sessions');
  const sessionFile = path.join(sessionsDir, id + '.json');
  const stateFile = path.join(home, '.contentstudio', 'state.json');

  fs.mkdirSync(workspaceDir, { recursive: true });
  fs.writeFileSync(sessionFile, JSON.stringify({
    id,
    workspace,
    messages: [{ role: 'user', content: 'hello' }],
  }));
  fs.writeFileSync(stateFile, JSON.stringify({
    active_session_id: id,
    active_workspace: workspace,
  }));

  deleteWorkspace(workspace);

  assert.equal(fs.existsSync(sessionFile), false);
  assert.equal(fs.existsSync(workspaceDir), false);
  assert.equal(fs.existsSync(path.join(sessionsDir, '.deleted', id)), true);
  const state = JSON.parse(fs.readFileSync(stateFile, 'utf8'));
  assert.equal(state.active_session_id, '');
  assert.equal(state.active_workspace, '');
});
