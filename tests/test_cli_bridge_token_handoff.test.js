'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const root = path.join(__dirname, '..');
const bridge = fs.readFileSync(
  path.join(root, 'android/app/src/main/assets/studio-bridge.js'),
  'utf8',
);
const operator = fs.readFileSync(path.join(root, 'engine/operator.py'), 'utf8');
const cli = fs.readFileSync(path.join(root, 'engine/studio_cli.py'), 'utf8');

test('chat process delegates the Bridge token through dedicated fd 3, not argv or stdin', () => {
  assert.match(bridge, /stdio:\s*\['ignore',\s*'pipe',\s*'pipe',\s*'pipe'\]/);
  assert.match(bridge, /proc\.stdio\[3\]\.end\(BRIDGE_AUTH_TOKEN\s*\|\|\s*''\)/);
  assert.match(operator, /def _read_bridge_cli_token\(fd: int = 3\)/);
  assert.match(operator, /os\.dup\(fd\)/);
  assert.match(operator, /env\["CONTENT_STUDIO_BRIDGE_TOKEN"\]\s*=\s*bridge_token/);
  assert.match(cli, /BRIDGE_AUTH_TOKEN\s*=\s*os\.environ\.pop\("CONTENT_STUDIO_BRIDGE_TOKEN",\s*""\)/);
  assert.match(cli, /"Authorization":\s*f"Bearer \{BRIDGE_AUTH_TOKEN\}"/);
});
