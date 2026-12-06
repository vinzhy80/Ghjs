'use strict';

const http = require("http");
const net = require("net");
const dns = require("dns");
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");

const PORT = 18924;
const AUTH_TOKEN = String(process.env.BRIDGE_AUTH_TOKEN || "").trim();
const MAX_PROXY_PORT = 443;
const UPSTREAM_TIMEOUT_MS = 30_000;

const blockedIPv4 = new net.BlockList();
[
  ["0.0.0.0", 8],
  ["10.0.0.0", 8],
  ["100.64.0.0", 10],
  ["127.0.0.0", 8],
  ["169.254.0.0", 16],
  ["172.16.0.0", 12],
  ["192.0.0.0", 24],
  ["192.0.2.0", 24],
  ["192.88.99.0", 24],
  ["192.168.0.0", 16],
  ["198.18.0.0", 15],
  ["198.51.100.0", 24],
  ["203.0.113.0", 24],
  ["224.0.0.0", 4],
  ["240.0.0.0", 4],
].forEach(([address, prefix]) => blockedIPv4.addSubnet(address, prefix, "ipv4"));

const globalIPv6 = new net.BlockList();
globalIPv6.addSubnet("2000::", 3, "ipv6");

const blockedIPv6 = new net.BlockList();
[
  ["2001::", 23],
  ["2001:db8::", 32],
  ["2002::", 16],
  ["3fff::", 20],
].forEach(([address, prefix]) => blockedIPv6.addSubnet(address, prefix, "ipv6"));

function isPublicIp(address) {
  const value = String(address || "").trim();
  const family = net.isIP(value);
  if (family === 4) return !blockedIPv4.check(value, "ipv4");
  if (family === 6) {
    return globalIPv6.check(value, "ipv6") && !blockedIPv6.check(value, "ipv6");
  }
  return false;
}

function normalizeHost(host) {
  let value = String(host || "").trim().toLowerCase();
  if (value.startsWith("[") && value.endsWith("]")) value = value.slice(1, -1);
  if (value.endsWith(".")) value = value.slice(0, -1);
  if (!value || value.includes("%")) throw new Error("Invalid proxy destination host.");
  if (
    value === "localhost" ||
    value.endsWith(".localhost") ||
    value.endsWith(".local")
  ) {
    throw new Error("Local hostnames are not allowed by the proxy.");
  }
  return value;
}

async function resolvePublicHost(host, lookupImpl = dns.promises.lookup.bind(dns.promises)) {
  const value = normalizeHost(host);
  const literalFamily = net.isIP(value);
  const records = literalFamily
    ? [{ address: value, family: literalFamily }]
    : await lookupImpl(value, { all: true, verbatim: true });

  if (!Array.isArray(records) || records.length === 0) {
    throw new Error("Proxy destination did not resolve.");
  }
  if (records.some((record) => !record || !isPublicIp(record.address))) {
    throw new Error("Proxy destination resolves to a non-public IP address.");
  }
  return records[0];
}

function isProxyAuthorized(req, token = AUTH_TOKEN) {
  if (!token) return false;
  const header = String((req.headers || {})["proxy-authorization"] || "");
  const match = header.match(/^Basic\s+(.+)$/i);
  if (!match) return false;

  let supplied;
  try {
    supplied = Buffer.from(match[1], "base64").toString("utf8");
  } catch (_) {
    return false;
  }

  const expectedBuffer = Buffer.from("contentstudio:" + token, "utf8");
  const suppliedBuffer = Buffer.from(supplied, "utf8");
  if (expectedBuffer.length !== suppliedBuffer.length) return false;
  return crypto.timingSafeEqual(expectedBuffer, suppliedBuffer);
}

function rejectProxyAuth(res) {
  res.writeHead(407, {
    "Proxy-Authenticate": 'Basic realm="ContentStudio Local Proxy"',
    "Connection": "close",
    "Content-Type": "text/plain; charset=utf-8",
  });
  res.end("Proxy authentication required");
}

function rejectConnect(clientSocket, status, message) {
  if (clientSocket.destroyed) return;
  clientSocket.end(
    "HTTP/1.1 " + status + "\r\n" +
    "Connection: close\r\n" +
    "Content-Type: text/plain; charset=utf-8\r\n\r\n" +
    message
  );
}

function createProxyServer(options = {}) {
  const authToken = String(options.authToken || AUTH_TOKEN).trim();
  const lookupImpl = options.lookup || dns.promises.lookup.bind(dns.promises);
  const connectImpl = options.connect || ((connectOptions) => net.connect(connectOptions));
  const httpRequestImpl = options.httpRequest || ((requestOptions, callback) => http.request(requestOptions, callback));

  const server = http.createServer((req, res) => {
    if (!isProxyAuthorized(req, authToken)) return rejectProxyAuth(res);

    let url;
    try {
      url = new URL(req.url);
    } catch (_) {
      res.writeHead(400, { Connection: "close" });
      return res.end("Proxy requires an absolute HTTP URL.");
    }

    if (url.protocol !== "http:" || url.username || url.password || url.hash) {
      res.writeHead(400, { Connection: "close" });
      return res.end("Only absolute HTTP requests are supported; use CONNECT for HTTPS.");
    }

    const port = Number(url.port || 80);
    if (port !== 80) {
      res.writeHead(403, { Connection: "close" });
      return res.end("Proxy destination port is not allowed.");
    }

    resolvePublicHost(url.hostname, lookupImpl).then((target) => {
      if (req.aborted || res.destroyed) return;
      const headers = { ...req.headers };
      [
        "host",
        "proxy-authorization",
        "proxy-connection",
        "connection",
        "keep-alive",
        "transfer-encoding",
        "upgrade",
        "te",
        "trailer",
      ].forEach((name) => delete headers[name]);
      headers.host = url.host;
      headers.connection = "close";

      const upstream = httpRequestImpl({
        hostname: target.address,
        family: target.family,
        port,
        path: url.pathname + url.search,
        method: req.method,
        headers,
        agent: false,
      }, (upstreamResponse) => {
        res.writeHead(upstreamResponse.statusCode || 502, upstreamResponse.headers);
        upstreamResponse.pipe(res);
      });

      upstream.setTimeout(UPSTREAM_TIMEOUT_MS, () => {
        upstream.destroy(new Error("Proxy upstream timed out."));
      });
      upstream.on("error", (error) => {
        if (!res.headersSent) res.writeHead(502, { Connection: "close" });
        res.end(error.message);
      });
      req.on("aborted", () => upstream.destroy());
      res.on("close", () => upstream.destroy());
      req.pipe(upstream);
    }).catch((error) => {
      if (res.destroyed) return;
      if (!res.headersSent) res.writeHead(403, { Connection: "close" });
      res.end(error.message);
    });
  });

  server.on("connect", async (req, clientSocket) => {
    if (!isProxyAuthorized(req, authToken)) {
      clientSocket.end(
        'HTTP/1.1 407 Proxy Authentication Required\r\n' +
        'Proxy-Authenticate: Basic realm="ContentStudio Local Proxy"\r\n' +
        'Connection: close\r\n\r\n'
      );
      return;
    }

    let targetUrl;
    try {
      targetUrl = new URL("https://" + req.url);
      if (
        targetUrl.username ||
        targetUrl.password ||
        targetUrl.pathname !== "/" ||
        targetUrl.search ||
        targetUrl.hash
      ) {
        throw new Error("Invalid CONNECT authority.");
      }
    } catch (_) {
      rejectConnect(clientSocket, "400 Bad Request", "Invalid CONNECT authority.");
      return;
    }

    const port = Number(targetUrl.port || 443);
    if (port !== MAX_PROXY_PORT) {
      rejectConnect(clientSocket, "403 Forbidden", "CONNECT is restricted to port 443.");
      return;
    }

    let target;
    try {
      target = await resolvePublicHost(targetUrl.hostname, lookupImpl);
    } catch (error) {
      rejectConnect(clientSocket, "403 Forbidden", error.message);
      return;
    }

    if (clientSocket.destroyed) return;
    const upstream = connectImpl({
      host: target.address,
      family: target.family,
      port,
    });
    let connected = false;

    upstream.setTimeout(UPSTREAM_TIMEOUT_MS, () => {
      upstream.destroy(new Error("Proxy CONNECT upstream timed out."));
    });
    upstream.once("connect", () => {
      if (clientSocket.destroyed) {
        upstream.destroy();
        return;
      }
      connected = true;
      clientSocket.write("HTTP/1.1 200 Connection Established\r\nConnection: keep-alive\r\n\r\n");
      upstream.pipe(clientSocket);
      clientSocket.pipe(upstream);
    });
    upstream.on("error", (error) => {
      if (!connected) rejectConnect(clientSocket, "502 Bad Gateway", error.message);
      else clientSocket.destroy();
    });
    clientSocket.on("error", () => upstream.destroy());
    clientSocket.on("close", () => upstream.destroy());
  });

  return server;
}

function startProxyServer() {
  const pidFile = path.join(process.env.HOME || "/tmp", ".proxy.pid");
  fs.writeFileSync(pidFile, String(process.pid));
  process.on("exit", () => { try { fs.unlinkSync(pidFile); } catch (_) {} });

  if (!AUTH_TOKEN) {
    console.error("BRIDGE_AUTH_TOKEN is missing; refusing to start unauthenticated proxy.");
    process.exitCode = 1;
    return null;
  }

  const server = createProxyServer();
  let retries = 0;

  function tryListen() {
    server.listen(PORT, "127.0.0.1", () => {
      console.log("Authenticated public-egress proxy listening on 127.0.0.1:" + PORT);
    });
  }

  server.on("error", (e) => {
    if (e.code === "EADDRINUSE" && retries < 3) {
      retries++;
      console.log("Port " + PORT + " in use (attempt " + retries + "/3), retrying...");
      server.close();
      setTimeout(tryListen, 1000);
    } else {
      console.error("Proxy error:", e.message);
      process.exit(1);
    }
  });

  tryListen();
  return server;
}

if (require.main === module) {
  startProxyServer();
}

module.exports = {
  isProxyAuthorized,
  isPublicIp,
  resolvePublicHost,
  createProxyServer,
  startProxyServer,
};
