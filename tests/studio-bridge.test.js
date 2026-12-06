'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { Readable } = require('node:stream');
const http = require('node:http');

// Give the bridge an isolated HOME so tests never touch real user data.
const testHome = fs.mkdtempSync(path.join(os.tmpdir(), 'contentstudio-bridge-test-'));
process.env.HOME = testHome;
process.env.PORT = '0';
process.env.BRIDGE_AUTH_TOKEN = 'contentstudio-test-token-only';

const bridge = require('../android/app/src/main/assets/studio-bridge.js');
const proxy = require('../android/app/src/main/assets/proxy.js');

test('bridge rejects missing and incorrect local authentication tokens', () => {
  assert.equal(bridge.isBridgeRequestAuthorized({ headers: {} }), false);
  assert.equal(
    bridge.isBridgeRequestAuthorized({ headers: { 'x-contentstudio-token': 'wrong-token' } }),
    false,
  );
  assert.equal(
    bridge.isBridgeRequestAuthorized({
      headers: { 'x-contentstudio-token': 'contentstudio-test-token-only' },
    }),
    true,
  );
});


test('bridge HTTP server rejects unauthenticated requests and accepts the app token', async () => {
  const server = bridge.server;
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });

  try {
    const address = server.address();
    const requestStatus = (token) => new Promise((resolve, reject) => {
      const headers = token ? { 'x-contentstudio-token': token } : {};
      const request = http.request({
        hostname: '127.0.0.1',
        port: address.port,
        method: 'GET',
        path: '/health',
        headers,
      }, (response) => {
        response.resume();
        response.on('end', () => resolve(response.statusCode));
      });
      request.on('error', reject);
      request.end();
    });

    assert.equal(await requestStatus(''), 401);
    assert.equal(await requestStatus('incorrect-token'), 401);
    assert.equal(await requestStatus('contentstudio-test-token-only'), 200);
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
});

test('chat sessions remain bound to their original workspace', () => {
  const first = bridge.createSession('Project A chat', 'project-a');
  first.messages.push({ role: 'user', content: 'Project A context' });
  bridge.saveSession(first);

  assert.equal(bridge.sessionMatchesWorkspace(first, 'project-a'), true);
  assert.equal(bridge.sessionMatchesWorkspace(first, 'project-b'), false);
  assert.equal(bridge.sessionMatchesWorkspace(first, ''), true);

  const next = bridge.ensureActiveSession('project-b');
  assert.notEqual(next.id, first.id);
  assert.equal(next.workspace, 'project-b');
  assert.equal(bridge.loadSession(first.id).workspace, 'project-a');
  assert.equal(bridge.loadSession(first.id).messages.length, 1);
});

test('media stream query auth is limited to read-only stream and thumb GET routes', () => {
  const token = 'contentstudio-test-token-only';
  assert.equal(
    bridge.isBridgeRequestAuthorized({
      method: 'GET',
      url: '/api/media/stream?path=workspaces%2Fdemo%2Fclip.mp4&__cs_token=' + token,
      headers: {},
    }),
    true,
  );
  assert.equal(
    bridge.isBridgeRequestAuthorized({
      method: 'GET',
      url: '/api/media/thumb?path=workspaces%2Fdemo%2Fcover.jpg&__cs_token=' + token,
      headers: {},
    }),
    true,
  );
  assert.equal(
    bridge.isBridgeRequestAuthorized({
      method: 'GET',
      url: '/health?__cs_token=' + token,
      headers: {},
    }),
    false,
  );
  assert.equal(
    bridge.isBridgeRequestAuthorized({
      method: 'POST',
      url: '/api/media/stream?__cs_token=' + token,
      headers: {},
    }),
    false,
  );
  assert.equal(
    bridge.isBridgeRequestAuthorized({
      method: 'GET',
      url: '/api/media/stream?__cs_token=wrong-token',
      headers: {},
    }),
    false,
  );
});

test('proxy requires Basic credentials derived from the local runtime token', () => {
  const token = 'contentstudio-test-token-only';
  const correct = Buffer.from(`contentstudio:${token}`).toString('base64');
  const wrong = Buffer.from('contentstudio:wrong-token').toString('base64');

  assert.equal(proxy.isProxyAuthorized({ headers: {} }, token), false);
  assert.equal(
    proxy.isProxyAuthorized({ headers: { 'proxy-authorization': `Basic ${wrong}` } }, token),
    false,
  );
  assert.equal(
    proxy.isProxyAuthorized({ headers: { 'proxy-authorization': `Basic ${correct}` } }, token),
    true,
  );
});

test('proxy HTTP listener returns 407 without local credentials', async () => {
  const server = proxy.createProxyServer({ authToken: 'proxy-integration-test-token' });
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });

  try {
    const address = server.address();
    const statusCode = await new Promise((resolve, reject) => {
      const request = http.request({
        hostname: '127.0.0.1',
        port: address.port,
        method: 'GET',
        path: 'http://example.invalid/',
      }, (response) => {
        response.resume();
        response.on('end', () => resolve(response.statusCode));
      });
      request.on('error', reject);
      request.end();
    });
    assert.equal(statusCode, 407);
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
});

test('proxy CONNECT tunnel rejects clients without local credentials', async () => {
  const server = proxy.createProxyServer({ authToken: 'proxy-connect-test-token' });
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });

  try {
    const address = server.address();
    const response = await new Promise((resolve, reject) => {
      const socket = require('node:net').connect(address.port, '127.0.0.1');
      let received = '';
      socket.setEncoding('utf8');
      socket.on('connect', () => {
        socket.write(
          'CONNECT example.com:443 HTTP/1.1\r\n' +
          'Host: example.com:443\r\n' +
          'Connection: keep-alive\r\n\r\n',
        );
      });
      socket.on('data', (chunk) => {
        received += chunk;
        if (received.includes('\r\n\r\n')) {
          socket.end();
          resolve(received);
        }
      });
      socket.on('error', reject);
      socket.setTimeout(3000, () => {
        socket.destroy();
        reject(new Error('Proxy CONNECT response timed out'));
      });
    });

    assert.match(response, /^HTTP\/1\.1 407 Proxy Authentication Required/);
    assert.match(response, /Proxy-Authenticate: Basic/i);
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
});

test('final render validation accepts video and audio streams at the expected dimensions', () => {
  const result = bridge.validateProbeOutput({
    format: { duration: '12.8' },
    streams: [
      { codec_type: 'video', width: 1080, height: 1920 },
      { codec_type: 'audio' },
    ],
  }, 1080, 1920);

  assert.equal(result.ok, true);
  assert.equal(result.width, 1080);
  assert.equal(result.height, 1920);
  assert.equal(result.duration, 12.8);
});

test('final render validation rejects missing audio or video streams', () => {
  assert.match(
    bridge.validateProbeOutput({
      format: { duration: '10' },
      streams: [{ codec_type: 'audio' }],
    }, 1080, 1920).error,
    /Stream video tidak ditemukan/,
  );
  assert.match(
    bridge.validateProbeOutput({
      format: { duration: '10' },
      streams: [{ codec_type: 'video', width: 1080, height: 1920 }],
    }, 1080, 1920).error,
    /Stream audio tidak ditemukan/,
  );
});

test('final render validation rejects zero duration and incorrect resolution', () => {
  const validStreams = [
    { codec_type: 'video', width: 720, height: 1280 },
    { codec_type: 'audio' },
  ];
  assert.match(
    bridge.validateProbeOutput({ format: { duration: '0' }, streams: validStreams }, 720, 1280).error,
    /Durasi video final tidak valid/,
  );
  assert.match(
    bridge.validateProbeOutput({ format: { duration: '10' }, streams: validStreams }, 1080, 1920).error,
    /tidak sesuai target/,
  );
});

test('global memory uses the ContentStudio cache directory and persists', () => {
  const item = {
    id: 'mem_test_global',
    note: 'Catatan global',
    category: 'decision',
    createdAt: '2026-12-05T00:00:00.000Z',
  };

  bridge.writeMemory('', [item]);

  assert.equal(
    bridge.getMemoryFilePath(''),
    path.join(testHome, 'ContentStudio', '.cache', 'user_preferences.json'),
  );
  assert.deepEqual(bridge.readMemory(''), [item]);
  bridge.writeMemory('', []);
});

test('project memory stays isolated from global memory', () => {
  const projectItem = {
    id: 'mem_test_project',
    note: 'Catatan proyek',
    category: 'fact',
    createdAt: '2026-12-05T00:00:00.000Z',
  };

  bridge.writeMemory('project-alpha', [projectItem]);

  assert.deepEqual(bridge.readMemory('project-alpha'), [projectItem]);
  assert.deepEqual(bridge.readMemory(''), []);
});

test('corrupt project JSON is preserved and blocks read/write mutation', () => {
  const workspace = bridge.createWorkspace('project-corrupt');
  const projectPath = path.join(workspace.path, 'project.json');
  const corrupt = '{"scenes": [invalid';

  fs.writeFileSync(projectPath, corrupt, 'utf8');

  assert.throws(
    () => bridge.readWorkspaceProject('project-corrupt'),
    /file asli dipertahankan/,
  );
  assert.throws(
    () => bridge.writeWorkspaceProject('project-corrupt', { title: 'Overwrite attempt' }),
    /dipertahankan/,
  );
  assert.equal(fs.readFileSync(projectPath, 'utf8'), corrupt);
});

test('duplicate workspace creation does not overwrite existing project data', () => {
  const workspace = bridge.createWorkspace('project-duplicate');
  const projectPath = path.join(workspace.path, 'project.json');
  const original = '{"name":"existing","scenes":[{"id":"scene-1"}]}';

  fs.writeFileSync(projectPath, original, 'utf8');

  assert.throws(
    () => bridge.createWorkspace('project-duplicate'),
    /sudah ada/,
  );
  assert.equal(fs.readFileSync(projectPath, 'utf8'), original);
});


test('renderer media paths cannot escape their allowed roots', () => {
  const base = fs.mkdtempSync(path.join(os.tmpdir(), 'cs-workspace-'));
  const outside = fs.mkdtempSync(path.join(os.tmpdir(), 'cs-outside-'));
  fs.writeFileSync(path.join(outside, 'secret.txt'), 'secret');
  fs.symlinkSync(outside, path.join(base, 'linked'));
  assert.equal(
    bridge.safeWorkspaceFile(base, 'assets/scene.png'),
    path.join(base, 'assets', 'scene.png')
  );
  assert.equal(bridge.safeWorkspaceFile(base, '../config/providers.json'), null);
  assert.equal(bridge.safeWorkspaceFile(base, '/etc/passwd'), null);
  assert.equal(bridge.safeWorkspaceFile(base, '..\\\\outside/file.mp4'), null);
  assert.equal(bridge.safeWorkspaceFile(base, 'linked/secret.txt'), null);
  fs.rmSync(base, { recursive: true, force: true });
  fs.rmSync(outside, { recursive: true, force: true });
});

test('workspace helpers reject traversal names before reading or writing files', () => {
  for (const invalid of ['..', '.', '', '../outside', 'nested/project', '..\\\\outside']) {
    assert.throws(() => bridge.readWorkspaceProject(invalid), /Nama workspace tidak valid/);
    assert.throws(() => bridge.writeWorkspaceProject(invalid, { title: 'nope' }), /Nama workspace tidak valid/);
    if (invalid) assert.throws(() => bridge.getMemoryFilePath(invalid), /Nama workspace tidak valid/);
  }
});

test('workspace project writes use an atomic replacement', () => {
  bridge.createWorkspace('project-atomic');
  bridge.writeWorkspaceProject('project-atomic', {
    title: 'Project with atomic persistence',
    scenes: [{ id: 'scene-1' }],
  });

  const projectPath = path.join(testHome, 'ContentStudio', 'workspaces', 'project-atomic', 'project.json');
  const parsed = JSON.parse(fs.readFileSync(projectPath, 'utf8'));

  assert.equal(parsed.title, 'Project with atomic persistence');
  assert.deepEqual(parsed.scenes, [{ id: 'scene-1' }]);
  assert.equal(fs.existsSync(`${projectPath}.${process.pid}.tmp`), false);
});

test('JSON request parser preserves UTF-8 split across chunks', async () => {
  const expected = { note: 'Harimau sumatera 🐅 — hutan hujan' };
  const bytes = Buffer.from(JSON.stringify(expected), 'utf8');
  const chunks = Array.from(bytes, (byte) => Buffer.from([byte]));

  const parsed = await bridge.readJsonBody(Readable.from(chunks));

  assert.deepEqual(parsed, expected);
});

test('JSON request parser treats an empty body as an empty object', async () => {
  const parsed = await bridge.readJsonBody(Readable.from([]));
  assert.deepEqual(parsed, {});
});

test('JSON request parser rejects malformed JSON', async () => {
  await assert.rejects(
    bridge.readJsonBody(Readable.from([Buffer.from('{invalid json}') ])),
    SyntaxError,
  );
});

test('JSON request parser rejects payloads over 2 MiB', async () => {
  const oversized = Buffer.alloc((2 * 1024 * 1024) + 1, 0x20);

  await assert.rejects(
    bridge.readJsonBody(Readable.from([oversized])),
    /Body terlalu besar/,
  );
});

test.after(() => {
  fs.rmSync(testHome, { recursive: true, force: true });
});
