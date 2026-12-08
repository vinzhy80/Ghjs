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
  appendSessionMessage,
  handleHubChat,
  terminateChatSession,
  trackChatProcess,
  killChatProc,
  deleteWorkspace,
} = require('../android/app/src/main/assets/studio-bridge');

test.after(() => {
  fs.rmSync(home, { recursive: true, force: true });
});

test('a terminated session cannot be recreated by a late process completion', async () => {
  const id = 'ses_delete_race_test';
  const sessionsDir = path.join(home, '.contentstudio', 'sessions');
  const file = path.join(sessionsDir, id + '.json');
  const session = { id, workspace: 'demo', messages: [] };

  assert.equal(saveSession(session), true);
  assert.equal(fs.existsSync(file), true);

  assert.equal(await terminateChatSession(id), true);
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

test('session deletion tombstones are isolated by session ID', async () => {
  const first = { id: 'ses_deleted_one', messages: [] };
  const second = { id: 'ses_still_active', messages: [] };

  await terminateChatSession(first.id);
  assert.equal(saveSession(first), false);
  assert.equal(saveSession(second), true);
  assert.equal(
    fs.existsSync(path.join(home, '.contentstudio', 'sessions', second.id + '.json')),
    true,
  );
});


test('workspace deletion stops linked sessions and clears active session state', async () => {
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

  await deleteWorkspace(workspace);

  assert.equal(fs.existsSync(sessionFile), false);
  assert.equal(fs.existsSync(workspaceDir), false);
  assert.equal(fs.existsSync(path.join(sessionsDir, '.deleted', id)), true);
  const state = JSON.parse(fs.readFileSync(stateFile, 'utf8'));
  assert.equal(state.active_session_id, '');
  assert.equal(state.active_workspace, '');
});


test('session deletion waits for active child process exit', async () => {
  const { EventEmitter } = require('node:events');
  const id = 'ses_wait_for_child_exit';
  const proc = new EventEmitter(); proc.exitCode = null; proc.signalCode = null;
  const signals = []; proc.kill = (name) => signals.push(name);
  assert.equal(trackChatProcess(id, proc), true);
  let settled = false;
  const pending = terminateChatSession(id).then((value) => { settled = true; return value; });
  await new Promise((resolve) => setImmediate(resolve));
  assert.deepEqual(signals, ['SIGTERM']); assert.equal(settled, false);
  proc.signalCode = 'SIGTERM'; proc.emit('exit', null, 'SIGTERM');
  assert.equal(await pending, true); assert.equal(settled, true);
});
test('workspace files remain until linked child process exits', async () => {
  const { EventEmitter } = require('node:events');
  const workspace = 'wait_child_before_workspace_delete', id = 'ses_workspace_child_wait';
  const dir = path.join(home, 'ContentStudio', 'workspaces', workspace);
  const sessionsDir = path.join(home, '.contentstudio', 'sessions');
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, 'writer.txt'), 'active writer');
  fs.writeFileSync(path.join(sessionsDir, id + '.json'), JSON.stringify({ id, workspace, messages: [] }));
  const proc = new EventEmitter(); proc.exitCode = null; proc.signalCode = null; proc.kill = () => {};
  trackChatProcess(id, proc);
  let settled = false;
  const pending = deleteWorkspace(workspace).then((value) => { settled = true; return value; });
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(settled, false); assert.equal(fs.existsSync(path.join(dir, 'writer.txt')), true);
  proc.signalCode = 'SIGTERM'; proc.emit('exit', null, 'SIGTERM');
  const result = await pending;
  assert.equal(result.deleted, workspace); assert.equal(fs.existsSync(dir), false);
});



test('chat termination waits for detached process-group descendants', async (t) => {
  if (process.platform === 'win32') return t.skip('POSIX process groups are required');
  const { spawn } = require('node:child_process');
  const script = [
    "const { spawn } = require('node:child_process');",
    "const child = spawn(process.execPath, ['-e', \"process.on('SIGTERM', () => {}); process.send('ready'); setInterval(() => {}, 1000);\"], { stdio: ['ignore', 'ignore', 'ignore', 'ipc'] });",
    "child.on('message', () => { process.stdout.write('ready'); setInterval(() => {}, 1000); });",
  ].join('');
  const proc = spawn(process.execPath, ['-e', script], { detached: true, stdio: ['ignore', 'pipe', 'ignore'] });
  await new Promise((resolve, reject) => {
    proc.once('error', reject);
    proc.stdout.once('data', resolve);
  });
  const started = Date.now();
  await killChatProc(proc);
  assert.ok(Date.now() - started >= 1300, 'must wait for SIGKILL escalation while descendant ignores SIGTERM');
  assert.throws(() => process.kill(-proc.pid, 0), (error) => error && error.code === 'ESRCH');
});


test('session history save uses atomic replacement and preserves the prior file on rename failure', () => {
  const id = 'ses_atomic_replace_test';
  const sessionsDir = path.join(home, '.contentstudio', 'sessions');
  const file = path.join(sessionsDir, id + '.json');
  const oldRecord = { id, messages: [{ role: 'assistant', content: 'last good' }] };
  fs.writeFileSync(file, JSON.stringify(oldRecord));
  const nextRecord = { id, messages: [{ role: 'assistant', content: 'new content' }] };
  const originalRename = fs.renameSync;
  fs.renameSync = function (source, destination) {
    if (destination === file) {
      const error = new Error('simulated atomic replace failure');
      error.code = 'EIO';
      throw error;
    }
    return originalRename.call(fs, source, destination);
  };
  try {
    assert.throws(() => saveSession(nextRecord), /simulated atomic replace failure/);
  } finally {
    fs.renameSync = originalRename;
  }
  assert.deepEqual(JSON.parse(fs.readFileSync(file, 'utf8')), oldRecord);
  assert.deepEqual(fs.readdirSync(sessionsDir).filter(name => name.includes(id)), [id + '.json']);
});

test('failed session history persistence rolls back the in-memory message and reports a typed error', () => {
  const session = {
    id: 'ses_atomic_write_failure_test',
    title: 'Sesi Baru',
    messages: [],
    updated_at: 10,
  };
  const originalWrite = fs.writeFileSync;
  fs.writeFileSync = function (target, ...args) {
    if (typeof target === 'number') {
      const error = new Error('simulated disk full');
      error.code = 'ENOSPC';
      throw error;
    }
    return originalWrite.call(fs, target, ...args);
  };
  try {
    assert.throws(
      () => appendSessionMessage(session, 'user', 'pesan tidak boleh dianggap tersimpan'),
      error => error.code === 'SESSION_PERSIST_FAILED',
    );
  } finally {
    fs.writeFileSync = originalWrite;
  }
  assert.deepEqual(session.messages, []);
  assert.equal(session.title, 'Sesi Baru');
  assert.equal(session.updated_at, 10);
  const sessionsDir = path.join(home, '.contentstudio', 'sessions');
  assert.equal(fs.readdirSync(sessionsDir).some(name => name.includes(session.id)), false);
});

test('successful session message append persists message and title atomically', () => {
  const session = {
    id: 'ses_atomic_append_test',
    title: 'Sesi Baru',
    messages: [],
    updated_at: 10,
  };
  appendSessionMessage(session, 'user', 'Halo Content Studio');
  const file = path.join(home, '.contentstudio', 'sessions', session.id + '.json');
  const saved = JSON.parse(fs.readFileSync(file, 'utf8'));
  assert.equal(saved.title, 'Halo Content Studio');
  assert.equal(saved.messages.length, 1);
  assert.equal(saved.messages[0].content, 'Halo Content Studio');
  assert.equal(fs.readdirSync(path.dirname(file)).some(name => name.includes(session.id) && name.endsWith('.tmp')), false);
});


test('chat request returns 503 and does not enter AI streaming when user history cannot be saved', async () => {
  const id = 'ses_chat_persist_failure_test';
  const session = {
    id,
    title: 'Sesi Baru',
    workspace: '',
    created_at: Date.now(),
    updated_at: Date.now(),
    messages: [],
  };
  assert.equal(saveSession(session), true);

  const originalWrite = fs.writeFileSync;
  fs.writeFileSync = function (target, ...args) {
    if (typeof target === 'number') {
      const error = new Error('simulated history storage failure');
      error.code = 'ENOSPC';
      throw error;
    }
    return originalWrite.call(fs, target, ...args);
  };
  const response = {
    statusCode: null,
    headers: null,
    body: null,
    writableEnded: false,
    writeHead(statusCode, headers) {
      this.statusCode = statusCode;
      this.headers = headers;
    },
    end(body) {
      this.body = body;
      this.writableEnded = true;
    },
  };
  try {
    await handleHubChat(
      {},
      response,
      { session_id: id, mode: 'director', provider: 'auto' },
      'jangan hilangkan pesan ini',
    );
  } finally {
    fs.writeFileSync = originalWrite;
  }

  assert.equal(response.statusCode, 503);
  const body = JSON.parse(response.body);
  assert.equal(body.code, 'SESSION_PERSIST_FAILED');
  assert.match(body.error, /tidak dikirim/);
  const persisted = JSON.parse(fs.readFileSync(path.join(home, '.contentstudio', 'sessions', id + '.json'), 'utf8'));
  assert.equal(persisted.messages.length, 0);
});
