'use strict';

const http = require("http");
const net = require("net");
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");

const PORT = 18924;
const AUTH_TOKEN = String(process.env.BRIDGE_AUTH_TOKEN || "").trim();

function isProxyAuthorized(req, token = AUTH_TOKEN) {
  if (!token) return false;
  const header = String((req.headers || {})["proxy-authorization"] || "");
  const match = header.match(/^Basic\\s+(.+)$/i);
  if (!match) return false;

  let supplied;
  try {
    supplied = Buffer.from(match[1], "base64").toString("utf8");
  } catch (_) {
    return false;
  }

  const expectedBuffer = Buffer.from(`contentstudio:${token}`, "utf8");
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

function createProxyServer(options = {}) {
  const authToken = String(options.authToken || AUTH_TOKEN).trim();

  const server = http.createServer((req, res) => {
    if (!isProxyAuthorized(req, authToken)) {
      return rejectProxyAuth(res);
    }

    try {
      const url = new URL(req.url);
      if (url.protocol !== "http:" && url.protocol !== "https:") {
        res.writeHead(400);
        return res.end("Unsupported proxy protocol");
      }
      const headers = { ...req.headers };
      delete headers.host;
      // Proxy credentials are only for this local hop; never forward them upstream.
      delete headers["proxy-authorization"];
      const proxy = http.request({
        hostname: url.hostname,
        port: url.port || 80,
        path: url.pathname + url.search,
        method: req.method,
        headers,
      }, (pRes) => {
        res.writeHead(pRes.statusCode, pRes.headers);
        pRes.pipe(res);
      });
      req.pipe(proxy);
      proxy.on("error", (e) => {
        if (!res.headersSent) res.writeHead(502);
        res.end(e.message);
      });
    } catch (e) {
      if (!res.headersSent) res.writeHead(500);
      res.end(e.message);
    }
  });

  server.on("connect", (req, clientSocket) => {
    if (!isProxyAuthorized(req, authToken)) {
      clientSocket.end(
        'HTTP/1.1 407 Proxy Authentication Required\\r\\n' +
        'Proxy-Authenticate: Basic realm="ContentStudio Local Proxy"\\r\\n' +
        'Connection: close\\r\\n\\r\\n'
      );
      return;
    }

    const separator = req.url.lastIndexOf(":");
    const host = separator > 0 ? req.url.slice(0, separator) : req.url;
    const port = separator > 0 ? parseInt(req.url.slice(separator + 1), 10) : 443;
    const conn = net.connect(port || 443, host, () => {
      clientSocket.write("HTTP/1.1 200 Connection Established\\r\\n\\r\\n");
      conn.pipe(clientSocket);
      clientSocket.pipe(conn);
    });
    conn.on("error", () => clientSocket.end());
    clientSocket.on("error", () => conn.end());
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
      console.log(`Authenticated CONNECT proxy listening on 127.0.0.1:${PORT}`);
    });
  }

  server.on("error", (e) => {
    if (e.code === "EADDRINUSE" && retries < 3) {
      retries++;
      console.log(`Port ${PORT} in use (attempt ${retries}/3), retrying…`);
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
  createProxyServer,
  startProxyServer,
};
