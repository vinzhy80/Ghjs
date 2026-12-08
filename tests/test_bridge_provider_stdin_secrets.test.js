'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const tempHome = fs.mkdtempSync(path.join(os.tmpdir(), 'contentstudio-stdin-secrets-'));
process.env.HOME = tempHome;
const bridgePath = path.resolve(__dirname, '../android/app/src/main/assets/studio-bridge.js');
const bridge = require(bridgePath);

test('Bridge Python runner sends secret JSON through stdin and parses the response', async () => {
  const secret = 'api-key-that-must-not-be-in-argv';
  const payload = {
    api_key: secret,
    nested: { custom_key: 'custom-endpoint-secret' },
  };
  const response = await bridge.runStudioPythonWithStdin(
    [
      '-c',
      'import json,sys; data=json.load(sys.stdin); print(json.dumps({"received": data}))',
    ],
    JSON.stringify(payload),
    10000,
  );

  assert.deepEqual(response, { received: payload });
});

test('provider credential routes do not append keys or JSON settings to Python argv', () => {
  const source = fs.readFileSync(bridgePath, 'utf8');

  assert.doesNotMatch(source, /args\.push\(['"]--key['"],\s*key\)/);
  assert.doesNotMatch(source, /'save-settings',\s*'--json',\s*JSON\.stringify\(body\)/);
  assert.doesNotMatch(source, /'cli-login-code',[^\n]*'--code',\s*code/);
  assert.match(source, /runStudioPythonWithStdin\(\s*args,/);
  assert.match(source, /'save-settings',\s*'--stdin-json'/);
  assert.match(source, /'cli-login-code',\s*'--provider',\s*provider,\s*'--stdin-json'/);
});
