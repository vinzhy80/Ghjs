'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const net = require('node:net');
const { PassThrough, Readable } = require('node:stream');
const proxy = require('../android/app/src/main/assets/proxy.js');

function proxyAuthorization(token) {
  return 'Basic ' + Buffer.from('contentstudio:' + token).toString('base64');
}

async function withProxyServer(options, run) {
  const server = proxy.createProxyServer(options);
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });
  try {
    await run(server.address().port);
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
}

function requestProxy(port, path, token, method = 'GET') {
  return new Promise((resolve, reject) => {
    const request = http.request({
      hostname: '127.0.0.1',
      port,
      method,
      path,
      headers: { 'proxy-authorization': proxyAuthorization(token) },
    }, (response) => {
      response.resume();
      response.on('end', () => resolve(response.statusCode));
    });
    request.on('error', reject);
    request.end();
  });
}

function connectProxy(port, authority, token) {
  return new Promise((resolve, reject) => {
    const socket = net.connect(port, '127.0.0.1');
    let data = '';
    socket.on('connect', () => {
      socket.write(
        'CONNECT ' + authority + ' HTTP/1.1\r\n' +
        'Host: ' + authority + '\r\n' +
        'Proxy-Authorization: ' + proxyAuthorization(token) + '\r\n' +
        '\r\n'
      );
    });
    socket.on('data', (chunk) => {
      data += chunk.toString('utf8');
      if (data.includes('\r\n\r\n')) {
        socket.destroy();
        resolve(data);
      }
    });
    socket.on('error', reject);
  });
}

test('proxy public-IP policy accepts global unicast and rejects private/special ranges', () => {
  assert.equal(proxy.isPublicIp('8.8.8.8'), true);
  assert.equal(proxy.isPublicIp('1.1.1.1'), true);
  assert.equal(proxy.isPublicIp('2606:4700:4700::1111'), true);

  for (const address of [
    '0.0.0.0',
    '10.0.0.1',
    '100.64.0.1',
    '127.0.0.1',
    '169.254.169.254',
    '172.16.0.1',
    '192.168.1.1',
    '192.0.2.1',
    '198.18.0.1',
    '224.0.0.1',
    '255.255.255.255',
    '::',
    '::1',
    '::ffff:127.0.0.1',
    'fc00::1',
    'fe80::1',
    'ff02::1',
    '2001:db8::1',
    '2002::1',
  ]) {
    assert.equal(proxy.isPublicIp(address), false, address);
  }
});

test('proxy DNS policy rejects a mixed public/private answer set', async () => {
  await assert.rejects(
    proxy.resolvePublicHost('mixed.example', async () => [
      { address: '8.8.8.8', family: 4 },
      { address: '10.0.0.8', family: 4 },
    ]),
    /non-public IP/
  );
});

test('proxy DNS policy pins a validated public result', async () => {
  const result = await proxy.resolvePublicHost(
    'public.example',
    async () => [
      { address: '8.8.8.8', family: 4 },
      { address: '2606:4700:4700::1111', family: 6 },
    ]
  );
  assert.deepEqual(result, { address: '8.8.8.8', family: 4 });
});

test('proxy forwards public HTTP requests through the validated pinned IP', async () => {
  let capturedOptions = null;
  const token = 'proxy-public-forward-token';
  await withProxyServer({
    authToken: token,
    lookup: async () => [{ address: '8.8.8.8', family: 4 }],
    httpRequest: (options, callback) => {
      capturedOptions = options;
      const upstream = new PassThrough();
      upstream.setTimeout = () => upstream;
      const response = Readable.from([Buffer.from('upstream-ok')]);
      response.statusCode = 200;
      response.headers = { 'content-type': 'text/plain' };
      process.nextTick(() => callback(response));
      return upstream;
    },
  }, async (port) => {
    assert.equal(await requestProxy(port, 'http://example.com/resource', token), 200);
  });
  assert.equal(capturedOptions.hostname, '8.8.8.8');
  assert.equal(capturedOptions.family, 4);
  assert.equal(capturedOptions.port, 80);
  assert.equal(capturedOptions.headers.host, 'example.com');
});

test('proxy CONNECT uses the validated pinned public IP', async () => {
  let capturedOptions = null;
  const token = 'proxy-public-connect-token';
  await withProxyServer({
    authToken: token,
    lookup: async () => [{ address: '8.8.8.8', family: 4 }],
    connect: (options) => {
      capturedOptions = options;
      const upstream = new PassThrough();
      upstream.setTimeout = () => upstream;
      process.nextTick(() => upstream.emit('connect'));
      return upstream;
    },
  }, async (port) => {
    const response = await connectProxy(port, 'public.example:443', token);
    assert.match(response, /^HTTP\/1\.1 200 Connection Established\r\n/);
  });
  assert.deepEqual(capturedOptions, { host: '8.8.8.8', family: 4, port: 443 });
});

test('proxy rejects loopback HTTP forward destinations', async () => {
  await withProxyServer({ authToken: 'proxy-test-token' }, async (port) => {
    assert.equal(
      await requestProxy(port, 'http://127.0.0.1/', 'proxy-test-token'),
      403
    );
  });
});

test('proxy rejects metadata-service HTTP destinations', async () => {
  await withProxyServer({ authToken: 'proxy-test-token' }, async (port) => {
    assert.equal(
      await requestProxy(port, 'http://169.254.169.254/latest/meta-data/', 'proxy-test-token'),
      403
    );
  });
});

test('proxy rejects HTTPS absolute-form requests and requires CONNECT', async () => {
  await withProxyServer({ authToken: 'proxy-test-token' }, async (port) => {
    assert.equal(
      await requestProxy(port, 'https://example.com/', 'proxy-test-token'),
      400
    );
  });
});

test('proxy rejects CONNECT to loopback before opening a socket', async () => {
  await withProxyServer({ authToken: 'proxy-test-token' }, async (port) => {
    const response = await connectProxy(port, '127.0.0.1:443', 'proxy-test-token');
    assert.match(response, /^HTTP\/1\.1 403 Forbidden\r\n/);
  });
});

test('proxy restricts CONNECT to port 443', async () => {
  await withProxyServer({ authToken: 'proxy-test-token' }, async (port) => {
    const response = await connectProxy(port, 'example.com:22', 'proxy-test-token');
    assert.match(response, /^HTTP\/1\.1 403 Forbidden\r\n/);
  });
});


if (require.main === module) {
  // node --test executes this file through the test runner.
}
