'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const home = fs.mkdtempSync(path.join(os.tmpdir(), 'content-studio-project-metadata-'));
process.env.HOME = home;
const { readWorkspaceProject, writeWorkspaceProject, createWorkspace, deleteWorkspace, listWorkspaces, scanMediaFiles } = require('../android/app/src/main/assets/studio-bridge');

const workspaceName = 'metadata-regression';
const workspaceDir = path.join(home, 'ContentStudio', 'workspaces', workspaceName);
const projectFile = path.join(workspaceDir, 'project.json');

test.beforeEach(() => {
  fs.mkdirSync(workspaceDir, { recursive: true });
  fs.rmSync(projectFile, { force: true });
});

test.afterEach(() => {
  fs.rmSync(workspaceDir, { recursive: true, force: true });
});

test.after(() => {
  fs.rmSync(home, { recursive: true, force: true });
});


test('internal attachment storage is not exposed as a workspace or project media source', () => {
  const workspacesRoot = path.join(home, 'ContentStudio', 'workspaces');
  const internalDir = path.join(workspacesRoot, '_attachments');
  fs.mkdirSync(internalDir, { recursive: true });
  fs.writeFileSync(path.join(internalDir, 'upload_123.jpg'), Buffer.from([0xff, 0xd8, 0xff]));

  try {
    const names = listWorkspaces().map((item) => item.name);
    assert.deepEqual(names, [workspaceName]);
    const media = scanMediaFiles('');
    assert.equal(media.some((item) => item.project === '_attachments'), false);
    assert.equal(media.some((item) => item.name === 'upload_123.jpg'), false);
  } finally {
    fs.rmSync(internalDir, { recursive: true, force: true });
  }
});

test('missing project metadata receives defaults through atomic creation', () => {
  const project = readWorkspaceProject(workspaceName);
  assert.equal(project.name, workspaceName);
  assert.equal(project.aspect_ratio, '9:16');
  assert.deepEqual(project.scenes, []);
  assert.deepEqual(JSON.parse(fs.readFileSync(projectFile, 'utf8')), project);
  assert.equal(fs.readdirSync(workspaceDir).some(name => name.endsWith('.tmp')), false);
});

test('corrupt or non-object existing project metadata fails closed without replacement', () => {
  for (const original of ['{"scenes":[', '[]', 'null']) {
    fs.writeFileSync(projectFile, original);
    assert.throws(() => readWorkspaceProject(workspaceName), /Project metadata|Format project metadata/);
    assert.equal(fs.readFileSync(projectFile, 'utf8'), original);
  }
});

test('workspace listing fails closed on corrupt or non-object metadata without replacing it', () => {
  for (const original of ['{"scenes":[', '[]', 'null']) {
    fs.writeFileSync(projectFile, original);
    assert.throws(
      () => listWorkspaces(),
      /Project metadata rusak|Format project metadata tidak valid/,
    );
    const index = require('../android/app/src/main/assets/studio-bridge').getWorkspaceIndexResult();
    assert.equal(index.ok, false);
    assert.equal(index.workspaces, null);
    assert.match(index.error, /project metadata/i);
    assert.equal(fs.readFileSync(projectFile, 'utf8'), original);
  }
});

test('workspace listing uses legacy defaults only when project metadata is genuinely missing', () => {
  const listed = listWorkspaces().find((item) => item.name === workspaceName);
  assert.ok(listed);
  assert.equal(listed.project.name, workspaceName);
  assert.equal(listed.project.aspect_ratio, '9:16');
  assert.deepEqual(listed.project.scenes, []);
  assert.equal(fs.existsSync(projectFile), false);
});

test('project write refuses to overwrite corrupt existing metadata', () => {
  const original = '{"title":"recover me",';
  fs.writeFileSync(projectFile, original);
  assert.throws(() => writeWorkspaceProject(workspaceName, { scenes: [] }), /Project metadata rusak/);
  assert.equal(fs.readFileSync(projectFile, 'utf8'), original);
});

test('project metadata atomic replacement preserves last good file when rename fails', () => {
  const previous = { name: workspaceName, scenes: [{ title: 'last good' }] };
  fs.writeFileSync(projectFile, JSON.stringify(previous));
  const originalRename = fs.renameSync;
  fs.renameSync = function (source, destination) {
    if (destination === projectFile) {
      const error = new Error('simulated project metadata rename failure');
      error.code = 'EIO';
      throw error;
    }
    return originalRename.call(fs, source, destination);
  };
  try {
    assert.throws(() => writeWorkspaceProject(workspaceName, { scenes: [{ title: 'new' }] }), /Gagal menyimpan project metadata secara atomik/);
  } finally {
    fs.renameSync = originalRename;
  }
  assert.deepEqual(JSON.parse(fs.readFileSync(projectFile, 'utf8')), previous);
  assert.deepEqual(fs.readdirSync(workspaceDir), ['project.json']);
});

test('valid project metadata is merged and atomically persisted', () => {
  const project = writeWorkspaceProject(workspaceName, {
    aspect_ratio: '16:9',
    scenes: [{ title: 'A clear scene' }],
    audio: { vo_file: null, bgm_file: null, bgm_volume: 0.2 },
  });
  const saved = JSON.parse(fs.readFileSync(projectFile, 'utf8'));
  assert.equal(saved.name, workspaceName);
  assert.equal(saved.aspect_ratio, '16:9');
  assert.equal(saved.scenes[0].title, 'A clear scene');
  assert.equal(saved.version, 1);
  assert.equal(project.updated_at, saved.updated_at);
});


test('inaccessible project metadata is not treated as a missing legacy file', () => {
  const originalStat = fs.lstatSync;
  fs.lstatSync = function (target, ...args) {
    if (path.resolve(String(target)) === path.resolve(projectFile)) {
      const error = new Error('permission denied for project metadata');
      error.code = 'EACCES';
      throw error;
    }
    return originalStat.call(fs, target, ...args);
  };
  try {
    assert.throws(() => readWorkspaceProject(workspaceName), /tidak dapat diperiksa.*permission denied/);
    assert.throws(() => writeWorkspaceProject(workspaceName, { scenes: [] }), /tidak dapat diperiksa.*permission denied/);
    assert.throws(() => listWorkspaces(), /tidak dapat diperiksa.*permission denied/);
    const index = require('../android/app/src/main/assets/studio-bridge').getWorkspaceIndexResult();
    assert.equal(index.ok, false);
    assert.match(index.error, /permission denied/);
  } finally {
    fs.lstatSync = originalStat;
  }
  assert.equal(fs.existsSync(projectFile), false);
});


test('workspace metadata rejects traversal, alternate separators and symlink directories', () => {
  for (const invalid of ['.', '..', '../outside', 'folder\\\\child']) {
    assert.throws(() => readWorkspaceProject(invalid), /Workspace .* tidak valid/);
    assert.throws(() => writeWorkspaceProject(invalid, { scenes: [] }), /Workspace .* tidak valid/);
  }

  const root = path.dirname(workspaceDir);
  const outside = path.join(home, 'outside-workspace');
  const linked = path.join(root, 'linked-workspace');
  fs.mkdirSync(outside, { recursive: true });
  fs.symlinkSync(outside, linked, 'dir');
  try {
    assert.throws(() => readWorkspaceProject('linked-workspace'), /bukan symlink|symlink/);
    assert.throws(() => writeWorkspaceProject('linked-workspace', { scenes: [] }), /bukan symlink|symlink/);
    assert.equal(fs.existsSync(path.join(outside, 'project.json')), false);
  } finally {
    fs.rmSync(linked, { force: true });
    fs.rmSync(outside, { recursive: true, force: true });
  }
});


test('project metadata symlink is rejected without reading the external target', () => {
  const outside = path.join(home, 'outside-project.json');
  fs.writeFileSync(outside, JSON.stringify({ secret: 'outside' }));
  fs.symlinkSync(outside, projectFile);
  try {
    assert.throws(() => readWorkspaceProject(workspaceName), /symlink/);
    assert.throws(() => writeWorkspaceProject(workspaceName, { scenes: [] }), /symlink/);
    assert.throws(() => listWorkspaces(), /symlink/);
    assert.equal(fs.readFileSync(outside, 'utf8'), JSON.stringify({ secret: 'outside' }));
  } finally {
    fs.rmSync(projectFile, { force: true });
    fs.rmSync(outside, { force: true });
  }
});


test('workspace creation is exclusive and does not overwrite existing project data', () => {
  const original = { name: workspaceName, scenes: [{ title: 'keep me' }] };
  fs.writeFileSync(projectFile, JSON.stringify(original));
  assert.throws(
    () => createWorkspace(workspaceName),
    (error) => error.code === 'WORKSPACE_EXISTS',
  );
  assert.deepEqual(JSON.parse(fs.readFileSync(projectFile, 'utf8')), original);
});

test('workspace creation rejects an existing symlink instead of creating outside it', () => {
  const root = path.dirname(workspaceDir);
  const outside = path.join(home, 'outside-create-workspace');
  const linked = path.join(root, 'linked-create-workspace');
  fs.mkdirSync(outside, { recursive: true });
  fs.symlinkSync(outside, linked, 'dir');
  try {
    assert.throws(() => createWorkspace('linked-create-workspace'));
    assert.deepEqual(fs.readdirSync(outside), []);
  } finally {
    fs.rmSync(linked, { force: true });
    fs.rmSync(outside, { recursive: true, force: true });
  }
});

test('workspace creation persists a new project atomically', () => {
  const created = createWorkspace('new-workspace-atomic');
  try {
    assert.equal(created.name, 'new-workspace-atomic');
    assert.equal(JSON.parse(fs.readFileSync(path.join(created.path, 'project.json'), 'utf8')).name, created.name);
  } finally {
    fs.rmSync(created.path, { recursive: true, force: true });
  }
});


test('workspace deletion remains successful when another workspace has corrupt metadata', async () => {
  const corruptName = 'corrupt-other-workspace';
  const corruptDir = path.join(home, 'ContentStudio', 'workspaces', corruptName);
  fs.mkdirSync(corruptDir, { recursive: true });
  fs.writeFileSync(path.join(corruptDir, 'project.json'), '{"broken":');

  try {
    const result = await deleteWorkspace(workspaceName);
    assert.equal(result.deleted, workspaceName);
    assert.equal(fs.existsSync(workspaceDir), false);
    assert.match(result.workspace_list_error, /project metadata/i);
    assert.equal(result.workspaces, undefined);
  } finally {
    fs.rmSync(corruptDir, { recursive: true, force: true });
  }
});

test('workspace deletion refuses symlink roots and invalid names before touching external data', async () => {
  const root = path.dirname(workspaceDir);
  const outside = path.join(home, 'outside-delete-workspace');
  const linked = path.join(root, 'linked-delete-workspace');
  fs.mkdirSync(outside, { recursive: true });
  fs.writeFileSync(path.join(outside, 'keep.txt'), 'keep');
  fs.symlinkSync(outside, linked, 'dir');
  try {
    await assert.rejects(deleteWorkspace('linked-delete-workspace'), /symlink/);
    await assert.rejects(deleteWorkspace('../outside-delete-workspace'), /tidak valid/);
    assert.equal(fs.readFileSync(path.join(outside, 'keep.txt'), 'utf8'), 'keep');
    assert.equal(fs.lstatSync(linked).isSymbolicLink(), true);
  } finally {
    fs.rmSync(linked, { force: true });
    fs.rmSync(outside, { recursive: true, force: true });
  }
});
