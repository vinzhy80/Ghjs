'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const sourcePath = path.join(__dirname, '..', 'android', 'app', 'src', 'main', 'assets', 'studio-bridge.js');
const source = fs.readFileSync(sourcePath, 'utf8');

test('session DELETE invalidates and stops its active chat before unlinking transcript', () => {
  const routeStart = source.indexOf("if (req.method === 'DELETE' && pathname.startsWith('/sessions/'))");
  assert.notEqual(routeStart, -1);
  const route = source.slice(routeStart, routeStart + 1400);
  const invalidate = route.indexOf('deletedSessionIds.add(id)');
  const stop = route.indexOf('killChatProc(activeProc)');
  const unlink = route.indexOf('fs.unlinkSync(filePath)');
  assert.ok(invalidate >= 0 && stop > invalidate && unlink > stop);
});

test('late child-process exit cannot save or emit a deleted session', () => {
  const exitStart = source.indexOf("proc.on('exit', (code) =>");
  assert.notEqual(exitStart, -1);
  const exitHandler = source.slice(exitStart, source.indexOf("proc.on('error', (err) =>", exitStart));
  const guard = exitHandler.indexOf('deletedSessionIds.delete(session.id)');
  const persistence = exitHandler.indexOf('saveSession(session)');
  const emission = exitHandler.indexOf("emit({ type: 'done'");
  assert.ok(guard >= 0 && persistence > guard && emission > guard);
  assert.match(exitHandler.slice(guard, persistence), /return;/);
});

test('late child-process error cannot recreate a deleted session', () => {
  const errorStart = source.indexOf("proc.on('error', (err) =>");
  assert.notEqual(errorStart, -1);
  const errorHandler = source.slice(errorStart, source.indexOf('\n  });', errorStart) + 6);
  assert.match(errorHandler, /deletedSessionIds\.delete\(session\.id\)[\s\S]*?return;/);
});
