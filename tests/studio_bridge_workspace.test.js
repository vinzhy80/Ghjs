"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const home = fs.mkdtempSync(path.join(os.tmpdir(), "contentstudio-bridge-test-"));
process.env.HOME = home;
const bridge = require("../android/app/src/main/assets/studio-bridge.js");

test("workspace creation persists project metadata", () => {
  const created = bridge.createWorkspace("wildlife_test");
  const projectPath = path.join(home, "ContentStudio", "workspaces", "wildlife_test", "project.json");
  assert.equal(created.name, "wildlife_test");
  assert.equal(fs.existsSync(projectPath), true);
  const project = JSON.parse(fs.readFileSync(projectPath, "utf8"));
  assert.equal(project.name, "wildlife_test");
});

test("workspace creation fails if project metadata cannot be written", () => {
  const workspaceDir = path.join(home, "ContentStudio", "workspaces", "broken_test");
  fs.mkdirSync(path.join(workspaceDir, "project.json"), { recursive: true });
  assert.throws(
    () => bridge.createWorkspace("broken_test"),
    /Gagal menyimpan project\.json/
  );
});

test.after(() => {
  fs.rmSync(home, { recursive: true, force: true });
});
