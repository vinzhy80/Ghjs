'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { isBridgeRequestAuthorized } = require('../android/app/src/main/assets/studio-bridge');

const TOKEN = 'a'.repeat(43);
function request(method, authorization = '') {
  return { method, headers: authorization ? { authorization } : {} };
}
function url(path, query = '') {
  return new URL(`http://127.0.0.1:18950${path}${query}`);
}

test('rejects requests when the bridge token is not configured', () => {
  assert.equal(isBridgeRequestAuthorized(request('GET', `Bearer ${TOKEN}`), url('/health'), ''), false);
});

test('requires a valid bearer token for ordinary endpoints', () => {
  assert.equal(isBridgeRequestAuthorized(request('GET'), url('/workspaces'), TOKEN), false);
  assert.equal(isBridgeRequestAuthorized(request('GET', 'Bearer wrong'), url('/workspaces'), TOKEN), false);
  assert.equal(isBridgeRequestAuthorized(request('GET', `Bearer ${TOKEN}`), url('/workspaces'), TOKEN), true);
});

test('accepts query tokens only for media GET stream and thumbnail endpoints', () => {
  const query = `?path=sample.mp4&access_token=${TOKEN}`;
  assert.equal(isBridgeRequestAuthorized(request('GET'), url('/api/media/stream', query), TOKEN), true);
  assert.equal(isBridgeRequestAuthorized(request('GET'), url('/api/media/thumb', query), TOKEN), true);
  assert.equal(isBridgeRequestAuthorized(request('POST'), url('/api/media/stream', query), TOKEN), false);
  assert.equal(isBridgeRequestAuthorized(request('GET'), url('/chat', query), TOKEN), false);
  assert.equal(isBridgeRequestAuthorized(request('GET'), url('/api/media/index', query), TOKEN), false);
});
