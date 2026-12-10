const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const bridgePath = path.join(
  __dirname,
  "..",
  "android",
  "app",
  "src",
  "main",
  "assets",
  "studio-bridge.js",
);
const bridge = fs.readFileSync(bridgePath, "utf8");

test("Edge TTS runtime install is pinned to the verified package release", () => {
  assert.match(bridge, /const EDGE_TTS_VERSION = '7\.4\.2'/);
  assert.match(bridge, /edge-tts==\$\{EDGE_TTS_VERSION\}/);
  assert.match(bridge, /importlib\.metadata\.version\("edge-tts"\)/);
  assert.match(bridge, /pip', 'install', '--upgrade', '--no-cache-dir'/);
});

test("TTS request fails closed when the pinned dependency cannot be installed or verified", () => {
  const gateIndex = bridge.indexOf("if (!edgeTtsReady)");
  const errorResponseIndex = bridge.indexOf("sendJson(res, 503", gateIndex);
  const spawnIndex = bridge.indexOf("const proc = spawn(pythonBin, args", gateIndex);

  assert.ok(gateIndex >= 0, "TTS handler must check ensureEdgeTts result");
  assert.ok(errorResponseIndex > gateIndex, "TTS handler must return a clear service error");
  assert.ok(spawnIndex > errorResponseIndex, "TTS process must only start after dependency verification");
});
