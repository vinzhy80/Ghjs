'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');

const { bindChatClientDisconnect } = require('../android/app/src/main/assets/studio-bridge');

function createResponse() {
  const response = new EventEmitter();
  response.writableEnded = false;
  return response;
}

test('normal IncomingMessage close after the request body does not stop the chat process', () => {
  const request = new EventEmitter();
  const response = createResponse();
  let stopCount = 0;
  bindChatClientDisconnect(request, response, () => { stopCount += 1; });

  // Node emits IncomingMessage "close" after the request has been consumed.
  request.emit('close');
  assert.equal(stopCount, 0);
});

test('an aborted request stops the active chat process', () => {
  const request = new EventEmitter();
  const response = createResponse();
  let stopCount = 0;
  bindChatClientDisconnect(request, response, () => { stopCount += 1; });

  request.emit('aborted');
  assert.equal(stopCount, 1);
});

test('a prematurely closed streaming response stops the active chat process once', () => {
  const request = new EventEmitter();
  const response = createResponse();
  let stopCount = 0;
  bindChatClientDisconnect(request, response, () => { stopCount += 1; });

  response.emit('close');
  request.emit('aborted');
  assert.equal(stopCount, 1);
});

test('a normally completed streaming response is not treated as a disconnect', () => {
  const request = new EventEmitter();
  const response = createResponse();
  response.writableEnded = true;
  let stopCount = 0;
  bindChatClientDisconnect(request, response, () => { stopCount += 1; });

  response.emit('close');
  assert.equal(stopCount, 0);
});
