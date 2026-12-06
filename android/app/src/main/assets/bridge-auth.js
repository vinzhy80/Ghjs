'use strict';

const crypto = require('crypto');

// Capture the per-installation secret once, then remove it from process.env so
// child CLI/worker processes cannot inherit the credential.
const BRIDGE_AUTH_TOKEN = String(process.env.CONTENT_STUDIO_BRIDGE_TOKEN || '');
delete process.env.CONTENT_STUDIO_BRIDGE_TOKEN;

function isBridgeRequestAuthorized(req, urlObj, expectedToken = BRIDGE_AUTH_TOKEN) {
  const expectedText = String(expectedToken);
  if (!/^[A-Za-z0-9_-]{43}$/.test(expectedText)) return false;
  const expected = Buffer.from(expectedText, 'utf8');

  const bearer = String((req.headers && req.headers.authorization) || '');
  let suppliedToken = bearer.startsWith('Bearer ') ? bearer.slice(7) : '';
  const pathname = urlObj.pathname;
  const mediaQueryAllowed = req.method === 'GET' &&
    (pathname === '/api/media/stream' || pathname === '/api/media/thumb');
  if (!suppliedToken && mediaQueryAllowed) {
    suppliedToken = String(urlObj.searchParams.get('access_token') || '');
  }

  const supplied = Buffer.from(suppliedToken, 'utf8');
  return expected.length === supplied.length && crypto.timingSafeEqual(expected, supplied);
}

module.exports = { BRIDGE_AUTH_TOKEN, isBridgeRequestAuthorized };
