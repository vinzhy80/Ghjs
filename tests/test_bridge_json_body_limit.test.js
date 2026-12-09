'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const home = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-json-body-test-'));
process.env.HOME = home;
fs.mkdirSync(path.join(home, 'ContentStudio'), { recursive: true });

const bridge = require('../android/app/src/main/assets/studio-bridge');

function fakeRequest(headers = {}) {
  const request = new EventEmitter();
  request.headers = headers;
  return request;
}

test.after(() => {
  fs.rmSync(home, { recursive: true, force: true });
});

test('Bridge subprocess environment points Python at the same canonical media key file', () => {
  const env = bridge.withMediaKeysEnv({ HOME: home, EXISTING: 'preserved' });
  assert.equal(
    env.CONTENTSTUDIO_MEDIA_KEYS_FILE,
    path.join(home, 'ContentStudio', '.cache', 'media_keys.json'),
  );
  assert.equal(env.HOME, home);
  assert.equal(env.EXISTING, 'preserved');
});

test('JSON body reader accepts a valid body split across Buffer chunks', async () => {
  const request = fakeRequest({ 'content-length': String(Buffer.byteLength('{\"key\":\"value\"}')) });
  const result = bridge.readJsonBody(request);
  request.emit('data', Buffer.from('{"key":'));
  request.emit('data', Buffer.from('"value"}'));
  request.emit('end');
  assert.deepEqual(await result, { key: 'value' });
});

test('JSON body reader accepts an empty request as an empty object', async () => {
  const request = fakeRequest({ 'content-length': '0' });
  const result = bridge.readJsonBody(request);
  request.emit('end');
  assert.deepEqual(await result, {});
});

test('JSON body size is measured in bytes rather than JavaScript characters', async () => {
  const request = fakeRequest();
  const result = bridge.readJsonBody(request, 5);
  request.emit('data', Buffer.from('😀😀', 'utf8'));
  await assert.rejects(result, (error) => {
    assert.equal(error.code, 'BODY_TOO_LARGE');
    assert.equal(error.statusCode, 413);
    return true;
  });
  request.emit('data', Buffer.alloc(1024 * 1024));
  request.emit('end');
});

test('declared oversized Content-Length is rejected before buffering and later chunks are discarded', async () => {
  const request = fakeRequest({ 'content-length': String(bridge.MAX_JSON_BODY_BYTES + 1) });
  const result = bridge.readJsonBody(request);
  await assert.rejects(result, (error) => {
    assert.equal(error.code, 'BODY_TOO_LARGE');
    return true;
  });
  request.emit('data', Buffer.alloc(1024 * 1024));
  request.emit('data', Buffer.alloc(1024 * 1024));
  request.emit('end');
});

test('streamed oversized body is rejected once and no later chunks change the result', async () => {
  const request = fakeRequest();
  const result = bridge.readJsonBody(request, 8);
  request.emit('data', Buffer.from('12345678'));
  request.emit('data', Buffer.from('9'));
  await assert.rejects(result, (error) => error.code === 'BODY_TOO_LARGE');
  request.emit('data', Buffer.alloc(1024 * 1024));
  request.emit('data', Buffer.alloc(1024 * 1024));
  request.emit('end');
});

test('oversized-body errors map to HTTP 413 while malformed JSON remains HTTP 400', () => {
  assert.equal(bridge.bodyErrorStatus({ code: 'BODY_TOO_LARGE' }), 413);
  assert.equal(bridge.bodyErrorStatus(new Error('invalid JSON')), 400);
});

test('aborted request rejects and discards any later data events', async () => {
  const request = fakeRequest();
  const result = bridge.readJsonBody(request);
  request.emit('aborted');
  await assert.rejects(result, (error) => error.code === 'REQUEST_ABORTED');
  request.emit('data', Buffer.alloc(1024 * 1024));
  request.emit('end');
});

test('invalid Content-Length is rejected as a client error', async () => {
  const request = fakeRequest({ 'content-length': '12bytes' });
  const result = bridge.readJsonBody(request);
  await assert.rejects(result, (error) => {
    assert.equal(error.code, 'INVALID_CONTENT_LENGTH');
    return true;
  });
  request.emit('data', Buffer.from('ignored'));
  request.emit('end');
});
