'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');

const TOKEN = 'a'.repeat(43);
process.env.CONTENT_STUDIO_BRIDGE_TOKEN = TOKEN;
const { BRIDGE_AUTH_TOKEN, isBridgeRequestAuthorized } = require('../android/app/src/main/assets/bridge-auth');

function request(method, authorization = '') {
  return { method, headers: authorization ? { authorization } : {} };
}
function url(path, query = '') {
  return new URL(`http://127.0.0.1:18950${path}${query}`);
}

test('captures the bridge credential without leaving it in inherited process environment', () => {
  assert.equal(process.env.CONTENT_STUDIO_BRIDGE_TOKEN, undefined);
  assert.equal(BRIDGE_AUTH_TOKEN, TOKEN);
  assert.equal(isBridgeRequestAuthorized(request('GET', `Bearer ${TOKEN}`), url('/health')), true);
});

test('rejects requests when the bridge token is not configured', () => {
  assert.equal(isBridgeRequestAuthorized(request('GET', `Bearer ${TOKEN}`), url('/health'), ''), false);
  assert.equal(isBridgeRequestAuthorized(request('GET', `Bearer ${TOKEN}`), url('/health'), 'short-token'), false);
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
