'use strict';

process.on('uncaughtException', (err) => {
  console.error('[BRIDGE_UNCAUGHT]', err);
});

process.on('unhandledRejection', (reason) => {
  console.error('[BRIDGE_UNHANDLED]', reason);
});

const http = require('http');
const { spawn, execFile } = require('child_process');
const util = require('util');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const execFileAsync = util.promisify(execFile);

const PORT = parseInt(process.env.PORT || '18950', 10);
const HOST = '127.0.0.1';
const { BRIDGE_AUTH_TOKEN, isBridgeRequestAuthorized } = require('./bridge-auth');
const { resolveSafeMediaPath: resolveCanonicalMediaPath, hasSymlinkComponent, openContainedMediaFile, unlinkContainedMediaFile } = require('./media-path');
const { createTrackedRenderJob, updateRenderJobInMemory, recoverRenderJobs } = require('./render-job-store');

const HOME_DIR = process.env.HOME || '/tmp';
const PREFIX_DIR = process.env.PREFIX || '/usr';

const CONTENT_STUDIO_DIR = path.join(HOME_DIR, 'ContentStudio');
const WORKSPACES_DIR = path.join(CONTENT_STUDIO_DIR, 'workspaces');
const SESSIONS_DIR = path.join(HOME_DIR, '.contentstudio', 'sessions');
const DELETED_SESSIONS_DIR = path.join(SESSIONS_DIR, '.deleted');
const STATE_FILE = path.join(HOME_DIR, '.contentstudio', 'state.json');
const RENDER_JOBS_DIR = path.join(HOME_DIR, '.contentstudio', 'render-jobs');
const CHANNELS_FILE = path.join(CONTENT_STUDIO_DIR, 'channels.json');
const PATTERNS_FILE = path.join(CONTENT_STUDIO_DIR, 'patterns.json');
const LIBRARY_DIR = path.join(CONTENT_STUDIO_DIR, 'library');
const LIBRARY_CATEGORIES = ['video', 'audio', 'image', 'other'];
const MEDIA_KEYS_FILE = path.join(CONTENT_STUDIO_DIR, '.cache', 'media_keys.json');
const MAX_JSON_BODY_BYTES = 2 * 1024 * 1024;

const ANTIGRAVITY_BIN = path.join(PREFIX_DIR, 'bin', 'antigravity');
const AUTH_MARKER_FILE = path.join(HOME_DIR, '.antigravity_auth_ok');
const PTY_BRIDGE_PATH = path.join(HOME_DIR, 'pty-bridge.py');
const PTY_BRIDGE_FALLBACK = path.join(__dirname, 'pty-bridge.py');

fs.mkdirSync(SESSIONS_DIR, { recursive: true });
fs.mkdirSync(DELETED_SESSIONS_DIR, { recursive: true });
fs.mkdirSync(WORKSPACES_DIR, { recursive: true });
for (const cat of LIBRARY_CATEGORIES) {
  fs.mkdirSync(path.join(LIBRARY_DIR, cat), { recursive: true });
}

// Cleanup legacy sample skills from user storage if present
try {
  const legacyDir = path.join(CONTENT_STUDIO_DIR, '.agents', 'skills', 'hok_insights-director');
  if (fs.existsSync(legacyDir)) {
    fs.rmSync(legacyDir, { recursive: true, force: true });
  }
} catch (e) {
  // Silent catch
}

// Proses chat AKTIF per sesi (sessionId -> ChildProcess). Satu sesi tidak
// pernah mematikan proses sesi lain; /chat/stop wajib menyertakan session_id.
const activeChatProcs = new Map();
const deletedChatSessionIds = new Set();

/** Stop a chat process and await its exit before deleting session/workspace data. */
async function killChatProc(proc) {
  if (!proc) return;
  const waitForChildExit = (ms) => new Promise((resolve) => {
    if (proc.exitCode !== null && proc.exitCode !== undefined || proc.signalCode) return resolve(true);
    let timer;
    const onExit = () => { clearTimeout(timer); resolve(true); };
    proc.once('exit', onExit);
    timer = setTimeout(() => { proc.removeListener('exit', onExit); resolve(false); }, ms);
    if (timer.unref) timer.unref();
  });

  if (proc.pid) {
    // The chat process is detached: its descendants share a process group.
    // Waiting only for the direct ChildProcess 'exit' event is insufficient;
    // a descendant could keep writing workspace files after its parent exits.
    const signalGroup = (name) => {
      try { process.kill(-proc.pid, name); }
      catch (err) {
        if (err && err.code === 'ESRCH') return false;
        throw err;
      }
      return true;
    };
    const waitForGroupExit = async (ms) => {
      const deadline = Date.now() + ms;
      while (Date.now() < deadline) {
        try { process.kill(-proc.pid, 0); }
        catch (err) {
          if (err && err.code === 'ESRCH') return true;
          if (!err || err.code !== 'EPERM') throw err;
        }
        await new Promise((resolve) => setTimeout(resolve, 50));
      }
      try { process.kill(-proc.pid, 0); return false; }
      catch (err) {
        if (err && err.code === 'ESRCH') return true;
        if (err && err.code === 'EPERM') return false;
        throw err;
      }
    };
    signalGroup('SIGTERM');
    if (await waitForGroupExit(1500)) return;
    signalGroup('SIGKILL');
    if (await waitForGroupExit(1500)) return;
    throw new Error('Chat process group did not exit after SIGKILL');
  }

  if (proc.exitCode !== null && proc.exitCode !== undefined || proc.signalCode) return;
  try { proc.kill('SIGTERM'); } catch (err) { if (!err || err.code !== 'ESRCH') throw err; }
  if (await waitForChildExit(1500)) return;
  try { proc.kill('SIGKILL'); } catch (err) { if (!err || err.code !== 'ESRCH') throw err; }
  if (!(await waitForChildExit(1500))) throw new Error('Child process did not exit after SIGKILL');
}

function trackChatProcess(sessionId, proc) {
  const safeId = path.basename(String(sessionId || ''));
  if (!safeId || deletedChatSessionIds.has(safeId) || fs.existsSync(path.join(DELETED_SESSIONS_DIR, safeId))) {
    killChatProc(proc).catch(() => {});
    return false;
  }
  activeChatProcs.set(safeId, proc);
  return true;
}
function cleanupInterruptedRenderOutput(job) {
  killOrphanRenderProcess(job);
  const workspaceRoot = path.resolve(WORKSPACES_DIR, job.workspace);
  try {
    fs.rmSync(path.join(workspaceRoot, '.tmp_render'), { recursive: true, force: true });
  } catch (_) {}
  const pending = String(job.pending_output_file || '');
  if (!pending || path.isAbsolute(pending)) return;
  const target = path.resolve(workspaceRoot, pending);
  if (!target.startsWith(workspaceRoot + path.sep)) return;
  try {
    if (fs.existsSync(target) && fs.statSync(target).isFile()) fs.unlinkSync(target);
  } catch (_) {}
  try {
    const project = readWorkspaceProject(job.workspace);
    if (project.output_file === pending) {
      project.output_file = job.previous_output_file || null;
      writeWorkspaceProject(job.workspace, project);
    }
  } catch (_) {}
}

const renderJobs = recoverRenderJobs(RENDER_JOBS_DIR, cleanupInterruptedRenderOutput);
const renderProcesses = new Map();

function readProcessStartTime(pid, procRoot = '/proc') {
  const numericPid = Number(pid);
  if (!Number.isInteger(numericPid) || numericPid <= 1) return null;
  try {
    const stat = fs.readFileSync(path.join(procRoot, String(numericPid), 'stat'), 'utf8');
    const closeParen = stat.lastIndexOf(')');
    if (closeParen < 0) return null;
    const fields = stat.slice(closeParen + 1).trim().split(/\s+/);
    return fields[19] || null;
  } catch (_) {
    return null;
  }
}

function killOrphanRenderProcess(job, procRoot = '/proc', killFn = process.kill) {
  const pid = Number(job && job.process_pid);
  const expectedStart = String(job && job.process_start_time || '');
  if (!pid || !expectedStart || readProcessStartTime(pid, procRoot) !== expectedStart) return false;
  try {
    if (process.platform === 'win32') killFn(pid, 'SIGKILL');
    else killFn(-pid, 'SIGKILL');
    return true;
  } catch (_) {
    return false;
  }
}

const deletingWorkspaces = new Set();

process.on('exit', () => {
  for (const child of renderProcesses.values()) {
    if (!child || !child.pid) continue;
    try {
      if (process.platform === 'win32') child.kill('SIGKILL');
      else process.kill(-child.pid, 'SIGKILL');
    } catch (_) {}
  }
});

function assertWorkspaceNotRendering(workspaceName, jobs = renderJobs, deleting = deletingWorkspaces) {
  const name = String(workspaceName || '');
  if (deleting.has(name)) {
    const error = new Error('Workspace sedang dihapus. Coba lagi setelah operasi selesai.');
    error.code = 'WORKSPACE_DELETING';
    throw error;
  }
  const job = jobs.get(name);
  if (job && job.status === 'running') {
    const error = new Error('Workspace sedang dirender. Tunggu render selesai sebelum menghapus proyek.');
    error.code = 'RENDER_IN_PROGRESS';
    throw error;
  }
  return true;
}

function getAntigravityEnv(isAuthMode = false) {
  const env = {
    ...process.env,
    HOME: HOME_DIR,
    BRIDGE_PORT: String(PORT),
    XDG_CONFIG_HOME: path.join(HOME_DIR, '.config'),
    XDG_DATA_HOME: path.join(HOME_DIR, '.local', 'share'),
    SSL_CERT_FILE: path.join(PREFIX_DIR, 'etc', 'tls', 'cert.pem'),
    TERM: isAuthMode ? 'xterm-256color' : 'dumb',
    NO_COLOR: isAuthMode ? '0' : '1',
    FORCE_COLOR: '0',
    // Log sub-proses harus langsung terlihat di kartu thinking, tanpa tertahan buffer.
    PYTHONUNBUFFERED: '1',
  };

  // Jangan pasang ANTIGRAVITY_SAFECLIS_SOURCE saat auth mode
  if (isAuthMode) {
    delete env.ANTIGRAVITY_SAFECLIS_SOURCE;
  } else {
    env.ANTIGRAVITY_SAFECLIS_SOURCE = '1';
  }

  return env;
}

function resolvePythonBin() {
  const candidates = [
    path.join(PREFIX_DIR, 'bin', 'python3'),
    path.join(PREFIX_DIR, 'bin', 'python'),
    '/data/user/0/com.agy/files/usr/bin/python3',
    '/data/user/0/com.agy/files/usr/bin/python',
    'python3',
    'python',
  ];
  for (const c of candidates) {
    if (c.startsWith('/') && fs.existsSync(c)) return c;
  }
  return 'python3';
}

function resolvePtyBridge() {
  const candidates = [
    PTY_BRIDGE_PATH,
    PTY_BRIDGE_FALLBACK,
    path.join(HOME_DIR, 'pty-bridge.py'),
    path.join(__dirname, 'pty-bridge.py'),
    '/data/user/0/com.agy/files/pty-bridge.py',
  ];
  for (const c of candidates) {
    if (c && fs.existsSync(c)) return c;
  }
  return null;
}

function stripAnsi(str) {
  if (!str) return '';
  return String(str)
    .replace(/\x1B\[[0-9;?]*[ -/]*[@-~]/g, '')
    .replace(/\x1B[@-Z\\-_]/g, '');
}

function cleanStderr(rawStderr) {
  const clean = stripAnsi(rawStderr || '');
  const lines = clean.split(/\r?\n/);
  const kept = [];

  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed) continue;
    if (trimmed.includes('logging before google.Init')) continue;
    if (trimmed.includes('Initialized Android local timezone')) continue;
    kept.push(trimmed);
  }

  return kept.join('\n').trim();
}

// Nama berkas di dalam workspace ditampilkan relatif (audio/vo.mp3); path lain
// cukup nama berkasnya, agar tidak ada path absolut yang bocor dan tidak ada
// potongan yang salah dibaca sebagai path relatif.
function redactAbsolutePaths(message, wsPath) {
  let out = String(message || '');
  const root = typeof wsPath === 'string' ? wsPath.replace(/\/+$/, '') : '';
  if (root.length > 1 && root.startsWith('/')) {
    out = out.split(`${root}/`).join('');
  }
  return out.replace(/(^|[\s('"=:])\/(?:[^\s'"():,]+\/)*([^\s'"():,]+)/g, '$1…/$2');
}

// Stderr FFmpeg penuh banner build + dump metadata. Klien (kartu error Android)
// hanya butuh penyebab gagalnya, jadi banner dan dump dibuang lalu dipotong.
function cleanFfmpegError(rawStderr, code, wsPath) {
  const clean = stripAnsi(rawStderr || '');
  const noisePatterns = [
    /^ffmpeg version /i,
    /^built with /i,
    /^configuration:/i,
    /^lib(av|sw|post)\w*\s+/i,
    /^(Input|Output) #\d/i,
    /^Stream #\d/i,
    /^(Metadata|Duration|major_brand|minor_version|compatible_brands|handler_name|vendor_id)\s*:/i,
    /^encoder\s*:/i,
  ];

  const kept = [];
  for (const line of clean.split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed) continue;
    if (noisePatterns.some((re) => re.test(trimmed))) continue;
    kept.push(trimmed);
  }

  let message = kept.join('\n').trim();
  if (!message) message = `FFmpeg selesai dengan kode ${code}`;
  if (message.length > 600) message = `${message.slice(0, 600)}...`;
  return redactAbsolutePaths(message, wsPath);
}

function readState() {
  try {
    if (fs.existsSync(STATE_FILE)) {
      return JSON.parse(fs.readFileSync(STATE_FILE, 'utf8'));
    }
  } catch (_) {}
  return { active_session_id: '', active_workspace: '' };
}

function writeState(state) {
  try {
    fs.mkdirSync(path.dirname(STATE_FILE), { recursive: true });
    fs.writeFileSync(STATE_FILE, JSON.stringify(state, null, 2));
  } catch (_) {}
}

function listSessions() {
  fs.mkdirSync(SESSIONS_DIR, { recursive: true });
  const files = fs.readdirSync(SESSIONS_DIR).filter((f) => f.endsWith('.json'));
  const sessions = [];
  for (const f of files) {
    try {
      const data = JSON.parse(fs.readFileSync(path.join(SESSIONS_DIR, f), 'utf8'));
      const count = Array.isArray(data.messages) ? data.messages.length : 0;
      if (count === 0) continue;
      sessions.push({
        id: data.id,
        title: data.title || 'Sesi Baru',
        workspace: data.workspace || '',
        created_at: data.created_at || 0,
        updated_at: data.updated_at || 0,
        message_count: count,
      });
    } catch (_) {}
  }
  sessions.sort((a, b) => (b.updated_at || 0) - (a.updated_at || 0));
  return sessions;
}

function loadSession(id) {
  const safeId = path.basename(String(id || ''));
  if (!safeId) return null;
  const filePath = path.join(SESSIONS_DIR, `${safeId}.json`);
  if (!fs.existsSync(filePath)) return null;
  try {
    return JSON.parse(fs.readFileSync(filePath, 'utf8'));
  } catch (_) {
    return null;
  }
}

function saveSession(session) {
  const rawId = String(session && session.id || '');
  const safeId = path.basename(rawId);
  if (!safeId || safeId !== rawId || safeId === '.' || safeId === '..' ||
      deletedChatSessionIds.has(safeId) ||
      fs.existsSync(path.join(DELETED_SESSIONS_DIR, safeId))) return false;

  fs.mkdirSync(SESSIONS_DIR, { recursive: true, mode: 0o700 });
  const filePath = path.join(SESSIONS_DIR, `${safeId}.json`);
  const tempPath = `${filePath}.${process.pid}.${crypto.randomBytes(6).toString('hex')}.tmp`;
  let fd;
  try {
    fd = fs.openSync(tempPath, 'wx', 0o600);
    fs.writeFileSync(fd, JSON.stringify(session, null, 2), 'utf8');
    fs.fsyncSync(fd);
    fs.closeSync(fd);
    fd = undefined;
    // Recheck the durable tombstone immediately before publishing the new history.
    if (deletedChatSessionIds.has(safeId) ||
        fs.existsSync(path.join(DELETED_SESSIONS_DIR, safeId))) return false;
    fs.renameSync(tempPath, filePath);
    return true;
  } finally {
    if (fd !== undefined) {
      try { fs.closeSync(fd); } catch (_) {}
    }
    try { fs.unlinkSync(tempPath); } catch (_) {}
  }
}

function sessionPersistenceError(cause) {
  const error = new Error('Riwayat sesi gagal disimpan; pesan tidak boleh dianggap tersimpan');
  error.code = 'SESSION_PERSIST_FAILED';
  if (cause) error.cause = cause;
  return error;
}

function appendSessionMessage(session, role, content, meta) {
  const previous = {
    messages: Array.isArray(session.messages) ? session.messages.slice() : [],
    title: session.title,
    updated_at: session.updated_at,
  };
  const message = { role, content, timestamp: Date.now() };
  if (meta !== undefined) message.meta = meta;
  if (!Array.isArray(session.messages)) session.messages = [];
  session.messages.push(message);
  if (role === 'user' && session.title === 'Sesi Baru' && session.messages.length === 1) {
    session.title = String(content || '').slice(0, 45).trim() || 'Sesi Baru';
  }
  session.updated_at = Date.now();
  try {
    if (!saveSession(session)) throw new Error('Sesi telah dihapus atau tidak lagi dapat ditulis');
    return message;
  } catch (error) {
    session.messages = previous.messages;
    session.title = previous.title;
    session.updated_at = previous.updated_at;
    throw sessionPersistenceError(error);
  }
}

async function terminateChatSession(id) {
  const safeId = path.basename(String(id || ''));
  if (!safeId) return false;
  try {
    fs.mkdirSync(DELETED_SESSIONS_DIR, { recursive: true });
    // Durable tombstone prevents an orphaned process from recreating history
    // even if the Bridge process itself restarts before that child exits.
    fs.writeFileSync(path.join(DELETED_SESSIONS_DIR, safeId), String(Date.now()), { flag: 'wx' });
  } catch (err) {
    if (!fs.existsSync(path.join(DELETED_SESSIONS_DIR, safeId))) return false;
  }
  deletedChatSessionIds.add(safeId);
  const proc = activeChatProcs.get(safeId);
  if (proc) {
    try { await killChatProc(proc); } catch (_) { return false; }
    if (activeChatProcs.get(safeId) === proc) activeChatProcs.delete(safeId);
  }
  return true;
}

function createSession(title, workspace = '') {
  const id = `ses_${Date.now()}_${crypto.randomBytes(2).toString('hex')}`;
  const now = Date.now();
  const session = {
    id,
    title: title || 'Sesi Baru',
    workspace: workspace || '',
    created_at: now,
    updated_at: now,
    messages: [],
  };
  try {
    if (!saveSession(session)) throw new Error('Sesi baru tidak dapat disimpan');
  } catch (error) {
    throw sessionPersistenceError(error);
  }
  const st = readState();
  st.active_session_id = id;
  if (workspace) {
    st.active_workspace = workspace;
  }
  writeState(st);
  return session;
}

function ensureActiveSession(workspace = '') {
  const st = readState();
  if (st.active_session_id) {
    const existing = loadSession(st.active_session_id);
    if (existing) {
      if (workspace && !existing.workspace) {
        existing.workspace = workspace;
        try {
          if (!saveSession(existing)) throw new Error('Sesi aktif tidak dapat disimpan');
        } catch (error) {
          throw sessionPersistenceError(error);
        }
      }
      return existing;
    }
  }
  const all = listSessions();
  if (all.length > 0) {
    const first = loadSession(all[0].id);
    if (first) {
      st.active_session_id = first.id;
      writeState(st);
      return first;
    }
  }
  return createSession('Sesi Baru', workspace);
}

function sendJson(res, statusCode, data) {
  const body = JSON.stringify(data);
  res.writeHead(statusCode, {
    'Content-Type': 'application/json; charset=utf-8',
    'Content-Length': Buffer.byteLength(body),
  });
  res.end(body);
}

function bodyTooLargeError() {
  const error = new Error('Body terlalu besar');
  error.code = 'BODY_TOO_LARGE';
  error.statusCode = 413;
  return error;
}

function bodyErrorStatus(error, fallback = 400) {
  return error && error.code === 'BODY_TOO_LARGE' ? 413 : fallback;
}

function sendJsonBodyError(res, error, payload, fallbackStatus = 400) {
  const tooLarge = error && error.code === 'BODY_TOO_LARGE';
  return sendJson(res, tooLarge ? 413 : fallbackStatus, {
    ...payload,
    error: tooLarge ? 'Body terlalu besar' : (payload.error || 'JSON tidak valid'),
  });
}

function rejectJsonBodyReadFailure(res, error) {
  if (!error || !['BODY_TOO_LARGE', 'INVALID_CONTENT_LENGTH', 'REQUEST_ABORTED'].includes(error.code)) {
    return false;
  }
  sendJsonBodyError(res, error, { status: 'error', error: 'JSON request tidak valid' });
  return true;
}

function readJsonBody(req, maxBytes = MAX_JSON_BODY_BYTES) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let totalBytes = 0;
    let overflow = false;
    let settled = false;

    const fail = (error) => {
      if (settled) return;
      settled = true;
      reject(error);
    };

    // Reject a declared oversized request before buffering its body. Keep the
    // request flowing and discard subsequent chunks so the handler can return
    // a deterministic 413 without retaining attacker-controlled data.
    const contentLength = req.headers && req.headers['content-length'];
    if (contentLength !== undefined) {
      const declared = String(contentLength).trim();
      if (!/^\d+$/.test(declared) || !Number.isSafeInteger(Number(declared))) {
        overflow = true;
        fail(Object.assign(new Error('Content-Length tidak valid'), { code: 'INVALID_CONTENT_LENGTH' }));
      } else if (Number(declared) > maxBytes) {
        overflow = true;
        fail(bodyTooLargeError());
      }
    }

    req.on('data', (chunk) => {
      if (overflow || settled) return;
      const buffer = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk);
      totalBytes += buffer.length;
      if (totalBytes > maxBytes) {
        overflow = true;
        chunks.length = 0;
        totalBytes = 0;
        fail(bodyTooLargeError());
        return;
      }
      chunks.push(buffer);
    });

    req.on('end', () => {
      if (overflow || settled) return;
      settled = true;
      if (totalBytes === 0) {
        resolve({});
        return;
      }
      try {
        const raw = Buffer.concat(chunks, totalBytes).toString('utf8');
        resolve(raw.trim() ? JSON.parse(raw) : {});
      } catch (error) {
        reject(error);
      }
    });

    req.on('error', fail);
    req.on('aborted', () => {
      fail(Object.assign(new Error('Request dibatalkan sebelum selesai'), { code: 'REQUEST_ABORTED' }));
    });
  });
}

// ── Workspace & File Management ─────────────────────────────────────────────

function countFilesRecursive(dir) {
  let count = 0;
  let latestMtime = 0;
  if (!fs.existsSync(dir)) return { count, latestMtime };

  try {
    const entries = fs.readdirSync(dir, { withFileTypes: true });
    for (const ent of entries) {
      const full = path.join(dir, ent.name);
      if (ent.isDirectory()) {
        const sub = countFilesRecursive(full);
        count += sub.count;
        if (sub.latestMtime > latestMtime) latestMtime = sub.latestMtime;
      } else if (ent.isFile()) {
        count++;
        try {
          const st = fs.statSync(full);
          if (st.mtimeMs > latestMtime) latestMtime = st.mtimeMs;
        } catch (_) {}
      }
    }
  } catch (_) {}

  return { count, latestMtime };
}

// ── Living Patterns ─────────────────────────────────────────────────────────

const DEFAULT_PATTERNS = [
  {
    id: 'fast-hook-twist',
    name: 'Fast Hook-Twist',
    aspect_ratio: '9:16',
    beats_count: 4,
    total_duration: 13.0,
    beats: [
      { role: 'Hook', duration: 2.5 },
      { role: 'Setup', duration: 4.0 },
      { role: 'Twist', duration: 4.0 },
      { role: 'Close', duration: 2.5 },
    ],
  },
  {
    id: 'visual-breather',
    name: 'Visual Breather',
    aspect_ratio: '9:16',
    beats_count: 4,
    total_duration: 16.0,
    beats: [
      { role: 'Open Visual', duration: 5.0 },
      { role: 'Short Beat', duration: 3.0 },
      { role: 'Main Visual', duration: 4.5 },
      { role: 'Outro', duration: 3.5 },
    ],
  },
  {
    id: '3-beat-breakdown',
    name: '3-Beat Breakdown',
    aspect_ratio: '9:16',
    beats_count: 5,
    total_duration: 17.0,
    beats: [
      { role: 'Hook', duration: 2.5 },
      { role: 'Point 1', duration: 4.0 },
      { role: 'Point 2', duration: 4.0 },
      { role: 'Point 3', duration: 4.0 },
      { role: 'Wrap', duration: 2.5 },
    ],
  },
];

function createPersistentStoreError(code, label, filePath, cause) {
  const detail = cause && cause.message ? cause.message : String(cause || 'unknown error');
  const error = new Error(`${label} gagal dibaca/disimpan: ${detail}`);
  error.code = code;
  error.cause = cause;
  error.file = filePath;
  return error;
}

function readPersistentJsonArray(filePath, label) {
  const noFollow = fs.constants && fs.constants.O_NOFOLLOW;
  if (typeof noFollow !== 'number') {
    throw createPersistentStoreError(
      'PERSISTENCE_READ_FAILED',
      label,
      filePath,
      new Error('Platform tidak mendukung pembukaan file tanpa mengikuti symlink'),
    );
  }

  let fd = null;
  try {
    fd = fs.openSync(filePath, fs.constants.O_RDONLY | noFollow);
    if (!fs.fstatSync(fd).isFile()) {
      throw new Error('Data persisten bukan file reguler');
    }
    const parsed = JSON.parse(fs.readFileSync(fd, 'utf8'));
    if (!Array.isArray(parsed) || parsed.some((item) =>
      !item || typeof item !== 'object' || Array.isArray(item)
    )) {
      throw new Error('Format harus berupa daftar object JSON');
    }
    return parsed;
  } catch (cause) {
    if (cause && cause.code === 'ENOENT') return null;
    throw createPersistentStoreError('PERSISTENCE_READ_FAILED', label, filePath, cause);
  } finally {
    if (fd !== null) {
      try { fs.closeSync(fd); } catch (_) {}
    }
  }
}

function writePersistentJsonArray(filePath, label, list) {
  if (!Array.isArray(list) || list.some((item) =>
    !item || typeof item !== 'object' || Array.isArray(item)
  )) {
    throw new TypeError(`${label} harus berupa daftar object`);
  }

  const directory = path.dirname(filePath);
  const tempPath = `${filePath}.${process.pid}.${crypto.randomBytes(6).toString('hex')}.tmp`;
  let fd = null;
  try {
    fs.mkdirSync(directory, { recursive: true });
    fd = fs.openSync(tempPath, 'wx', 0o600);
    fs.writeFileSync(fd, JSON.stringify(list, null, 2), 'utf8');
    fs.fsyncSync(fd);
    fs.closeSync(fd);
    fd = null;
    fs.renameSync(tempPath, filePath);

    // Directory fsync is best-effort on Android filesystems; the file itself
    // has already been flushed before the atomic rename.
    let dirFd = null;
    try {
      dirFd = fs.openSync(directory, fs.constants.O_RDONLY);
      fs.fsyncSync(dirFd);
    } catch (_) {
      // Some Android filesystems do not support directory fsync.
    } finally {
      if (dirFd !== null) {
        try { fs.closeSync(dirFd); } catch (_) {}
      }
    }
  } catch (cause) {
    if (fd !== null) {
      try { fs.closeSync(fd); } catch (_) {}
    }
    try { fs.unlinkSync(tempPath); } catch (_) {}
    throw createPersistentStoreError('PERSISTENCE_WRITE_FAILED', label, filePath, cause);
  }
}

function readPatterns() {
  let data = readPersistentJsonArray(PATTERNS_FILE, 'Daftar pola ritme');
  if (data === null) {
    data = DEFAULT_PATTERNS.map((pattern) => ({ ...pattern, beats: pattern.beats.map((beat) => ({ ...beat })) }));
    writePersistentJsonArray(PATTERNS_FILE, 'Daftar pola ritme', data);
  }

  return data.map((pattern) => {
    const beats = Array.isArray(pattern.beats) ? pattern.beats : [];
    if (beats.some((beat) => !beat || typeof beat !== 'object' || Array.isArray(beat))) {
      throw createPersistentStoreError(
        'PERSISTENCE_READ_FAILED',
        'Daftar pola ritme',
        PATTERNS_FILE,
        new Error('Format beat pola tidak valid'),
      );
    }
    const totalDur = beats.reduce((sum, beat) => sum + (parseFloat(beat.duration) || 0), 0);
    return {
      id: pattern.id,
      name: pattern.name || 'Pola Ritme',
      aspect_ratio: pattern.aspect_ratio || '9:16',
      beats_count: beats.length,
      total_duration: parseFloat(totalDur.toFixed(1)),
      beats,
    };
  });
}

function writePatterns(list) {
  writePersistentJsonArray(PATTERNS_FILE, 'Daftar pola ritme', list);
}

function createPattern(data) {
  const name = String(data.name || '').trim();
  if (!name) {
    throw new Error('Nama pola tidak boleh kosong');
  }
  const patterns = readPatterns();
  const id = `pat_${Date.now()}_${crypto.randomBytes(2).toString('hex')}`;
  const beats = Array.isArray(data.beats)
    ? data.beats.map((b, idx) => ({
        role: String(b.role || `Beat ${idx + 1}`).trim(),
        duration: Math.max(0.5, parseFloat(b.duration) || 3.0),
      }))
    : [];
  const totalDur = beats.reduce((sum, b) => sum + b.duration, 0);
  const newPat = {
    id,
    name,
    aspect_ratio: data.aspect_ratio === '16:9' ? '16:9' : '9:16',
    beats_count: beats.length,
    total_duration: parseFloat(totalDur.toFixed(1)),
    beats,
  };
  patterns.push(newPat);
  writePatterns(patterns);
  return newPat;
}

// ── Cross-Session Project & Global Memory ────────────────────────────────────

function getMemoryFilePath(project) {
  if (project) {
    const cleanP = path.basename(String(project).trim());
    return path.join(WORKSPACES_DIR, cleanP, 'memory.json');
  }
  return path.join(CONTENT_STUDIO_DIR, '.cache', 'user_preferences.json');
}

function readMemory(project) {
  const filePath = getMemoryFilePath(project);
  return readPersistentJsonArray(filePath, 'Memori lintas-sesi') || [];
}

function writeMemory(project, list) {
  const filePath = getMemoryFilePath(project);
  writePersistentJsonArray(filePath, 'Memori lintas-sesi', list);
}

function deletePattern(id) {
  const patterns = readPatterns();
  const filtered = patterns.filter((p) => p.id !== id);
  if (filtered.length === patterns.length) {
    throw new Error(`Pola "${id}" tidak ditemukan`);
  }
  writePatterns(filtered);
  return { deleted: id };
}

function saveWorkspaceAsPattern(wsName, body) {
  const cleanWs = path.basename(wsName);
  const proj = readWorkspaceProject(cleanWs);
  const scenes = Array.isArray(proj.scenes) ? proj.scenes : [];
  if (scenes.length === 0) {
    throw new Error('Project belum memiliki adegan untuk disimpan sebagai pola');
  }

  // Wajib STRIP: narration, prompt, visual_file (ambil murni beat_role & duration)
  const beats = scenes.map((s, idx) => ({
    role: String(s.beat_role || s.title || `Beat ${idx + 1}`).trim(),
    duration: Math.max(0.5, parseFloat(s.duration) || 3.0),
  }));

  const patName = String((body && body.name) ? body.name : `${proj.name || cleanWs} Pattern`).trim();
  return createPattern({
    name: patName,
    aspect_ratio: proj.aspect_ratio || '9:16',
    beats,
  });
}

function applyPatternToWorkspace(wsName, body) {
  const cleanWs = path.basename(wsName);
  const proj = readWorkspaceProject(cleanWs);
  let targetBeats = [];

  if (body && Array.isArray(body.beats) && body.beats.length > 0) {
    targetBeats = body.beats;
  } else if (body && body.pattern_id) {
    const patterns = readPatterns();
    const found = patterns.find((p) => p.id === body.pattern_id);
    if (!found) throw new Error(`Pola dengan ID "${body.pattern_id}" tidak ditemukan`);
    targetBeats = found.beats;
  } else {
    throw new Error('Pattern ID atau beats wajib disertakan');
  }

  if (!Array.isArray(proj.scenes)) {
    proj.scenes = [];
  }

  // Menerapkan susunan durasi & beat_role tanpa merusak naskah/aset yang sudah ada
  for (let i = 0; i < targetBeats.length; i++) {
    const beat = targetBeats[i];
    const dur = Math.max(0.5, parseFloat(beat.duration) || 3.0);
    const role = String(beat.role || `Beat ${i + 1}`).trim();

    if (proj.scenes[i]) {
      proj.scenes[i].beat_role = role;
      proj.scenes[i].duration = dur;
      if (!proj.scenes[i].title) {
        proj.scenes[i].title = role;
      }
    } else {
      proj.scenes.push({
        id: `sc_${Date.now()}_${i + 1}`,
        title: role,
        beat_role: role,
        duration: dur,
        narration: '',
        visual_file: null,
        transition: 'none',
      });
    }
  }

  writeWorkspaceProject(cleanWs, proj);
  return proj;
}

// ── Channel Hub & DNA Evolution ─────────────────────────────────────────────

const DEFAULT_VOICE_PROFILE = {
  voice: 'en-US-BrianMultilingualNeural',
  rate: '+0%',
  pitch: '+0Hz',
  master_preset: 'natural',
};

function normalizeVoiceProfile(vp, fallback) {
  const base = fallback || DEFAULT_VOICE_PROFILE;
  const src = (vp && typeof vp === 'object') ? vp : {};
  return {
    voice: String(src.voice || base.voice || DEFAULT_VOICE_PROFILE.voice).trim(),
    rate: String(src.rate || base.rate || DEFAULT_VOICE_PROFILE.rate).trim(),
    pitch: String(src.pitch || base.pitch || DEFAULT_VOICE_PROFILE.pitch).trim(),
    master_preset: String(src.master_preset || base.master_preset || DEFAULT_VOICE_PROFILE.master_preset).trim(),
  };
}

function readChannels() {
  const data = readPersistentJsonArray(CHANNELS_FILE, 'Daftar channel') || [];
  return data.map((channel) => {
    if (!channel.dna || typeof channel.dna !== 'object' || Array.isArray(channel.dna)) {
      channel.dna = {
        learned_traits: [],
        reference_notes: channel.style_notes || '',
        avg_scene_duration: 3.5,
        style_summary: channel.tone || '',
        voice_profile: { ...DEFAULT_VOICE_PROFILE },
      };
    } else {
      if (!Array.isArray(channel.dna.learned_traits)) channel.dna.learned_traits = [];
      if (typeof channel.dna.reference_notes !== 'string') channel.dna.reference_notes = '';
      if (typeof channel.dna.avg_scene_duration !== 'number') channel.dna.avg_scene_duration = 3.5;
      if (typeof channel.dna.style_summary !== 'string') channel.dna.style_summary = '';
      channel.dna.voice_profile = normalizeVoiceProfile(channel.dna.voice_profile);
    }
    return channel;
  });
}

function writeChannels(list) {
  writePersistentJsonArray(CHANNELS_FILE, 'Daftar channel', list);
}

function createChannel(data) {
  const name = String(data.name || '').trim();
  if (!name) {
    throw new Error('Nama channel tidak boleh kosong');
  }
  const channels = readChannels();
  const id = `chan_${Date.now()}_${crypto.randomBytes(2).toString('hex')}`;
  const newChan = {
    id,
    name,
    niche: String(data.niche || '').trim(),
    target_audience: String(data.target_audience || '').trim(),
    aspect_ratio: data.aspect_ratio === '16:9' ? '16:9' : '9:16',
    tone: String(data.tone || '').trim(),
    visual_rules: String(data.visual_rules || data.visualRules || data.style_notes || '').trim(),
    subtitle_style: String(data.subtitle_style || data.subtitleStyle || '').trim(),
    style_notes: String(data.style_notes || data.visual_rules || '').trim(),
    dna: {
      learned_traits: Array.isArray(data.dna && data.dna.learned_traits) ? data.dna.learned_traits : [],
      reference_notes: String((data.dna && data.dna.reference_notes) || data.reference_notes || data.style_notes || '').trim(),
      avg_scene_duration: typeof (data.dna && data.dna.avg_scene_duration) === 'number' ? data.dna.avg_scene_duration : 3.5,
      style_summary: String((data.dna && data.dna.style_summary) || data.tone || '').trim(),
      voice_profile: normalizeVoiceProfile(data.dna && data.dna.voice_profile),
    },
    created_at: Date.now(),
  };
  channels.push(newChan);
  writeChannels(channels);
  return newChan;
}

function updateChannel(id, data) {
  const channels = readChannels();
  const idx = channels.findIndex((c) => c.id === id);
  if (idx === -1) {
    throw new Error(`Channel "${id}" tidak ditemukan`);
  }
  const existing = channels[idx];
  const updated = {
    ...existing,
    name: data.name !== undefined ? String(data.name).trim() : existing.name,
    niche: data.niche !== undefined ? String(data.niche).trim() : existing.niche,
    target_audience: data.target_audience !== undefined ? String(data.target_audience).trim() : existing.target_audience,
    aspect_ratio: data.aspect_ratio === '16:9' ? '16:9' : (data.aspect_ratio === '9:16' ? '9:16' : existing.aspect_ratio),
    tone: data.tone !== undefined ? String(data.tone).trim() : existing.tone,
    visual_rules: data.visual_rules !== undefined ? String(data.visual_rules).trim() : (data.visualRules !== undefined ? String(data.visualRules).trim() : existing.visual_rules || existing.style_notes || ''),
    subtitle_style: data.subtitle_style !== undefined ? String(data.subtitle_style).trim() : (data.subtitleStyle !== undefined ? String(data.subtitleStyle).trim() : existing.subtitle_style || ''),
    style_notes: data.style_notes !== undefined ? String(data.style_notes).trim() : (data.visual_rules !== undefined ? String(data.visual_rules).trim() : existing.style_notes || ''),
    dna: {
      learned_traits: Array.isArray(data.dna && data.dna.learned_traits) ? data.dna.learned_traits : (existing.dna && existing.dna.learned_traits ? existing.dna.learned_traits : []),
      reference_notes: String((data.dna && data.dna.reference_notes) || (existing.dna && existing.dna.reference_notes) || '').trim(),
      avg_scene_duration: typeof (data.dna && data.dna.avg_scene_duration) === 'number' ? data.dna.avg_scene_duration : (existing.dna && typeof existing.dna.avg_scene_duration === 'number' ? existing.dna.avg_scene_duration : 3.5),
      style_summary: String((data.dna && data.dna.style_summary) || (existing.dna && existing.dna.style_summary) || '').trim(),
      voice_profile: normalizeVoiceProfile(data.dna && data.dna.voice_profile, existing.dna && existing.dna.voice_profile),
    },
    updated_at: Date.now(),
  };
  channels[idx] = updated;
  writeChannels(channels);
  return updated;
}

function deleteChannel(id) {
  const channels = readChannels();
  const filtered = channels.filter((c) => c.id !== id);
  if (filtered.length === channels.length) {
    throw new Error(`Channel "${id}" tidak ditemukan`);
  }
  writeChannels(filtered);
  return { deleted: id };
}

function localHeuristicDnaExtraction(referenceText) {
  const text = String(referenceText || '').trim();
  const lower = text.toLowerCase();

  let avgDur = 3.5;
  if (lower.includes('short') || lower.includes('tiktok') || lower.includes('reels') || lower.includes('cepat') || lower.includes('fast')) {
    avgDur = 2.8;
  } else if (lower.includes('panjang') || lower.includes('tutorial') || lower.includes('dokumenter') || lower.includes('deep dive') || lower.includes('explainer')) {
    avgDur = 4.8;
  }

  const traits = [];
  if (lower.includes('hook') || lower.includes('pancing')) {
    traits.push('Hook tajam dan visual punch dalam 3 detik awal');
  } else {
    traits.push('Pembuka langsung to-the-point tanpa intro panjang');
  }

  if (lower.includes('cepat') || lower.includes('dinamis') || lower.includes('ritme')) {
    traits.push('Pacing dinamis dengan pergantian visual setiap 2-3 detik');
  } else {
    traits.push('Pacing teratur menyesuaikan penekanan kata kunci naskah');
  }

  if (lower.includes('sub') || lower.includes('teks') || lower.includes('caption')) {
    traits.push('Tipografi tegas di area tengah bawah dengan penekanan kata');
  } else {
    traits.push('Visual bersih fokus pada kontras subjek utama');
  }

  const summary = text.length > 120 ? text.slice(0, 117) + '...' : (text || 'Gaya konten dinamis');

  return {
    style_summary: summary,
    reference_notes: text.slice(0, 1000),
    avg_scene_duration: avgDur,
    learned_traits: traits,
  };
}

async function extractChannelDna(channelId, refText) {
  const channels = readChannels();
  const chan = channels.find((c) => c.id === channelId);
  if (!chan) throw new Error(`Channel "${channelId}" tidak ditemukan`);

  const text = String(refText || '').trim();
  if (!text) throw new Error('Teks referensi tidak boleh kosong');

  let extracted = null;

  if (fs.existsSync(ANTIGRAVITY_BIN)) {
    try {
      const prompt = `Analisis teks referensi ini dan berikan ringkasan DNA gaya konten dalam format JSON murni:
{
  "style_summary": "1 kalimat ringkasan gaya",
  "reference_notes": "catatan referensi",
  "avg_scene_duration": 3.2,
  "learned_traits": ["trait visual", "trait tempo", "trait audio"]
}
HANYA kembalikan JSON tanpa markdown.
Teks referensi:
${text.slice(0, 2000)}`;

      const { stdout } = await new Promise((resolve, reject) => {
        let p = null;
        const timer = setTimeout(() => {
          if (p) try { p.kill('SIGTERM'); } catch (_) {}
          reject(new Error('Timeout'));
        }, 25000);

        try {
          p = spawn(ANTIGRAVITY_BIN, ['--dangerously-skip-permissions', '-p', prompt], {
            env: getAntigravityEnv(false),
            cwd: HOME_DIR,
          });
          let out = '';
          p.stdout.on('data', (d) => { out += d.toString('utf8'); });
          p.on('close', (code) => {
            clearTimeout(timer);
            if (code === 0) resolve({ stdout: out });
            else reject(new Error(`Antigravity exit code ${code}`));
          });
          p.on('error', (err) => {
            clearTimeout(timer);
            reject(err);
          });
        } catch (e) {
          clearTimeout(timer);
          reject(e);
        }
      });

      const cleanJson = stripAnsi(stdout).replace(/```json/g, '').replace(/```/g, '').trim();
      const match = cleanJson.match(/\{[\s\S]*\}/);
      if (match) {
        extracted = JSON.parse(match[0]);
      }
    } catch (_) {}
  }

  if (!extracted) {
    extracted = localHeuristicDnaExtraction(text);
  }

  if (!chan.dna) {
    chan.dna = { learned_traits: [], reference_notes: '', avg_scene_duration: 3.5, style_summary: '' };
  }
  chan.dna.reference_notes = extracted.reference_notes || text.slice(0, 1000);
  chan.dna.style_summary = extracted.style_summary || chan.dna.style_summary || '';
  chan.dna.avg_scene_duration = typeof extracted.avg_scene_duration === 'number' ? extracted.avg_scene_duration : 3.5;
  if (Array.isArray(extracted.learned_traits)) {
    for (const t of extracted.learned_traits) {
      if (t && !chan.dna.learned_traits.includes(t)) {
        chan.dna.learned_traits.push(t);
      }
    }
  }

  writeChannels(channels);
  return chan;
}

function promoteWorkspaceDna(wsName) {
  const cleanWs = path.basename(wsName);
  const proj = readWorkspaceProject(cleanWs);
  if (!proj) throw new Error(`Workspace "${cleanWs}" tidak ditemukan`);

  const channels = readChannels();
  let chan = proj.channel_id ? channels.find((c) => c.id === proj.channel_id) : null;
  if (!chan && channels.length > 0) {
    chan = channels[0];
    proj.channel_id = chan.id;
    writeWorkspaceProject(cleanWs, proj);
  }
  if (!chan) throw new Error('Belum ada channel untuk menampung DNA proyek ini');

  if (!chan.dna) {
    chan.dna = { learned_traits: [], reference_notes: '', avg_scene_duration: 3.5, style_summary: '' };
  }

  const scenes = Array.isArray(proj.scenes) ? proj.scenes : [];
  const count = scenes.length;
  const totalDur = scenes.reduce((sum, s) => sum + (parseFloat(s.duration) || 0), 0);
  const avgDur = count > 0 ? parseFloat((totalDur / count).toFixed(1)) : 3.5;
  const roles = scenes.map((s) => s.beat_role || 'Beat').join(' -> ');
  const trait = `Pola ${count} adegan (ritme rata-rata ${avgDur}s): ${roles.slice(0, 90)}`;

  if (!chan.dna.learned_traits.includes(trait)) {
    chan.dna.learned_traits.unshift(trait);
  }
  chan.dna.avg_scene_duration = avgDur;
  writeChannels(channels);

  return { channel: chan, dna: chan.dna, learned_trait: trait, avg_scene_duration: avgDur };
}

async function syncVoDuration(wsName) {
  const cleanWs = path.basename(wsName);
  const proj = readWorkspaceProject(cleanWs);
  if (!proj) throw new Error(`Workspace "${cleanWs}" tidak ditemukan`);

  const wsPath = path.join(WORKSPACES_DIR, cleanWs);
  let voPath = (proj.audio && proj.audio.vo_file) ? proj.audio.vo_file : null;
  if (voPath && !path.isAbsolute(voPath)) {
    voPath = path.join(wsPath, voPath);
  }

  if (!voPath || !fs.existsSync(voPath)) {
    const candidates = [
      path.join(wsPath, 'voiceover.m4a'),
      path.join(wsPath, 'voiceover.mp3'),
      path.join(wsPath, 'voiceover.wav'),
      path.join(wsPath, 'audio', 'voiceover.m4a'),
      path.join(wsPath, 'audio', 'voiceover.mp3'),
    ];
    for (const cand of candidates) {
      if (fs.existsSync(cand) && fs.statSync(cand).isFile()) {
        voPath = cand;
        proj.audio = proj.audio || {};
        proj.audio.vo_file = path.relative(wsPath, cand);
        break;
      }
    }
    if (!voPath || !fs.existsSync(voPath)) {
      const audioSub = path.join(wsPath, 'audio');
      if (fs.existsSync(audioSub)) {
        const audioFiles = fs.readdirSync(audioSub)
          .filter((f) => ['.mp3', '.m4a', '.wav', '.aac'].includes(path.extname(f).toLowerCase()))
          .sort((a, b) => fs.statSync(path.join(audioSub, b)).mtimeMs - fs.statSync(path.join(audioSub, a)).mtimeMs);
        if (audioFiles.length > 0) {
          voPath = path.join(audioSub, audioFiles[0]);
          proj.audio = proj.audio || {};
          proj.audio.vo_file = path.join('audio', audioFiles[0]);
        }
      }
    }
  }

  if (!voPath || !fs.existsSync(voPath)) {
    throw new Error('Belum ada file rekaman VO di audio project atau direktori workspace');
  }

  const ffprobeBin = fs.existsSync(path.join(PREFIX_DIR, 'bin', 'ffprobe')) ? path.join(PREFIX_DIR, 'bin', 'ffprobe') : 'ffprobe';
  let totalVoSec = 0;
  try {
    const { stdout } = await execFileAsync(ffprobeBin, [
      '-v', 'error',
      '-show_entries', 'format=duration',
      '-of', 'default=noprint_wrappers=1:nokey=1',
      voPath,
    ]);
    totalVoSec = Math.max(1.0, parseFloat(stdout.trim()) || 0);
  } catch (probeErr) {
    throw new Error(`Gagal membaca durasi audio VO: ${probeErr.message}`);
  }

  if (totalVoSec <= 0) {
    throw new Error('Durasi file VO tidak valid atau kosong');
  }

  const scenes = Array.isArray(proj.scenes) ? proj.scenes : [];
  if (scenes.length === 0) {
    return { status: 'ok', total_duration: totalVoSec, scenes: [] };
  }

  const wordCounts = scenes.map((sc) => {
    const text = String(sc.narration || sc.text || '').trim();
    if (!text) return 0;
    return text.split(/\s+/).filter(Boolean).length;
  });
  const totalWords = wordCounts.reduce((a, b) => a + b, 0);

  if (totalWords > 0) {
    let accumulated = 0;
    for (let i = 0; i < scenes.length; i++) {
      if (i === scenes.length - 1) {
        const remaining = Math.max(1.0, parseFloat((totalVoSec - accumulated).toFixed(1)));
        scenes[i].duration = remaining;
      } else {
        const ratio = wordCounts[i] > 0 ? (wordCounts[i] / totalWords) : (1 / (totalWords * 2));
        const dur = Math.max(1.0, parseFloat((ratio * totalVoSec).toFixed(1)));
        scenes[i].duration = dur;
        accumulated += dur;
      }
    }
  } else {
    const perScene = Math.max(1.0, parseFloat((totalVoSec / scenes.length).toFixed(1)));
    let accumulated = 0;
    for (let i = 0; i < scenes.length; i++) {
      if (i === scenes.length - 1) {
        scenes[i].duration = Math.max(1.0, parseFloat((totalVoSec - accumulated).toFixed(1)));
      } else {
        scenes[i].duration = perScene;
        accumulated += perScene;
      }
    }
  }

  writeWorkspaceProject(cleanWs, proj);
  return { status: 'ok', total_duration: totalVoSec, audio_duration: totalVoSec, scenes: proj.scenes };
}

function buildLocalPublishKitFallback(cleanWs, proj, scriptContent, chan) {
  const scenes = Array.isArray(proj.scenes) ? proj.scenes : [];
  const firstNarration = scenes.map((s) => String(s.narration || s.text || '').trim()).find(Boolean) || '';
  const baseTitle = (proj.title || proj.name || cleanWs || 'Video Project').trim();
  let title = baseTitle;
  if (firstNarration) {
    const firstSentence = firstNarration.split(/[.!?]/)[0].trim();
    if (firstSentence.length >= 12 && firstSentence.length <= 75) {
      title = firstSentence;
    } else if (firstSentence.length > 75) {
      title = firstSentence.slice(0, 72) + '...';
    }
  }
  const allNarration = scenes.map((s) => String(s.narration || s.text || '').trim()).filter(Boolean).join(' ');
  const bodyText = (scriptContent || allNarration || baseTitle).trim();
  const description = bodyText.length > 350 ? bodyText.slice(0, 347) + '...' : bodyText;

  const stopWords = new Set(['yang', 'dan', 'di', 'ke', 'dari', 'ini', 'itu', 'untuk', 'dengan', 'pada', 'adalah', 'atau', 'juga', 'the', 'and', 'for', 'with', 'this', 'that', 'from', 'into', 'your']);
  const words = (title + ' ' + bodyText + ' ' + ((chan && chan.name) || ''))
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, ' ')
    .split(/\s+/)
    .filter((w) => w.length >= 4 && !stopWords.has(w));
  const uniqueTags = [];
  for (const w of words) {
    const tag = '#' + w;
    if (!uniqueTags.includes(tag)) {
      uniqueTags.push(tag);
      if (uniqueTags.length >= 8) break;
    }
  }
  if (uniqueTags.length === 0) {
    uniqueTags.push('#shorts', '#reels', '#contentstudio');
  }
  return {
    title,
    description: description || `${title}`,
    tags: uniqueTags.join(' '),
  };
}

async function generatePublishKit(wsName) {
  const cleanWs = path.basename(wsName);
  const wsPath = path.join(WORKSPACES_DIR, cleanWs);
  const proj = readWorkspaceProject(cleanWs);
  if (!proj) throw new Error(`Workspace "${cleanWs}" tidak ditemukan`);

  const scriptPath = path.join(wsPath, 'scripts', 'main.txt');
  let scriptContent = '';
  if (fs.existsSync(scriptPath)) {
    try { scriptContent = fs.readFileSync(scriptPath, 'utf8').trim(); } catch (_) {}
  }

  const scenes = Array.isArray(proj.scenes) ? proj.scenes : [];
  const scenesNarration = scenes.map((s, idx) => `Scene ${idx + 1}: ${(s.narration || s.text || '').trim()}`).filter((l) => !l.endsWith(':')).join('\n');
  const combinedText = (scriptContent || scenesNarration || proj.title || cleanWs).slice(0, 2500);

  const channels = readChannels();
  const chan = proj.channel_id ? channels.find((c) => c.id === proj.channel_id) : null;
  const dnaSummary = chan && chan.dna ? (chan.dna.style_summary || '') : '';

  let kit = null;
  if (fs.existsSync(ANTIGRAVITY_BIN) && combinedText.trim()) {
    try {
      const prompt = `Buatkan metadata publikasi sosial media (Title yang menarik, Description singkat padat, dan Tags/Hashtags relevan) berdasarkan naskah proyek ini.
${dnaSummary ? 'Gaya Channel: ' + dnaSummary : ''}
Naskah/Proyek:
${combinedText}

Kembalikan HANYA JSON murni tanpa markdown:
{
  "title": "Judul video maksimal 70 karakter",
  "description": "Deskripsi 2-3 kalimat yang kuat",
  "tags": "#tag1 #tag2 #tag3 #tag4 #tag5"
}`;
      const { stdout } = await new Promise((resolve, reject) => {
        let p = null;
        const timer = setTimeout(() => {
          if (p) try { p.kill('SIGTERM'); } catch (_) {}
          reject(new Error('Timeout'));
        }, 25000);
        try {
          p = spawn(ANTIGRAVITY_BIN, ['--dangerously-skip-permissions', '-p', prompt], {
            env: getAntigravityEnv(false),
            cwd: HOME_DIR,
          });
          let out = '';
          p.stdout.on('data', (d) => { out += d.toString('utf8'); });
          p.on('close', (code) => {
            clearTimeout(timer);
            if (code === 0) resolve({ stdout: out });
            else reject(new Error(`Exit ${code}`));
          });
          p.on('error', (err) => {
            clearTimeout(timer);
            reject(err);
          });
        } catch (e) {
          clearTimeout(timer);
          reject(e);
        }
      });
      const cleanJson = stripAnsi(stdout).replace(/```json/g, '').replace(/```/g, '').trim();
      const match = cleanJson.match(/\{[\s\S]*\}/);
      if (match) {
        const parsed = JSON.parse(match[0]);
        if (parsed && (parsed.title || parsed.description)) {
          kit = {
            title: String(parsed.title || proj.title || cleanWs).trim(),
            description: String(parsed.description || '').trim(),
            tags: Array.isArray(parsed.tags) ? parsed.tags.join(' ') : String(parsed.tags || '').trim(),
          };
        }
      }
    } catch (_) {}
  }

  if (!kit) {
    kit = buildLocalPublishKitFallback(cleanWs, proj, scriptContent, chan);
  }

  kit.updated_at = Date.now();
  proj.publish_kit = kit;
  writeWorkspaceProject(cleanWs, proj);
  return kit;
}

// ── Workspace & Project Management ──────────────────────────────────────────

function projectMetadataExists(projPath) {
  try {
    const stat = fs.lstatSync(projPath);
    if (stat.isSymbolicLink() || !stat.isFile()) {
      throw new Error('Project metadata harus berupa file reguler, bukan symlink atau direktori');
    }
    return true;
  } catch (error) {
    if (error && error.code === 'ENOENT') return false;
    throw new Error(`Project metadata tidak dapat diperiksa: ${projPath} (${error.message || error})`);
  }
}

function validateWorkspaceName(wsName) {
  const name = String(wsName || '').trim();
  if (!name || name === '.' || name === '..' || name.includes('/') || name.includes('\\') ||
      /[\u0000-\u001f\u007f]/.test(name) || path.basename(name) !== name) {
    throw new Error(`Workspace "${wsName}" tidak valid`);
  }
  return name;
}

function requireWorkspaceDirectory(wsPath, wsName) {
  let stat;
  try {
    stat = fs.lstatSync(wsPath);
  } catch (error) {
    if (error && error.code === 'ENOENT') throw new Error(`Workspace "${wsName}" tidak ditemukan`);
    throw new Error(`Workspace "${wsName}" tidak dapat diakses: ${error.message || error}`);
  }
  if (stat.isSymbolicLink() || !stat.isDirectory()) {
    throw new Error(`Workspace "${wsName}" harus berupa direktori lokal, bukan symlink`);
  }
  const root = fs.realpathSync(WORKSPACES_DIR);
  const actual = fs.realpathSync(wsPath);
  if (path.dirname(actual) !== root) throw new Error(`Workspace "${wsName}" berada di luar direktori workspace`);
}

function readProjectMetadataFile(projPath) {
  let parsed;
  let fd = null;
  try {
    if (typeof fs.constants.O_NOFOLLOW !== 'number') {
      throw new Error('Platform tidak mendukung pembukaan metadata tanpa mengikuti symlink');
    }
    fd = fs.openSync(projPath, fs.constants.O_RDONLY | fs.constants.O_NOFOLLOW);
    const stat = fs.fstatSync(fd);
    if (!stat.isFile()) throw new Error('Project metadata bukan file reguler');
    parsed = JSON.parse(fs.readFileSync(fd, 'utf8'));
  } catch (err) {
    throw new Error(`Project metadata rusak/tidak dapat dibaca: ${projPath} (${err.message})`);
  } finally {
    if (fd !== null) {
      try { fs.closeSync(fd); } catch (_) {}
    }
  }
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
    throw new Error(`Format project metadata tidak valid (harus object JSON): ${projPath}`);
  }
  return parsed;
}

function atomicWriteProjectMetadata(projPath, data) {
  const tempPath = `${projPath}.${process.pid}.${crypto.randomBytes(6).toString('hex')}.tmp`;
  let fd = null;
  try {
    const serialized = JSON.stringify(data, null, 2);
    fd = fs.openSync(tempPath, 'wx', 0o600);
    fs.writeFileSync(fd, serialized, 'utf8');
    fs.fsyncSync(fd);
    fs.closeSync(fd);
    fd = null;
    fs.renameSync(tempPath, projPath);
  } catch (err) {
    if (fd !== null) {
      try { fs.closeSync(fd); } catch (_) {}
    }
    try { fs.unlinkSync(tempPath); } catch (_) {}
    throw new Error(`Gagal menyimpan project metadata secara atomik: ${err.message}`);
  }
}

function readWorkspaceProject(wsName) {
  const cleanName = validateWorkspaceName(wsName);
  const wsPath = path.join(WORKSPACES_DIR, cleanName);
  requireWorkspaceDirectory(wsPath, wsName);
  const projPath = path.join(wsPath, 'project.json');
  if (projectMetadataExists(projPath)) {
    const parsed = readProjectMetadataFile(projPath);
    if (!parsed.version) parsed.version = 1;
    if (!parsed.name && parsed.title) parsed.name = parsed.title;
    if (!parsed.aspect_ratio) parsed.aspect_ratio = '9:16';
    if (!parsed.stage) parsed.stage = 'script';
    if (!Array.isArray(parsed.scenes)) parsed.scenes = [];
    if (!parsed.audio) parsed.audio = { vo_file: null, bgm_file: null, bgm_volume: 0.18 };
    return parsed;
  }
  const defProj = {
    version: 1,
    name: cleanName,
    channel_id: null,
    aspect_ratio: '9:16',
    stage: 'script',
    scenes: [],
    audio: { vo_file: null, bgm_file: null, bgm_volume: 0.18 },
    output_file: null,
    updated_at: new Date().toISOString(),
  };
  atomicWriteProjectMetadata(projPath, defProj);
  return defProj;
}

function writeWorkspaceProject(wsName, projectData) {
  const cleanName = validateWorkspaceName(wsName);
  const wsPath = path.join(WORKSPACES_DIR, cleanName);
  requireWorkspaceDirectory(wsPath, wsName);
  if (!projectData || typeof projectData !== 'object' || Array.isArray(projectData)) {
    throw new TypeError('Project metadata harus berupa object JSON');
  }
  const projPath = path.join(wsPath, 'project.json');
  const current = projectMetadataExists(projPath) ? readProjectMetadataFile(projPath) : {};
  const merged = {
    version: 1,
    name: cleanName,
    channel_id: null,
    aspect_ratio: '9:16',
    stage: 'script',
    scenes: [],
    audio: { vo_file: null, bgm_file: null, bgm_volume: 0.18 },
    output_file: null,
    ...current,
    ...projectData,
    name: cleanName,
    updated_at: new Date().toISOString(),
  };
  atomicWriteProjectMetadata(projPath, merged);
  return merged;
}

// ── Asset Library ───────────────────────────────────────────────────────────

function listLibraryAssets(filterCategory = null) {
  const result = [];
  const categories = filterCategory && LIBRARY_CATEGORIES.includes(filterCategory)
    ? [filterCategory]
    : LIBRARY_CATEGORIES;

  for (const cat of categories) {
    const dir = path.join(LIBRARY_DIR, cat);
    if (!fs.existsSync(dir)) continue;
    try {
      const files = fs.readdirSync(dir, { withFileTypes: true });
      for (const f of files) {
        if (!f.isFile()) continue;
        const full = path.join(dir, f.name);
        try {
          const st = fs.statSync(full);
          result.push({
            name: f.name,
            category: cat,
            size: st.size,
            mtime: st.mtimeMs,
            path: full,
            rel_path: `library/${cat}/${f.name}`,
          });
        } catch (_) {}
      }
    } catch (_) {}
  }
  result.sort((a, b) => b.mtime - a.mtime);
  return result;
}

function deleteLibraryAsset(category, fileName) {
  const safeCat = path.basename(String(category || ''));
  const safeName = path.basename(String(fileName || ''));
  if (!safeCat || !safeName || !LIBRARY_CATEGORIES.includes(safeCat)) {
    throw new Error('Kategori atau nama file library tidak valid');
  }
  const target = path.join(LIBRARY_DIR, safeCat, safeName);
  if (!fs.existsSync(target)) {
    throw new Error(`File "${safeName}" tidak ditemukan di library/${safeCat}`);
  }
  fs.unlinkSync(target);
  return { deleted: safeName, category: safeCat };
}

function copyLibraryAssetToWorkspace(category, fileName, wsName, targetDir = null) {
  const safeCat = path.basename(String(category || ''));
  const safeName = path.basename(String(fileName || ''));
  const cleanWs = path.basename(String(wsName || ''));

  if (!safeCat || !LIBRARY_CATEGORIES.includes(safeCat)) throw new Error('Kategori library tidak valid');
  if (!safeName) throw new Error('Nama file library tidak valid');
  if (!cleanWs) throw new Error('Workspace belum ditentukan');
  const wsPath = path.join(WORKSPACES_DIR, cleanWs);
  if (!fs.existsSync(wsPath)) throw new Error(`Workspace "${cleanWs}" tidak ditemukan`);

  const srcFile = path.join(LIBRARY_DIR, safeCat, safeName);
  if (!fs.existsSync(srcFile) || !fs.statSync(srcFile).isFile()) throw new Error(`File library "${safeName}" tidak ditemukan`);

  const sub = targetDir || (safeCat === 'audio' ? 'audio' : 'assets');
  const destDir = path.join(wsPath, sub);
  fs.mkdirSync(destDir, { recursive: true });

  let finalName = safeName;
  let destFile = path.join(destDir, finalName);
  if (fs.existsSync(destFile)) {
    const ext = path.extname(safeName);
    const base = path.basename(safeName, ext);
    let counter = 1;
    while (fs.existsSync(path.join(destDir, `${base}_${counter}${ext}`))) {
      counter++;
    }
    finalName = `${base}_${counter}${ext}`;
    destFile = path.join(destDir, finalName);
  }

  fs.copyFileSync(srcFile, destFile);
  return {
    copied: finalName,
    filename: finalName,
    name: finalName,
    original_name: safeName,
    source: srcFile,
    target: destFile,
    workspace: cleanWs,
    rel_path: `${sub}/${finalName}`,
  };
}

function listWorkspaces() {
  fs.mkdirSync(WORKSPACES_DIR, { recursive: true });
  const entries = fs.readdirSync(WORKSPACES_DIR, { withFileTypes: true });
  const list = [];

  for (const ent of entries) {
    if (!ent.isDirectory() || INTERNAL_WORKSPACE_DIRS.has(ent.name)) continue;
    const wsName = ent.name;
    const wsPath = path.join(WORKSPACES_DIR, wsName);
    const { count, latestMtime } = countFilesRecursive(wsPath);

    let dirMtime = 0;
    try {
      dirMtime = fs.statSync(wsPath).mtimeMs;
    } catch (_) {}

    const projPath = path.join(wsPath, 'project.json');
    const project = projectMetadataExists(projPath)
      ? readProjectMetadataFile(projPath)
      : null;

    list.push({
      name: wsName,
      path: wsPath,
      files_count: count,
      updated_at: Math.max(dirMtime, latestMtime),
      project: project || {
        version: 1,
        name: wsName,
        channel_id: null,
        aspect_ratio: '9:16',
        stage: 'script',
        scenes: [],
        audio: { vo_file: null, bgm_file: null, bgm_volume: 0.18 },
        output_file: null,
        updated_at: new Date().toISOString(),
      },
    });
  }

  list.sort((a, b) => b.updated_at - a.updated_at);
  return list;
}

function getWorkspaceIndexResult() {
  try {
    return { ok: true, workspaces: listWorkspaces(), error: null };
  } catch (error) {
    return {
      ok: false,
      workspaces: null,
      error: error && error.message ? error.message : 'Daftar workspace tidak dapat dibaca',
    };
  }
}

function createWorkspace(rawName, channelId = null) {
  const cleanName = String(rawName || '')
    .trim()
    .replace(/[^a-zA-Z0-9_-]/g, '_');

  if (!cleanName || cleanName.length > 80) {
    throw new Error('Nama workspace tidak valid');
  }
  assertWorkspaceNotRendering(cleanName);

  fs.mkdirSync(CONTENT_STUDIO_DIR, { recursive: true });
  const contentRootStat = fs.lstatSync(CONTENT_STUDIO_DIR);
  if (contentRootStat.isSymbolicLink() || !contentRootStat.isDirectory()) {
    throw new Error('Root ContentStudio harus berupa direktori lokal');
  }
  fs.mkdirSync(WORKSPACES_DIR, { recursive: true });
  const rootStat = fs.lstatSync(WORKSPACES_DIR);
  if (rootStat.isSymbolicLink() || !rootStat.isDirectory()) {
    throw new Error('Root workspace harus berupa direktori lokal');
  }

  const wsPath = path.join(WORKSPACES_DIR, cleanName);
  try {
    fs.lstatSync(wsPath);
    const conflict = new Error(`Workspace "${cleanName}" sudah ada; pembukaan workspace tidak boleh mereset project`);
    conflict.code = 'WORKSPACE_EXISTS';
    throw conflict;
  } catch (error) {
    if (error && error.code !== 'ENOENT') throw error;
  }

  const subdirs = ['scripts', 'assets', 'audio', 'output'];
  let created = false;
  try {
    fs.mkdirSync(wsPath);
    created = true;
    for (const sub of subdirs) {
      const subPath = path.join(wsPath, sub);
      try {
        fs.mkdirSync(subPath);
      } catch (error) {
        if (!error || error.code !== 'EEXIST') throw error;
        const stat = fs.lstatSync(subPath);
        if (stat.isSymbolicLink() || !stat.isDirectory()) {
          throw new Error(`Workspace subfolder "${sub}" harus berupa direktori lokal`);
        }
      }
    }

    let aspectRatio = '9:16';
    let matchedChannelId = null;
    if (channelId) {
      const channels = readChannels();
      const chan = channels.find((c) => c.id === channelId);
      if (chan) {
        matchedChannelId = chan.id;
        aspectRatio = chan.aspect_ratio || '9:16';
      }
    }

    const proj = {
      version: 1,
      name: cleanName,
      channel_id: matchedChannelId,
      aspect_ratio: aspectRatio,
      stage: 'script',
      scenes: [],
      audio: {
        vo_file: null,
        bgm_file: null,
        bgm_volume: 0.18,
      },
      output_file: null,
      updated_at: new Date().toISOString(),
    };
    atomicWriteProjectMetadata(path.join(wsPath, 'project.json'), proj);

    return {
      name: cleanName,
      path: wsPath,
      subdirs,
      project: proj,
    };
  } catch (error) {
    if (created) {
      try { fs.rmSync(wsPath, { recursive: true, force: true }); } catch (_) {}
    }
    throw error;
  }
}

async function deleteWorkspace(rawName) {
  const cleanName = validateWorkspaceName(rawName).trim();
  assertWorkspaceNotRendering(cleanName);

  const rootStat = fs.lstatSync(WORKSPACES_DIR);
  if (rootStat.isSymbolicLink() || !rootStat.isDirectory()) {
    throw new Error('Root workspace harus berupa direktori lokal');
  }
  const wsPath = path.join(WORKSPACES_DIR, cleanName);
  let workspaceExists = false;
  try {
    requireWorkspaceDirectory(wsPath, cleanName);
    workspaceExists = true;
  } catch (error) {
    if (!error || !/tidak ditemukan/.test(error.message || '')) throw error;
  }

  deletingWorkspaces.add(cleanName);
  try {
    const removedSessionIds = new Set();
    // Bersihkan entri terkait di library/topic_history.json
    const topicPath = path.join(LIBRARY_DIR, 'topic_history.json');
    if (fs.existsSync(topicPath)) {
      try {
        const rawTopics = JSON.parse(fs.readFileSync(topicPath, 'utf8'));
        if (Array.isArray(rawTopics)) {
          const filtered = rawTopics.filter(t => (t.project || t.workspace) !== cleanName);
          fs.writeFileSync(topicPath, JSON.stringify(filtered, null, 2), 'utf8');
        } else if (rawTopics && Array.isArray(rawTopics.history)) {
          rawTopics.history = rawTopics.history.filter(t => (t.project || t.workspace) !== cleanName);
          fs.writeFileSync(topicPath, JSON.stringify(rawTopics, null, 2), 'utf8');
        }
      } catch (_) {}
    }
  
    // Tombstone and stop workspace-linked chats before deleting their history.
    if (fs.existsSync(SESSIONS_DIR)) {
      const sessionFiles = fs.readdirSync(SESSIONS_DIR);
      for (const sf of sessionFiles) {
        if (!sf.endsWith('.json')) continue;
        const sfPath = path.join(SESSIONS_DIR, sf);
        let sess;
        try {
          sess = JSON.parse(fs.readFileSync(sfPath, 'utf8'));
        } catch (_) {
          continue;
        }
        if (sess.workspace === cleanName) {
          const sessionId = sess.id || path.basename(sf, '.json');
          if (!(await terminateChatSession(sessionId))) {
            throw new Error('Tidak dapat mengamankan penghapusan sesi workspace');
          }
          removedSessionIds.add(sessionId);
          fs.unlinkSync(sfPath);
        }
      }
    }
  
    // Stop workspace-linked chat writers before removing their files.
    if (workspaceExists) {
      fs.rmSync(wsPath, { recursive: true, force: true });
    }
  
    const st = readState();
    let stateChanged = false;
    if (st.active_workspace === cleanName) {
      st.active_workspace = '';
      stateChanged = true;
    }
    if (removedSessionIds.has(st.active_session_id)) {
      st.active_session_id = '';
      stateChanged = true;
    }
    if (stateChanged) writeState(st);
    const result = { deleted: cleanName };
    try {
      result.workspaces = listWorkspaces();
    } catch (error) {
      // Deletion has already completed. Do not report it as a failed delete
      // merely because a different workspace has unreadable metadata.
      result.workspace_list_error = error && error.message
        ? error.message
        : 'Workspace berhasil dihapus, tetapi daftar workspace perlu dimuat ulang';
    }
    return result;
  } finally {
    deletingWorkspaces.delete(cleanName);
  }
}

function scanWorkspaceFiles(wsName) {
  const cleanName = path.basename(String(wsName || ''));
  const wsPath = path.join(WORKSPACES_DIR, cleanName);

  if (!cleanName || !fs.existsSync(wsPath) || !fs.statSync(wsPath).isDirectory()) {
    return null;
  }

  const result = [];

  function walk(currentDir) {
    let entries = [];
    try {
      entries = fs.readdirSync(currentDir, { withFileTypes: true });
    } catch (_) {
      return;
    }

    for (const ent of entries) {
      if (ent.name.startsWith('.')) continue;
      const full = path.join(currentDir, ent.name);
      const rel = path.relative(wsPath, full);

      if (ent.isDirectory()) {
        walk(full);
      } else if (ent.isFile()) {
        let size = 0;
        let mtime = 0;
        try {
          const st = fs.statSync(full);
          size = st.size;
          mtime = st.mtimeMs;
        } catch (_) {}

        let category = 'other';
        const lowerRel = rel.toLowerCase();
        if (lowerRel.startsWith('scripts/') || lowerRel.endsWith('.py') || lowerRel.endsWith('.sh') || lowerRel.endsWith('.json')) {
          category = 'scripts';
        } else if (lowerRel.startsWith('audio/') || lowerRel.endsWith('.m4a') || lowerRel.endsWith('.mp3') || lowerRel.endsWith('.wav') || lowerRel.endsWith('.aac')) {
          category = 'audio';
        } else if (lowerRel.startsWith('output/')) {
          category = 'output';
        } else if (lowerRel.startsWith('assets/') || lowerRel.endsWith('.mp4') || lowerRel.endsWith('.jpg') || lowerRel.endsWith('.jpeg') || lowerRel.endsWith('.png') || lowerRel.endsWith('.webp')) {
          category = 'assets';
        }

        result.push({
          name: ent.name,
          rel_path: rel,
          size,
          category,
          updated_at: mtime,
        });
      }
    }
  }

  walk(wsPath);
  result.sort((a, b) => b.updated_at - a.updated_at);
  return result;
}


// ── Media Indexer & Streamer (V3.5) ─────────────────────────────────────────
const MEDIA_EXT = new Set(['.mp4','.mov','.webm','.jpg','.jpeg','.png','.webp','.mp3','.wav','.m4a']);
const DOC_EXT = new Set(['.txt','.json','.srt','.ass','.md']);

function mediaTypeForExt(ext) {
  ext = ext.toLowerCase();
  if (['.mp4','.mov','.webm'].includes(ext)) return 'video';
  if (['.jpg','.jpeg','.png','.webp'].includes(ext)) return 'image';
  if (['.mp3','.wav','.m4a'].includes(ext)) return 'audio';
  if (DOC_EXT.has(ext)) return 'doc';
  return null;
}

function mediaCategoryForRel(rel) {
  const lower = rel.toLowerCase();
  if (lower.includes('/renders/') || lower.startsWith('renders/')) return 'render';
  if (lower.includes('/scenes/') || lower.startsWith('scenes/')) return 'scene';
  if (lower.includes('/audio/') || lower.startsWith('audio/')) return 'audio';
  if (lower.includes('/assets/') || lower.startsWith('assets/')) return 'asset';
  if (DOC_EXT.has(path.extname(lower))) return 'doc';
  return 'asset';
}

// Prioritas saat ada salinan identik (nama + ukuran sama) di subfolder berbeda.
function mediaCategoryPriority(category) {
  if (category === 'render') return 0;
  if (category === 'scene') return 1;
  if (category === 'asset') return 2;
  if (category === 'audio') return 3;
  return 4;
}

const INTERNAL_WORKSPACE_DIRS = new Set(['_attachments']);
const IGNORED_MEDIA_DIRS = new Set(['tmp', '__pycache__', 'qa_frames', 'thumbs']);
const THUMB_DIR = path.join(CONTENT_STUDIO_DIR, '.cache', 'thumbs');
const thumbInflight = new Map();
const MEDIA_DELETE_ROOTS = ['workspaces', 'library', 'assets'];

function scanMediaFiles(projectFilter) {
  const items = [];
  const cleanProject = projectFilter ? path.basename(String(projectFilter).trim()) : '';
  const roots = [];

  // Global library/media
  roots.push({ base: LIBRARY_DIR, project: '', rootLabel: 'library' });
  // Global assets
  roots.push({ base: path.join(CONTENT_STUDIO_DIR, 'assets'), project: '', rootLabel: 'assets' });

  // Workspaces
  if (fs.existsSync(WORKSPACES_DIR)) {
    const wsEntries = fs.readdirSync(WORKSPACES_DIR, { withFileTypes: true });
    for (const ent of wsEntries) {
      if (!ent.isDirectory() || INTERNAL_WORKSPACE_DIRS.has(ent.name)) continue;
      const wsName = ent.name;
      if (cleanProject && wsName !== cleanProject) continue;
      const wsPath = path.join(WORKSPACES_DIR, wsName);
      roots.push({ base: wsPath, project: wsName, rootLabel: 'workspace' });
    }
  }

  for (const root of roots) {
    if (!fs.existsSync(root.base) || !fs.statSync(root.base).isDirectory()) continue;
    walkMedia(root.base, root.base, root.project, items);
  }

  // Deduplikasi: satu item per path kanonik, lalu buang salinan identik
  // (nama + ukuran sama persis) dalam scope proyek yang sama, dengan
  // prioritas renders/ > scenes/ > assets/.
  const seenPaths = new Set();
  const bySignature = new Map();
  for (const item of items) {
    if (seenPaths.has(item.relativePath)) continue;
    seenPaths.add(item.relativePath);
    const signature = `${item.project}|${item.name}|${item.sizeBytes}`;
    const prev = bySignature.get(signature);
    if (!prev) {
      bySignature.set(signature, item);
      continue;
    }
    const prevRank = mediaCategoryPriority(prev.category);
    const nextRank = mediaCategoryPriority(item.category);
    if (nextRank < prevRank || (nextRank === prevRank && item.updatedAt > prev.updatedAt)) {
      bySignature.set(signature, item);
    }
  }

  // Sort newest first
  const deduped = Array.from(bySignature.values());
  deduped.sort((a, b) => b.updatedAt - a.updatedAt);
  return deduped;
}

function walkMedia(currentDir, baseDir, project, items) {
  let entries = [];
  try { entries = fs.readdirSync(currentDir, { withFileTypes: true }); } catch (_) { return; }
  for (const ent of entries) {
    if (ent.name.startsWith('.')) continue;
    const full = path.join(currentDir, ent.name);
    if (ent.isDirectory()) {
      if (IGNORED_MEDIA_DIRS.has(ent.name.toLowerCase())) continue;
      walkMedia(full, baseDir, project, items);
    } else if (ent.isFile()) {
      const ext = path.extname(ent.name).toLowerCase();
      const type = mediaTypeForExt(ext);
      if (!type) continue;
      let stat = null;
      try { stat = fs.statSync(full); } catch (_) { continue; }
      const rel = path.relative(baseDir, full).replace(/\\/g, '/');
      // Build a project-scoped relative path for stream: root-relative under ContentStudio? We'll store absolute-ish relative.
      // Stream path should be relative to CONTENT_STUDIO_DIR when possible, else relative to HOME? We'll store path relative to CONTENT_STUDIO_DIR if inside; otherwise relative to HOME_DIR.
      let streamRel = full;
      if (full.startsWith(CONTENT_STUDIO_DIR + path.sep)) {
        streamRel = path.relative(CONTENT_STUDIO_DIR, full).replace(/\\/g, '/');
      } else if (full.startsWith(HOME_DIR + path.sep)) {
        streamRel = path.relative(HOME_DIR, full).replace(/\\/g, '/');
      } else {
        streamRel = full.replace(/\\/g, '/');
      }
      const id = crypto.createHash('md5').update(full).digest('hex');
      const streamUrl = '/api/media/stream?path=' + encodeURIComponent(streamRel);
      items.push({
        id,
        name: ent.name,
        type,
        category: mediaCategoryForRel(rel),
        project: project || '',
        relativePath: streamRel,
        sizeBytes: stat.size,
        updatedAt: stat.mtimeMs,
        streamUrl,
        thumbUrl: type === 'video'
          ? '/api/media/thumb?path=' + encodeURIComponent(streamRel)
          : (type === 'image' ? streamUrl : ''),
      });
    }
  }
}

function resolveSafeMediaPath(relPath) {
  return resolveCanonicalMediaPath(relPath, [CONTENT_STUDIO_DIR, HOME_DIR]);
}

function buildGalleryTree() {
  const MEDIA_EXTS = new Set(['.mp4', '.mov', '.mkv', '.jpg', '.jpeg', '.png', '.webp', '.mp3', '.wav', '.m4a']);
  const VIDEO_EXTS = new Set(['.mp4', '.mov', '.mkv']);
  const AUDIO_EXTS = new Set(['.mp3', '.wav', '.m4a']);
  const IMAGE_EXTS = new Set(['.jpg', '.jpeg', '.png', '.webp']);
  const JUNK_DIRS = new Set(['_attachments', 'cache', 'tmp', 'temp', 'segments', 'contact_sheet', '.git', '__pycache__']);
  const RAW_SUBDIRS = new Set(['assets', 'raw', 'clips', 'audio', 'images']);
  const FINISHED_SUBDIRS = new Set(['output', 'exports', 'final', 'renders']);

  function getMediaType(ext) {
    if (VIDEO_EXTS.has(ext)) return 'video';
    if (AUDIO_EXTS.has(ext)) return 'audio';
    if (IMAGE_EXTS.has(ext)) return 'image';
    return null;
  }

  function isJunkFile(fname) {
    const lower = fname.toLowerCase();
    if (lower.startsWith('seg_') || lower.startsWith('temp_') || lower.startsWith('thumb_') || lower.startsWith('preview_tmp') || lower.startsWith('.')) {
      return true;
    }
    const ext = path.extname(lower);
    if (!MEDIA_EXTS.has(ext)) return true;
    return false;
  }

  function readGalleryDir(dir) {
    try {
      return fs.readdirSync(dir, { withFileTypes: true });
    } catch (error) {
      if (error && error.code === 'ENOENT') return [];
      throw new Error(`Gallery scan failed for ${dir}: ${error.message || error}`);
    }
  }

  function statGalleryFile(file) {
    try {
      return fs.statSync(file);
    } catch (error) {
      if (error && error.code === 'ENOENT') return null;
      throw new Error(`Gallery metadata failed for ${file}: ${error.message || error}`);
    }
  }

  const projects = [];

  {
    const wsEntries = readGalleryDir(WORKSPACES_DIR);
    for (const we of wsEntries) {
      if (!we.isDirectory()) continue;
      if (we.name.startsWith('.') || INTERNAL_WORKSPACE_DIRS.has(we.name)) continue;
      const projFolder = we.name;
      const projDir = path.join(WORKSPACES_DIR, projFolder);

      let projTitle = projFolder;
      const projJsonPath = path.join(projDir, 'project.json');
      let updatedAt = 0;
      let projectJson;
      try {
        projectJson = fs.readFileSync(projJsonPath, 'utf8');
      } catch (error) {
        if (!error || error.code !== 'ENOENT') {
          throw new Error(`Gallery project metadata read failed for ${projJsonPath}: ${error.message || error}`);
        }
      }
      if (projectJson !== undefined) {
        try {
          const pj = JSON.parse(projectJson);
          projTitle = pj.title || pj.name || projFolder;
          updatedAt = pj.updated_at || pj.updatedAt || 0;
        } catch (_) {
          // A malformed project title falls back to the directory name; media scanning continues.
        }
      }
      const projectStat = statGalleryFile(projDir);
      if (!projectStat) continue;
      if (!updatedAt) updatedAt = projectStat.mtimeMs;

      const finished = [];
      const raw = [];

      function scanDir(dir, relPath) {
        const entries = readGalleryDir(dir);
        for (const ent of entries) {
          if (ent.name.startsWith('.')) continue;
          const full = path.join(dir, ent.name);
          const entRel = relPath ? `${relPath}/${ent.name}` : ent.name;
          if (ent.isDirectory()) {
            const dirLower = ent.name.toLowerCase();
            if (JUNK_DIRS.has(dirLower)) continue;
            scanDir(full, entRel);
          } else if (ent.isFile()) {
            if (isJunkFile(ent.name)) continue;
            const ext = path.extname(ent.name).toLowerCase();
            const type = getMediaType(ext);
            if (!type) continue;
            const stat = statGalleryFile(full);
            if (!stat) continue;
            const relToStudio = path.relative(CONTENT_STUDIO_DIR, full).replace(/\\/g, '/');
            const streamUrl = `/api/media/stream?path=${encodeURIComponent(relToStudio)}`;
            const thumbUrl = type === 'video'
              ? `/api/media/thumb?path=${encodeURIComponent(relToStudio)}`
              : (type === 'image' ? streamUrl : '');

            const item = {
              id: crypto.createHash('md5').update(full).digest('hex'),
              name: ent.name,
              path: relToStudio,
              fullPath: full,
              type,
              size: stat.size,
              modifiedAt: stat.mtimeMs,
              streamUrl,
              thumbUrl,
            };

            const topDir = entRel.includes('/') ? entRel.split('/')[0].toLowerCase() : '';
            const isFinalNamed = ent.name.toLowerCase().startsWith('final') ||
                                 ent.name.toLowerCase().startsWith('export_') ||
                                 ent.name.toLowerCase().startsWith('render_') ||
                                 ent.name.toLowerCase() === 'final.mp4';
            if (FINISHED_SUBDIRS.has(topDir) || (!topDir && isFinalNamed && type === 'video')) {
              finished.push(item);
            } else {
              raw.push(item);
            }
          }
        }
      }

      scanDir(projDir, '');

      finished.sort((a, b) => b.modifiedAt - a.modifiedAt);
      raw.sort((a, b) => b.modifiedAt - a.modifiedAt);

      const coverThumb = (finished[0] && finished[0].thumbUrl) ||
                         (raw.find(r => r.thumbUrl) && raw.find(r => r.thumbUrl).thumbUrl) ||
                         '';

      projects.push({
        projectId: projFolder,
        projectName: projTitle,
        updatedAt: updatedAt || Date.now(),
        coverThumb,
        finishedCount: finished.length,
        rawCount: raw.length,
        finished,
        raw,
      });
    }
  }

  projects.sort((a, b) => b.updatedAt - a.updatedAt);

  const general = [];
  const libMediaDir = path.join(LIBRARY_DIR, 'media');
  let targetLib = LIBRARY_DIR;
  try {
    if (fs.statSync(libMediaDir).isDirectory()) targetLib = libMediaDir;
  } catch (error) {
    if (!error || error.code !== 'ENOENT') {
      throw new Error(`Gallery library metadata failed for ${libMediaDir}: ${error.message || error}`);
    }
  }
  {
    function scanLib(dir) {
      const entries = readGalleryDir(dir);
      for (const ent of entries) {
        if (ent.name.startsWith('.')) continue;
        const full = path.join(dir, ent.name);
        if (ent.isDirectory()) {
          if (['sessions'].includes(ent.name.toLowerCase())) continue;
          scanLib(full);
        } else if (ent.isFile()) {
          if (isJunkFile(ent.name)) continue;
          const ext = path.extname(ent.name).toLowerCase();
          const type = getMediaType(ext);
          if (!type) continue;
          const stat = statGalleryFile(full);
          if (!stat) continue;
          const relToStudio = path.relative(CONTENT_STUDIO_DIR, full).replace(/\\/g, '/');
          const streamUrl = `/api/media/stream?path=${encodeURIComponent(relToStudio)}`;
          const thumbUrl = type === 'video'
            ? `/api/media/thumb?path=${encodeURIComponent(relToStudio)}`
            : (type === 'image' ? streamUrl : '');
          general.push({
            id: crypto.createHash('md5').update(full).digest('hex'),
            name: ent.name,
            path: relToStudio,
            fullPath: full,
            type,
            size: stat.size,
            modifiedAt: stat.mtimeMs,
            streamUrl,
            thumbUrl,
          });
        }
      }
    }
    scanLib(targetLib);
    general.sort((a, b) => b.modifiedAt - a.modifiedAt);
  }

  return { projects, general };
}

function handleMediaIndex(req, res, urlObj) {
  const tree = buildGalleryTree();
  const flat = [];
  for (const p of tree.projects) {
    for (const f of p.finished) {
      flat.push({
        id: f.id,
        name: f.name,
        type: f.type,
        category: 'render',
        project: p.projectId,
        relativePath: f.path,
        sizeBytes: f.size,
        updatedAt: f.modifiedAt,
        streamUrl: f.streamUrl,
        thumbUrl: f.thumbUrl,
      });
    }
    for (const r of p.raw) {
      flat.push({
        id: r.id,
        name: r.name,
        type: r.type,
        category: 'asset',
        project: p.projectId,
        relativePath: r.path,
        sizeBytes: r.size,
        updatedAt: r.modifiedAt,
        streamUrl: r.streamUrl,
        thumbUrl: r.thumbUrl,
      });
    }
  }
  for (const g of tree.general) {
    flat.push({
      id: g.id,
      name: g.name,
      type: g.type,
      category: 'general',
      project: '',
      relativePath: g.path,
      sizeBytes: g.size,
      updatedAt: g.modifiedAt,
      streamUrl: g.streamUrl,
      thumbUrl: g.thumbUrl,
    });
  }
  return sendJson(res, 200, {
    status: 'ok',
    projects: tree.projects,
    general: tree.general,
    items: flat,
  });
}

function handleMediaIndexSafely(req, res, urlObj) {
  try {
    return handleMediaIndex(req, res, urlObj);
  } catch (error) {
    return sendJson(res, 503, {
      status: 'error',
      code: 'GALLERY_SCAN_FAILED',
      error: error && error.message ? error.message : 'Gallery tidak dapat dipindai',
    });
  }
}

function createPinnedMediaReadStream(fd, options = {}) {
  if (!Number.isInteger(fd) || fd < 0) throw new Error('Invalid pinned media descriptor');
  return fs.createReadStream(null, { ...options, fd, autoClose: true });
}

function handleMediaStream(req, res, urlObj, openedOverride = null) {
  const relPath = urlObj.searchParams.get('path');
  const opened = openedOverride || openContainedMediaFile(relPath, [CONTENT_STUDIO_DIR, HOME_DIR]);
  if (!opened) {
    res.statusCode = 403;
    res.end('Forbidden');
    return;
  }
  const { fd, full, stat } = opened;
  const ext = path.extname(full).toLowerCase();
  const mimeMap = {
    '.mp4': 'video/mp4', '.mov': 'video/quicktime', '.webm': 'video/webm',
    '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp',
    '.mp3': 'audio/mpeg', '.wav': 'audio/wav', '.m4a': 'audio/mp4',
    '.txt': 'text/plain; charset=utf-8', '.json': 'application/json', '.srt': 'text/plain; charset=utf-8',
    '.ass': 'text/plain; charset=utf-8', '.md': 'text/markdown; charset=utf-8',
  };
  const contentType = mimeMap[ext] || 'application/octet-stream';
  const total = stat.size;
  const range = req.headers.range;
  let options = { fd, autoClose: true };
  if (range) {
    const match = range.match(/^bytes=(\d+)-(\d*)$/);
    if (match) {
      const startByte = parseInt(match[1], 10);
      const endByte = match[2] ? parseInt(match[2], 10) : total - 1;
      if (startByte >= total || endByte >= total || startByte > endByte) {
        fs.closeSync(fd);
        res.statusCode = 416;
        res.setHeader('Content-Range', `bytes */${total}`);
        res.end();
        return;
      }
      options = { ...options, start: startByte, end: endByte };
      res.statusCode = 206;
      res.setHeader('Content-Range', `bytes ${startByte}-${endByte}/${total}`);
      res.setHeader('Content-Length', endByte - startByte + 1);
    }
  }
  if (res.statusCode !== 206) {
    res.statusCode = 200;
    res.setHeader('Content-Length', total);
  }
  res.setHeader('Content-Type', contentType);
  res.setHeader('Accept-Ranges', 'bytes');
  const stream = createPinnedMediaReadStream(fd, options);
  stream.on('error', () => { if (!res.headersSent) res.statusCode = 404; res.end(); });
  stream.pipe(res);
}

function resolveFfmpegBin() {
  const candidates = [
    path.join(PREFIX_DIR, 'bin', 'ffmpeg'),
    '/data/user/0/com.agy/files/usr/bin/ffmpeg',
  ];
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  return 'ffmpeg';
}

function thumbCachePathFor(fullPath, mtimeMs) {
  const hash = crypto
    .createHash('md5')
    .update(`${fullPath}:${Math.round(mtimeMs || 0)}`)
    .digest('hex');
  return path.join(THUMB_DIR, `${hash}.jpg`);
}

function sendJpegFile(res, filePath) {
  try {
    const buf = fs.readFileSync(filePath);
    res.writeHead(200, {
      'Content-Type': 'image/jpeg',
      'Content-Length': buf.length,
      'Cache-Control': 'public, max-age=86400',
    });
    res.end(buf);
  } catch (_) {
    res.statusCode = 404;
    res.end('Not found');
  }
}

// Ambil satu frame video lewat ffmpeg. JSON keyframes pada AV1/fade-in sering
// menghasilkan kotak hitam, jadi detik ke-1 dipakai dulu lalu fallback ke 0.
function extractVideoThumb(fullPath, outPath, inputFd) {
  const bin = resolveFfmpegBin();
  const seekSteps = ['00:00:01', '00:00:00'];
  return new Promise((resolve) => {
    let settled = false;
    const finish = (value) => {
      if (settled) return;
      settled = true;
      try { fs.closeSync(inputFd); } catch (_) {}
      resolve(value);
    };
    function attempt(idx) {
      if (idx >= seekSteps.length) return finish(false);
      const args = [
        '-hide_banner', '-loglevel', 'error', '-y',
        '-ss', seekSteps[idx],
        '-i', '/proc/self/fd/3',
        '-frames:v', '1',
        '-vf', 'scale=360:-1',
        '-q:v', '5',
        outPath,
      ];
      let child;
      try {
        child = spawn(bin, args, { stdio: ['ignore', 'ignore', 'pipe', inputFd] });
      } catch (_) {
        return attempt(idx + 1);
      }
      let attemptFinished = false;
      const timer = setTimeout(() => {
        try { child.kill('SIGKILL'); } catch (_) {}
      }, 20000);
      child.once('error', () => {
        if (attemptFinished) return;
        attemptFinished = true;
        clearTimeout(timer);
        attempt(idx + 1);
      });
      child.once('close', (code) => {
        if (attemptFinished) return;
        attemptFinished = true;
        clearTimeout(timer);
        let ok = false;
        try { ok = code === 0 && fs.existsSync(outPath) && fs.statSync(outPath).size > 0; } catch (_) {}
        if (ok) return finish(true);
        try { if (fs.existsSync(outPath)) fs.unlinkSync(outPath); } catch (_) {}
        attempt(idx + 1);
      });
    }
    attempt(0);
  });
}

async function handleMediaThumb(req, res, urlObj) {
  const rel = urlObj.searchParams.get('path');
  const opened = openContainedMediaFile(rel, [CONTENT_STUDIO_DIR, HOME_DIR]);
  if (!opened) {
    res.statusCode = 403;
    res.end('Forbidden');
    return;
  }
  const { fd, full, stat } = opened;
  const type = mediaTypeForExt(path.extname(full).toLowerCase());
  if (type === 'image') {
    return handleMediaStream(req, res, urlObj, opened);
  }
  if (type !== 'video') {
    fs.closeSync(fd);
    res.statusCode = 415;
    res.end('Unsupported media type');
    return;
  }

  const cachePath = thumbCachePathFor(full, stat.mtimeMs);
  try {
    if (fs.existsSync(cachePath) && fs.statSync(cachePath).size > 0) {
      fs.closeSync(fd);
      return sendJpegFile(res, cachePath);
    }
  } catch (_) {}

  try { fs.mkdirSync(THUMB_DIR, { recursive: true }); } catch (_) {}
  let pending = thumbInflight.get(cachePath);
  if (!pending) {
    pending = extractVideoThumb(full, cachePath, fd).finally(() => thumbInflight.delete(cachePath));
    thumbInflight.set(cachePath, pending);
  } else {
    fs.closeSync(fd);
  }

  const ok = await pending;
  if (!ok || !fs.existsSync(cachePath)) {
    res.statusCode = 500;
    res.end('Gagal membuat thumbnail video');
    return;
  }
  return sendJpegFile(res, cachePath);
}

function isMediaPathInside(parent, candidate) {
  const relative = path.relative(parent, candidate);
  return relative !== '' && relative !== '..' &&
    !relative.startsWith('..' + path.sep) && !path.isAbsolute(relative);
}

function resolveDeletableMediaPath(relPath) {
  if (relPath == null || String(relPath).trim() === '') return null;
  let decoded;
  try {
    decoded = decodeURIComponent(String(relPath));
  } catch (_) {
    return null;
  }
  decoded = decoded.replace(/\\/g, '/').replace(/^\/+/, '');
  if (!decoded || decoded.includes('\0') ||
      decoded.split('/').some((part) => part === '..' || part === '.')) return null;

  const baseResolved = path.resolve(CONTENT_STUDIO_DIR);
  const full = path.resolve(baseResolved, decoded);
  if (!isMediaPathInside(baseResolved, full)) return null;

  const topDir = decoded.split('/')[0];
  if (!MEDIA_DELETE_ROOTS.includes(topDir)) return null;

  try {
    const baseReal = fs.realpathSync(baseResolved);
    if (hasSymlinkComponent(baseResolved, full, fs, path)) return null;
    const targetReal = fs.realpathSync(full);
    if (!isMediaPathInside(baseReal, targetReal)) return null;
    const stat = fs.lstatSync(full);
    if (stat.isSymbolicLink() || !stat.isFile()) return null;
  } catch (_) {
    return null;
  }
  return { full, rel: path.relative(baseResolved, full).replace(/\\/g, '/') };
}

async function handleMediaDelete(req, res) {
  let body;
  try {
    body = await readJsonBody(req);
  } catch (error) {
    return sendJsonBodyError(res, error, { ok: false, error: 'JSON tidak valid', deleted: [], failed: [] });
  }

  const paths = Array.isArray(body.paths) ? body.paths : [];
  if (paths.length === 0) {
    return sendJson(res, 400, { ok: false, error: 'Daftar paths kosong', deleted: [], failed: [] });
  }

  const deleted = [];
  const failed = [];

  for (const rawPath of paths) {
    const target = resolveDeletableMediaPath(rawPath);
    if (!target) {
      failed.push({ path: String(rawPath), error: 'Path tidak diizinkan' });
      continue;
    }
    try {
      try {
        const st = fs.statSync(target.full);
        const cache = thumbCachePathFor(target.full, st.mtimeMs);
        if (fs.existsSync(cache)) fs.unlinkSync(cache);
      } catch (_) {}
      if (!unlinkContainedMediaFile(target.rel, CONTENT_STUDIO_DIR, MEDIA_DELETE_ROOTS)) {
        throw new Error('File berubah, berupa symlink, atau direktori induk tidak aman');
      }
      deleted.push(target.rel);
    } catch (e) {
      failed.push({ path: String(rawPath), error: e.message });
    }
  }

  const tree = buildGalleryTree();
  return sendJson(res, 200, { ok: failed.length === 0, deleted, failed, ...tree });
}

// ── Audio Studio (TTS & Mastering) ─────────────────────────────────────────

const EDGE_TTS_VERSION = '7.4.2';

function ensureEdgeTts() {
  return new Promise((resolve) => {
    const pythonBin = resolvePythonBin();
    const env = getAntigravityEnv(false);
    const verifyInstalled = () => {
      const verifyProc = spawn(
        pythonBin,
        ['-c', `import importlib.metadata; assert importlib.metadata.version("edge-tts") == "${EDGE_TTS_VERSION}"`],
        { env },
      );
      verifyProc.on('close', (code) => resolve(code === 0));
      verifyProc.on('error', () => resolve(false));
    };
    const installPinned = (allowSystemPackagesOverride) => {
      const args = ['-m', 'pip', 'install', '--upgrade', '--no-cache-dir'];
      if (allowSystemPackagesOverride) args.push('--break-system-packages');
      args.push(`edge-tts==${EDGE_TTS_VERSION}`);
      const pipProc = spawn(pythonBin, args, { env });
      pipProc.on('close', (code) => {
        if (code === 0) return verifyInstalled();
        if (allowSystemPackagesOverride) return installPinned(false);
        resolve(false);
      });
      pipProc.on('error', () => {
        if (allowSystemPackagesOverride) return installPinned(false);
        resolve(false);
      });
    };

    const checkProc = spawn(
      pythonBin,
      ['-c', `import importlib.metadata; assert importlib.metadata.version("edge-tts") == "${EDGE_TTS_VERSION}"`],
      { env },
    );
    checkProc.on('close', (code) => {
      if (code === 0) return resolve(true);
      installPinned(true);
    });
    checkProc.on('error', () => resolve(false));
  });
}

async function handleTts(req, res) {
  let body;
  try {
    body = await readJsonBody(req);
  } catch (error) {
    return sendJsonBodyError(res, error, { status: 'error', error: 'JSON tidak valid' });
  }

  const workspace = path.basename(String(body.workspace || '').trim());
  const text = String(body.text || '').trim();

  if (!workspace) {
    return sendJson(res, 400, { status: 'error', error: 'Workspace belum dipilih' });
  }
  if (!text) {
    return sendJson(res, 400, { status: 'error', error: 'Teks naskah kosong' });
  }

  const wsPath = path.join(WORKSPACES_DIR, workspace);
  if (!fs.existsSync(wsPath)) {
    return sendJson(res, 404, { status: 'error', error: `Workspace "${workspace}" tidak ditemukan` });
  }

  const audioDir = path.join(wsPath, 'audio');
  fs.mkdirSync(audioDir, { recursive: true });

  // Khusus Multilingual Neural - Dilarang keras pakai Ardi atau Gadis
  const allowedVoices = {
    'brian': 'en-US-BrianMultilingualNeural',
    'en-us-brianmultilingualneural': 'en-US-BrianMultilingualNeural',
    'andrew': 'en-US-AndrewMultilingualNeural',
    'en-us-andrewmultilingualneural': 'en-US-AndrewMultilingualNeural',
    'remy': 'fr-FR-RemyMultilingualNeural',
    'fr-fr-remymultilingualneural': 'fr-FR-RemyMultilingualNeural',
    'emma': 'en-US-EmmaMultilingualNeural',
    'en-us-emmamultilingualneural': 'en-US-EmmaMultilingualNeural',
    'ava': 'en-US-AvaMultilingualNeural',
    'en-us-avamultilingualneural': 'en-US-AvaMultilingualNeural',
  };

  const voiceKey = String(body.voice || '').trim().toLowerCase();
  const voice = allowedVoices[voiceKey] || 'en-US-BrianMultilingualNeural';

  const rate = String(body.rate || '+0%').trim();
  const pitch = String(body.pitch || '+0Hz').trim();

  const edgeTtsReady = await ensureEdgeTts();
  if (!edgeTtsReady) {
    return sendJson(res, 503, {
      status: 'error',
      error: `Edge TTS ${EDGE_TTS_VERSION} tidak dapat dipasang atau diverifikasi. Periksa koneksi internet dan coba lagi.`,
    });
  }

  const tmpDir = path.join(CONTENT_STUDIO_DIR, 'tmp');
  fs.mkdirSync(tmpDir, { recursive: true });
  const tmpTxt = path.join(tmpDir, `tmp_tts_${Date.now()}_${crypto.randomBytes(3).toString('hex')}.txt`);
  const outName = `tts_${Date.now()}.mp3`;
  const outMp3 = path.join(audioDir, outName);

  try {
    fs.writeFileSync(tmpTxt, text, 'utf8');
  } catch (err) {
    return sendJson(res, 500, { status: 'error', error: `Gagal membuat file sementara: ${err.message}` });
  }

  const pythonBin = resolvePythonBin();
  // WAJIB gunakan --rate=... dan --pitch=... agar nilai negatif tidak tertukar sebagai argumen CLI
  const args = [
    '-m',
    'edge_tts',
    '--voice', voice,
    `--rate=${rate}`,
    `--pitch=${pitch}`,
    '--file', tmpTxt,
    '--write-media', outMp3,
  ];

  const proc = spawn(pythonBin, args, {
    env: getAntigravityEnv(false),
    cwd: CONTENT_STUDIO_DIR,
  });

  let procErr = '';
  proc.stderr.on('data', (d) => { procErr += d.toString('utf8'); });

  proc.on('close', (code) => {
    try { fs.unlinkSync(tmpTxt); } catch (_) {}
    if (code === 0 && fs.existsSync(outMp3) && fs.statSync(outMp3).size > 0) {
      const st = fs.statSync(outMp3);
      return sendJson(res, 200, {
        status: 'ok',
        file: {
          name: outName,
          rel_path: `audio/${outName}`,
          size: st.size,
        },
      });
    } else {
      const errClean = cleanStderr(procErr) || `edge-tts selesai dengan kode ${code}`;
      return sendJson(res, 500, { status: 'error', error: `Gagal membuat TTS: ${errClean}` });
    }
  });

  proc.on('error', (err) => {
    try { fs.unlinkSync(tmpTxt); } catch (_) {}
    return sendJson(res, 500, { status: 'error', error: `Gagal menjalankan edge-tts: ${err.message}` });
  });
}

async function handleAudioMaster(req, res) {
  let body;
  try {
    body = await readJsonBody(req);
  } catch (error) {
    return sendJsonBodyError(res, error, { status: 'error', error: 'JSON tidak valid' });
  }

  const workspace = path.basename(String(body.workspace || '').trim());
  const relOrFileName = String(body.file || '').trim();

  if (!workspace) {
    return sendJson(res, 400, { status: 'error', error: 'Workspace belum dipilih' });
  }
  if (!relOrFileName) {
    return sendJson(res, 400, { status: 'error', error: 'Parameter file audio kosong' });
  }

  const wsPath = path.join(WORKSPACES_DIR, workspace);
  if (!fs.existsSync(wsPath)) {
    return sendJson(res, 404, { status: 'error', error: `Workspace "${workspace}" tidak ditemukan` });
  }

  let inputPath = path.resolve(wsPath, relOrFileName);
  if (!fs.existsSync(inputPath)) {
    inputPath = path.resolve(wsPath, 'audio', path.basename(relOrFileName));
  }
  if (!fs.existsSync(inputPath) || !fs.statSync(inputPath).isFile()) {
    return sendJson(res, 404, { status: 'error', error: `File audio input tidak ditemukan: ${relOrFileName}` });
  }

  const ext = path.extname(inputPath);
  const baseName = path.basename(inputPath, ext);
  // Hindari nama ganda _master_master.m4a
  const cleanBase = baseName.replace(/(_master)+$/, '');
  const inputDir = path.dirname(inputPath);
  // FFmpeg menolak menulis ke file yang sedang dibaca, jadi bila nama output
  // bertabrakan dengan input (mis. input sudah *_master.m4a) pakai _v2, _v3, dst.
  let outName = `${cleanBase}_master.m4a`;
  let outputPath = path.join(inputDir, outName);
  if (path.resolve(outputPath) === path.resolve(inputPath)) {
    let version = 2;
    while (fs.existsSync(path.join(inputDir, `${cleanBase}_master_v${version}.m4a`))) {
      version += 1;
    }
    outName = `${cleanBase}_master_v${version}.m4a`;
    outputPath = path.join(inputDir, outName);
  }

  const ffmpegBin = path.join(PREFIX_DIR, 'bin', 'ffmpeg');
  const targetFfmpeg = fs.existsSync(ffmpegBin) ? ffmpegBin : 'ffmpeg';

  const preset = String(body.preset || 'natural').trim().toLowerCase();
  let filterChain = 'highpass=f=80,afftdn=nf=-25,acompressor=threshold=-18dB:ratio=2.5:attack=5:release=50,loudnorm=I=-14:TP=-1.5:LRA=11';
  if (preset === 'deep_doc') {
    filterChain = 'highpass=f=70,afftdn=nf=-25,equalizer=f=120:t=q:w=1:g=3,equalizer=f=3000:t=q:w=1:g=1.5,acompressor=threshold=-16dB:ratio=4:attack=5:release=60,loudnorm=I=-14:TP=-1.5:LRA=11';
  } else if (preset === 'crisp_reels') {
    filterChain = 'highpass=f=100,afftdn=nf=-25,equalizer=f=4000:t=q:w=1:g=3,acompressor=threshold=-16dB:ratio=3.5:attack=2:release=40,loudnorm=I=-13:TP=-1.0:LRA=9';
  }

  const args = [
    '-y',
    '-i', inputPath,
    '-vn',
    '-af', filterChain,
    '-c:a', 'aac',
    '-b:a', '192k',
    outputPath,
  ];

  const proc = spawn(targetFfmpeg, args, {
    env: getAntigravityEnv(false),
    cwd: wsPath,
  });

  let procErr = '';
  proc.stderr.on('data', (d) => { procErr += d.toString('utf8'); });

  proc.on('close', (code) => {
    if (code === 0 && fs.existsSync(outputPath) && fs.statSync(outputPath).size > 0) {
      const st = fs.statSync(outputPath);
      const relOut = path.relative(wsPath, outputPath);
      return sendJson(res, 200, {
        status: 'ok',
        file: {
          name: outName,
          rel_path: relOut,
          size: st.size,
        },
      });
    } else {
      const errClean = cleanFfmpegError(procErr, code, wsPath);
      return sendJson(res, 500, { status: 'error', error: `Gagal mastering audio: ${errClean}` });
    }
  });

  proc.on('error', (err) => {
    const errClean = redactAbsolutePaths(err.message, wsPath);
    return sendJson(res, 500, { status: 'error', error: `Gagal menjalankan FFmpeg: ${errClean}` });
  });
}

// ── FFmpeg Auto-Render Pipeline ─────────────────────────────────────────────

function formatSrtTime(sec) {
  const totalMs = Math.max(0, Math.round(sec * 1000));
  const hrs = Math.floor(totalMs / 3600000);
  const mins = Math.floor((totalMs % 3600000) / 60000);
  const secs = Math.floor((totalMs % 60000) / 1000);
  const ms = totalMs % 1000;
  return `${String(hrs).padStart(2, '0')}:${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')},${String(ms).padStart(3, '0')}`;
}

// Peta rasio -> resolusi render untuk 4 rasio produksi (bukan hanya 16:9 / 9:16).
function resolveRenderDimensions(aspectRatio, resolution) {
  const ratio = String(aspectRatio || '9:16').replace(/\s+/g, '');
  const high = String(resolution || '').toLowerCase() === '1080p';
  const table = {
    '16:9': high ? [1920, 1080] : [1280, 720],
    '9:16': high ? [1080, 1920] : [720, 1280],
    '1:1': high ? [1080, 1080] : [720, 720],
    '4:5': high ? [1080, 1350] : [864, 1080],
  };
  const dims = table[ratio] || table['9:16'];
  return { width: dims[0], height: dims[1], ratio: table[ratio] ? ratio : '9:16' };
}

function renderCancelledError() {
  const error = new Error('Render dibatalkan oleh pengguna');
  error.code = 'RENDER_CANCELLED';
  return error;
}

function assertRenderNotCancelled(job) {
  if (job && job.cancel_requested) throw renderCancelledError();
}

function validateRenderProbe(stdout) {
  let probe;
  try { probe = JSON.parse(String(stdout || '{}')); } catch (_) {
    throw new Error('FFprobe mengembalikan metadata video yang tidak valid');
  }
  const streams = Array.isArray(probe.streams) ? probe.streams : [];
  const videoStream = streams.find(stream => stream.codec_type === 'video');
  const audioStream = streams.find(stream => stream.codec_type === 'audio');
  const duration = Number(probe.format && probe.format.duration);
  if (!videoStream || !audioStream ||
      !(Number(videoStream.width) > 0) || !(Number(videoStream.height) > 0) ||
      !Number.isFinite(duration) || duration <= 0) {
    throw new Error('Output render tidak valid: stream video/audio, resolusi, atau durasi tidak memenuhi syarat');
  }
  return {
    video_codec: String(videoStream.codec_name || ''),
    audio_codec: String(audioStream.codec_name || ''),
    width: Number(videoStream.width),
    height: Number(videoStream.height),
    duration,
  };
}

function runRenderCommand(job, command, args, options = {}) {
  try {
    assertRenderNotCancelled(job);
  } catch (error) {
    return Promise.reject(error);
  }
  return new Promise((resolve, reject) => {
    let child;
    try {
      child = spawn(command, args, {
        cwd: options.cwd,
        env: options.env,
        detached: process.platform !== 'win32',
        stdio: ['ignore', 'pipe', 'pipe'],
      });
    } catch (error) {
      reject(error);
      return;
    }
    renderProcesses.set(job.id, child);
    try {
      job.process_pid = child.pid || null;
      job.process_start_time = child.pid ? readProcessStartTime(child.pid) : null;
    } catch (error) {
      renderProcesses.delete(job.id);
      try {
        if (process.platform === 'win32') child.kill('SIGKILL');
        else if (child.pid) process.kill(-child.pid, 'SIGKILL');
        else child.kill('SIGKILL');
      } catch (_) {}
      reject(error);
      return;
    }
    let stdout = '';
    let stderr = '';
    let settled = false;
    const finish = (error, result) => {
      if (settled) return;
      settled = true;
      if (renderProcesses.get(job.id) === child) renderProcesses.delete(job.id);
      let persistError = null;
      try {
        job.process_pid = null;
        job.process_start_time = null;
      } catch (writeError) {
        persistError = writeError;
      }
      if (error || persistError) reject(error || persistError);
      else resolve(result);
    };
    if (child.stdout) child.stdout.on('data', chunk => {
      stdout = (stdout + chunk.toString()).slice(-1024 * 1024);
    });
    if (child.stderr) child.stderr.on('data', chunk => {
      stderr = (stderr + chunk.toString()).slice(-64 * 1024);
    });
    child.once('error', error => finish(error));
    child.once('close', (code, signal) => {
      if (job.cancel_requested) return finish(renderCancelledError());
      if (code === 0) return finish(null, { stdout, stderr });
      finish(new Error(`Render command gagal (exit=${code}, signal=${signal || 'none'}): ${stderr.slice(-1200)}`));
    });
  });
}

function signalRenderProcessGroup(child, signal) {
  if (!child || !child.pid) throw new Error('Render child process has no PID');
  if (process.platform === 'win32') {
    if (child.exitCode === null && child.signalCode === null && !child.kill(signal)) {
      throw new Error(`Failed to signal render process with ${signal}`);
    }
    return true;
  }
  try {
    process.kill(-child.pid, signal);
    return true;
  } catch (error) {
    if (error && error.code === 'ESRCH') return false;
    throw error;
  }
}

function requestRenderCancellation(workspaceName, jobs = renderJobs, processes = renderProcesses) {
  const name = path.basename(String(workspaceName || ''));
  const job = jobs.get(name);
  if (!job || job.status !== 'running') {
    return { ok: false, code: 'NO_ACTIVE_RENDER', job: job || null };
  }
  try {
    job.cancel_requested = true;
    job.step = 'Menghentikan proses render...';
  } catch (_) {
    // The proxy updates in-memory state before persistence; still stop the live writer.
  }
  const child = processes.get(job.id);
  if (child && child.exitCode === null && child.signalCode === null) {
    try {
      signalRenderProcessGroup(child, 'SIGTERM');
      const timer = setTimeout(() => {
        if (processes.get(job.id) === child && child.exitCode === null && child.signalCode === null) {
          try { signalRenderProcessGroup(child, 'SIGKILL'); } catch (_) {}
        }
      }, 1500);
      if (typeof timer.unref === 'function') timer.unref();
      child.once('close', () => clearTimeout(timer));
    } catch (error) {
      return {
        ok: false,
        code: 'CANCEL_SIGNAL_FAILED',
        job,
        error: error.message || 'Tidak dapat mengirim sinyal ke proses render',
      };
    }
  }
  return { ok: true, job };
}

async function executeRenderPipeline(cleanWs, proj, options, job) {
  const wsPath = path.join(WORKSPACES_DIR, cleanWs);
  const ffmpegBin = fs.existsSync(path.join(PREFIX_DIR, 'bin', 'ffmpeg')) ? path.join(PREFIX_DIR, 'bin', 'ffmpeg') : 'ffmpeg';
  const tmpDir = path.join(wsPath, '.tmp_render');
  let finalOutPath = '';
  let publishedOutPath = '';

  try {
    fs.rmSync(tmpDir, { recursive: true, force: true });
    fs.mkdirSync(tmpDir, { recursive: true });

    const requestedRatio = String((options && options.aspect_ratio) || proj.aspect_ratio || '9:16');
    const dims = resolveRenderDimensions(requestedRatio, options && options.resolution);
    const is169 = (dims.ratio === '16:9');
    const targetW = dims.width;
    const targetH = dims.height;

    const scenes = Array.isArray(proj.scenes) ? proj.scenes : [];
    if (scenes.length === 0) {
      throw new Error('Tambahkan minimal 1 adegan sebelum render');
    }

    job.step = 'Mempersiapkan adegan...';
    job.progress = 10;

    const segmentFiles = [];

    // 1. Process each scene into uniform 30fps MP4 segment
    for (let i = 0; i < scenes.length; i++) {
      const scene = scenes[i];
      const duration = Math.max(0.5, parseFloat(scene.duration) || 4.0);
      const segPath = path.join(tmpDir, `seg_${i}.mp4`);
      segmentFiles.push(segPath);

      job.step = `Memproses adegan ${i + 1} dari ${scenes.length}...`;
      job.progress = Math.round(10 + ((i + 0.5) / scenes.length) * 50);

      let visualPath = null;
      if (scene.visual && typeof scene.visual === 'string' && scene.visual.trim() && scene.visual !== 'Empty Visual') {
        const candidate1 = path.join(wsPath, scene.visual.trim());
        const candidate2 = path.join(wsPath, 'assets', scene.visual.trim());
        const candidate3 = path.join(LIBRARY_DIR, scene.visual.trim());
        if (fs.existsSync(candidate1) && fs.statSync(candidate1).isFile()) {
          visualPath = candidate1;
        } else if (fs.existsSync(candidate2) && fs.statSync(candidate2).isFile()) {
          visualPath = candidate2;
        } else if (fs.existsSync(candidate3) && fs.statSync(candidate3).isFile()) {
          visualPath = candidate3;
        }
      }

      if (visualPath) {
        const ext = path.extname(visualPath).toLowerCase();
        const isImage = ['.jpg', '.jpeg', '.png', '.webp', '.bmp'].includes(ext);

        if (isImage) {
          if (options && options.motion) {
            const numFrames = Math.max(1, Math.round(duration * 30));
            const vf = `zoompan=z='min(zoom+0.0015,1.15)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=${numFrames}:s=${targetW}x${targetH}:fps=30,setsar=1`;
            try {
              await runRenderCommand(job, ffmpegBin, [
                '-y',
                '-loop', '1',
                '-i', visualPath,
                '-vf', vf,
                '-t', String(duration),
                '-pix_fmt', 'yuv420p',
                '-c:v', 'libx264',
                '-preset', 'ultrafast',
                '-crf', '23',
                '-an',
                segPath,
              ], { cwd: wsPath });
            } catch (_) {
              // Fallback to static scale/crop if zoompan fails
              const fallbackVf = `scale=${targetW}:${targetH}:force_original_aspect_ratio=increase,crop=${targetW}:${targetH},setsar=1`;
              await runRenderCommand(job, ffmpegBin, [
                '-y',
                '-loop', '1',
                '-i', visualPath,
                '-t', String(duration),
                '-vf', fallbackVf,
                '-r', '30',
                '-pix_fmt', 'yuv420p',
                '-c:v', 'libx264',
                '-preset', 'ultrafast',
                '-crf', '23',
                '-an',
                segPath,
              ], { cwd: wsPath });
            }
          } else {
            const vf = `scale=${targetW}:${targetH}:force_original_aspect_ratio=increase,crop=${targetW}:${targetH},setsar=1`;
            await runRenderCommand(job, ffmpegBin, [
              '-y',
              '-loop', '1',
              '-i', visualPath,
              '-t', String(duration),
              '-vf', vf,
              '-r', '30',
              '-pix_fmt', 'yuv420p',
              '-c:v', 'libx264',
              '-preset', 'ultrafast',
              '-crf', '23',
              '-an',
              segPath,
            ], { cwd: wsPath });
          }
        } else {
          // Video input
          const vf = `scale=${targetW}:${targetH}:force_original_aspect_ratio=increase,crop=${targetW}:${targetH},setsar=1`;
          await runRenderCommand(job, ffmpegBin, [
            '-y',
            '-stream_loop', '-1',
            '-i', visualPath,
            '-t', String(duration),
            '-vf', vf,
            '-r', '30',
            '-pix_fmt', 'yuv420p',
            '-c:v', 'libx264',
            '-preset', 'ultrafast',
            '-crf', '23',
            '-an',
            segPath,
          ], { cwd: wsPath });
        }
      } else {
        // Dark canvas for empty visual
        await runRenderCommand(job, ffmpegBin, [
          '-y',
          '-f', 'lavfi',
          '-i', `color=c=0x101014:s=${targetW}x${targetH}:d=${duration}:r=30`,
          '-pix_fmt', 'yuv420p',
          '-c:v', 'libx264',
          '-preset', 'ultrafast',
          '-crf', '23',
          '-an',
          segPath,
        ], { cwd: wsPath });
      }
    }

    // 2. Concat segments
    job.step = 'Menggabungkan segmen video...';
    job.progress = 65;

    const concatTxtPath = path.join(tmpDir, 'concat.txt');
    const concatLines = segmentFiles.map((f) => `file '${f.replace(/'/g, "'\\''")}'`).join('\n');
    fs.writeFileSync(concatTxtPath, concatLines, 'utf8');

    const mergedVideoPath = path.join(tmpDir, 'merged.mp4');
    try {
      await runRenderCommand(job, ffmpegBin, [
        '-y',
        '-f', 'concat',
        '-safe', '0',
        '-i', concatTxtPath,
        '-c', 'copy',
        mergedVideoPath,
      ], { cwd: wsPath });
    } catch (_) {
      await runRenderCommand(job, ffmpegBin, [
        '-y',
        '-f', 'concat',
        '-safe', '0',
        '-i', concatTxtPath,
        '-c:v', 'libx264',
        '-preset', 'ultrafast',
        '-crf', '23',
        '-an',
        mergedVideoPath,
      ], { cwd: wsPath });
    }

    let currentVideoPath = mergedVideoPath;

    // 3. Generate subtitles (.srt) & burn-in if requested
    job.step = 'Membuat naskah subtitle (.srt)...';
    job.progress = 75;

    const rendersDir = path.join(wsPath, 'renders');
    fs.mkdirSync(rendersDir, { recursive: true });
    const srtPath = path.join(rendersDir, 'subtitles.srt');

    let srtContent = '';
    let cumSec = 0;
    scenes.forEach((sc, idx) => {
      const dur = Math.max(0.5, parseFloat(sc.duration) || 4.0);
      const startStr = formatSrtTime(cumSec);
      const endStr = formatSrtTime(cumSec + dur);
      cumSec += dur;
      const narration = (sc.narration || sc.text || '').trim();
      if (narration) {
        srtContent += `${idx + 1}\n${startStr} --> ${endStr}\n${narration}\n\n`;
      }
    });
    fs.writeFileSync(srtPath, srtContent, 'utf8');

    if (options && options.burn_subtitles && srtContent.trim()) {
      job.step = 'Burn-in subtitle ke video...';
      job.progress = 80;
      const subbedVideoPath = path.join(tmpDir, 'subbed.mp4');
      const escapedSrt = srtPath.replace(/\\/g, '/').replace(/:/g, '\\:');
      const defaultSubPreset = is169 ? 'bottom_169' : 'safe_916';
      const subPreset = String((options && options.subtitle_preset) || defaultSubPreset).trim().toLowerCase();
      let subStyle = 'FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,Alignment=2,MarginV=45';
      if (subPreset === 'safe_916') {
        subStyle = 'FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,Alignment=2,MarginV=180';
      } else if (subPreset === 'center_bold') {
        subStyle = 'FontSize=21,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,Alignment=5,MarginV=0';
      }
      const subVf = `subtitles='${escapedSrt}':force_style='${subStyle}'`;
      try {
        await runRenderCommand(job, ffmpegBin, [
          '-y',
          '-i', currentVideoPath,
          '-vf', subVf,
          '-c:v', 'libx264',
          '-preset', 'ultrafast',
          '-crf', '23',
          '-an',
          subbedVideoPath,
        ], { cwd: wsPath });
        if (fs.existsSync(subbedVideoPath) && fs.statSync(subbedVideoPath).size > 0) {
          currentVideoPath = subbedVideoPath;
        }
      } catch (subErr) {
        job.step = 'Burn-in subtitle dilewati, melanjutkan mixing audio...';
      }
    }

    // 4. Audio Mixing (VO + BGM)
    job.step = 'Mixing audio (VO & BGM)...';
    job.progress = 88;

    let voPath = null;
    if (proj.audio && proj.audio.vo_file) {
      const c1 = path.join(wsPath, 'audio', proj.audio.vo_file);
      const c2 = path.join(wsPath, proj.audio.vo_file);
      if (fs.existsSync(c1) && fs.statSync(c1).isFile()) voPath = c1;
      else if (fs.existsSync(c2) && fs.statSync(c2).isFile()) voPath = c2;
    }

    let bgmPath = null;
    if (proj.audio && proj.audio.bgm_file) {
      const c1 = path.join(wsPath, 'audio', proj.audio.bgm_file);
      const c2 = path.join(wsPath, proj.audio.bgm_file);
      const c3 = path.join(LIBRARY_DIR, 'audio', proj.audio.bgm_file);
      if (fs.existsSync(c1) && fs.statSync(c1).isFile()) bgmPath = c1;
      else if (fs.existsSync(c2) && fs.statSync(c2).isFile()) bgmPath = c2;
      else if (fs.existsSync(c3) && fs.statSync(c3).isFile()) bgmPath = c3;
    }

    const bgmVol = (proj.audio && proj.audio.bgm_volume != null) ? Number(proj.audio.bgm_volume) : 0.18;
    const autoDuck = !!(proj.audio && proj.audio.auto_duck);

    const timestamp = Date.now();
    const finalName = `final_${timestamp}.mp4`;
    finalOutPath = path.join(tmpDir, finalName);
    publishedOutPath = path.join(rendersDir, finalName);

    if (voPath && bgmPath) {
      const filterComplex = autoDuck
        ? `[2:a]volume=${bgmVol}[bgm];[bgm][1:a]sidechaincompress=threshold=0.1:ratio=5:attack=20:release=300[ducked];[1:a][ducked]amix=inputs=2:duration=first:dropout_transition=2[aout]`
        : `[2:a]volume=${bgmVol}[bgm];[1:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]`;

      try {
        await runRenderCommand(job, ffmpegBin, [
          '-y',
          '-i', currentVideoPath,
          '-i', voPath,
          '-stream_loop', '-1',
          '-i', bgmPath,
          '-filter_complex', filterComplex,
          '-map', '0:v',
          '-map', '[aout]',
          '-c:v', 'copy',
          '-c:a', 'aac',
          '-b:a', '192k',
          '-shortest',
          finalOutPath,
        ], { cwd: wsPath });
      } catch (_) {
        const fallbackFilter = `[2:a]volume=${bgmVol}[bgm];[1:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]`;
        await runRenderCommand(job, ffmpegBin, [
          '-y',
          '-i', currentVideoPath,
          '-i', voPath,
          '-stream_loop', '-1',
          '-i', bgmPath,
          '-filter_complex', fallbackFilter,
          '-map', '0:v',
          '-map', '[aout]',
          '-c:v', 'copy',
          '-c:a', 'aac',
          '-b:a', '192k',
          '-shortest',
          finalOutPath,
        ], { cwd: wsPath });
      }
    } else if (voPath) {
      await runRenderCommand(job, ffmpegBin, [
        '-y',
        '-i', currentVideoPath,
        '-i', voPath,
        '-map', '0:v',
        '-map', '1:a',
        '-c:v', 'copy',
        '-c:a', 'aac',
        '-b:a', '192k',
        '-shortest',
        finalOutPath,
      ], { cwd: wsPath });
    } else if (bgmPath) {
      await runRenderCommand(job, ffmpegBin, [
        '-y',
        '-i', currentVideoPath,
        '-stream_loop', '-1',
        '-i', bgmPath,
        '-filter:a', `volume=${bgmVol}`,
        '-map', '0:v',
        '-map', '1:a',
        '-c:v', 'copy',
        '-c:a', 'aac',
        '-b:a', '192k',
        '-shortest',
        finalOutPath,
      ], { cwd: wsPath });
    } else {
      await runRenderCommand(job, ffmpegBin, [
        '-y',
        '-i', currentVideoPath,
        '-f', 'lavfi',
        '-i', 'anullsrc=channel_layout=stereo:sample_rate=44100',
        '-map', '0:v',
        '-map', '1:a',
        '-c:v', 'copy',
        '-c:a', 'aac',
        '-b:a', '192k',
        '-shortest',
        finalOutPath,
      ], { cwd: wsPath });
    }

    assertRenderNotCancelled(job);
    if (!fs.existsSync(finalOutPath) || fs.statSync(finalOutPath).size === 0) {
      throw new Error('File output video akhir tidak terbuat');
    }

    const ffprobeBin = fs.existsSync(path.join(PREFIX_DIR, 'bin', 'ffprobe'))
      ? path.join(PREFIX_DIR, 'bin', 'ffprobe')
      : 'ffprobe';
    const probeResult = await runRenderCommand(job, ffprobeBin, [
      '-v', 'error',
      '-show_entries', 'format=duration:stream=codec_type,codec_name,width,height,duration',
      '-of', 'json',
      finalOutPath,
    ], { cwd: wsPath });
    const validatedOutput = validateRenderProbe(probeResult.stdout);
    job.output_validation = validatedOutput;
    assertRenderNotCancelled(job);
    job.pending_output_file = `renders/${finalName}`;
    job.previous_output_file = proj.output_file || null;
    fs.renameSync(finalOutPath, publishedOutPath);
    const st = fs.statSync(publishedOutPath);

    proj.output_file = `renders/${finalName}`;
    proj.stage = 'render';
    writeWorkspaceProject(cleanWs, proj);

    fs.rmSync(tmpDir, { recursive: true, force: true });

    job.progress = 100;
    job.step = 'Render selesai';
    job.output_file = `renders/${finalName}`;
    job.size = st.size;
    job.error = null;
    // Publish terminal status only after the validated file and project are durable.
    job.status = 'done';
    job.pending_output_file = null;
    job.previous_output_file = null;
  } catch (err) {
    fs.rmSync(tmpDir, { recursive: true, force: true });
    if (finalOutPath && fs.existsSync(finalOutPath)) {
      try { fs.unlinkSync(finalOutPath); } catch (_) {}
    }
    if (publishedOutPath && fs.existsSync(publishedOutPath)) {
      try { fs.unlinkSync(publishedOutPath); } catch (_) {}
    }
    if (job.pending_output_file) {
      try {
        if (proj.output_file === job.pending_output_file) {
          proj.output_file = job.previous_output_file || null;
          writeWorkspaceProject(cleanWs, proj);
        }
      } catch (_) {}
    }
    job.pending_output_file = null;
    job.previous_output_file = null;
    if (job.cancel_requested || err.code === 'RENDER_CANCELLED') {
      job.error = 'Render dibatalkan oleh pengguna';
      job.step = 'Render dibatalkan';
      job.status = 'cancelled';
    } else {
      job.error = err.message || 'Render gagal';
      job.step = 'Gagal: ' + (err.message || 'Render error');
      job.status = 'error';
    }
  }
}


// ── Unified Agent Hub V3.7 helpers ──────────────────────────────────────────

function withMediaKeysEnv(env = {}) {
  return {
    ...env,
    CONTENTSTUDIO_MEDIA_KEYS_FILE: MEDIA_KEYS_FILE,
  };
}

function studioPythonEnv() {
  return withMediaKeysEnv({
    ...getAntigravityEnv(false),
    CONTENTSTUDIO_ROOT: CONTENT_STUDIO_DIR,
    PYTHONPATH: CONTENT_STUDIO_DIR,
  });
}

function runStudioPython(args, timeoutMs = 60000) {
  return new Promise((resolve, reject) => {
    // Selalu unbuffered agar output JSON/log langsung diterima tanpa tertahan.
    execFileAsync(resolvePythonBin(), ['-u', ...args], {
      cwd: CONTENT_STUDIO_DIR,
      env: studioPythonEnv(),
      timeout: timeoutMs,
      maxBuffer: 12 * 1024 * 1024,
    }).then((out) => {
      try {
        resolve(JSON.parse((out.stdout || '').trim()));
      } catch (e) {
        reject(new Error((out.stdout || out.stderr || 'Output bukan JSON').slice(0, 400)));
      }
    }).catch((err) => {
      reject(new Error(String(err.stderr || err.message || 'Python gagal').slice(0, 400)));
    });
  });
}

function runStudioPythonWithStdin(args, stdinText, timeoutMs = 60000) {
  return new Promise((resolve, reject) => {
    const child = spawn(resolvePythonBin(), ['-u', ...args], {
      cwd: CONTENT_STUDIO_DIR,
      env: studioPythonEnv(),
      stdio: ['pipe', 'pipe', 'pipe'],
    });
    const maxBuffer = 12 * 1024 * 1024;
    const stdout = [];
    const stderr = [];
    let stdoutBytes = 0;
    let stderrBytes = 0;
    let timedOut = false;
    let overflow = false;
    let spawnError = null;

    const timer = setTimeout(() => {
      timedOut = true;
      try { child.kill('SIGTERM'); } catch (_) {}
      const forceTimer = setTimeout(() => {
        try { child.kill('SIGKILL'); } catch (_) {}
      }, 1500);
      if (forceTimer.unref) forceTimer.unref();
    }, timeoutMs);
    if (timer.unref) timer.unref();

    child.stdout.on('data', (chunk) => {
      stdoutBytes += chunk.length;
      if (stdoutBytes > maxBuffer) {
        overflow = true;
        try { child.kill('SIGKILL'); } catch (_) {}
        return;
      }
      stdout.push(chunk);
    });
    child.stderr.on('data', (chunk) => {
      stderrBytes += chunk.length;
      if (stderrBytes > maxBuffer) {
        overflow = true;
        try { child.kill('SIGKILL'); } catch (_) {}
        return;
      }
      stderr.push(chunk);
    });
    child.on('error', (error) => { spawnError = error; });
    child.on('close', (code, signal) => {
      clearTimeout(timer);
      const out = Buffer.concat(stdout).toString('utf8').trim();
      const err = Buffer.concat(stderr).toString('utf8').trim();
      if (timedOut) {
        reject(new Error('Python melewati batas waktu eksekusi'));
        return;
      }
      if (overflow) {
        reject(new Error('Output Python melebihi batas 12 MiB'));
        return;
      }
      if (spawnError) {
        reject(new Error('Tidak dapat menjalankan Python: ' + spawnError.message));
        return;
      }
      if (code !== 0) {
        reject(new Error((err || out || (signal ? 'Python dihentikan: ' + signal : 'Python gagal')).slice(0, 400)));
        return;
      }
      try {
        resolve(JSON.parse(out));
      } catch (_) {
        reject(new Error((out || err || 'Output bukan JSON').slice(0, 400)));
      }
    });
    child.stdin.on('error', () => {
      // The child may close stdin early; its exit result below reports failure.
    });
    child.stdin.end(String(stdinText == null ? '' : stdinText), 'utf8');
  });
}

function buildHubCatalog() {
  return runStudioPython(['engine/provider_config.py', 'models', '--full'], 45000)
    .then((catalog) => runStudioPython(['engine/usage_tracker.py', 'status'], 45000)
      .then((usage) => ({ catalog, usage })));
}

function readRawBody(req, limitBytes) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let total = 0;
    req.on('data', (chunk) => {
      total += chunk.length;
      if (total > limitBytes) {
        reject(new Error('Ukuran lampiran melebihi batas'));
        try { req.destroy(); } catch (_) {}
        return;
      }
      chunks.push(chunk);
    });
    req.on('end', () => resolve(Buffer.concat(chunks)));
    req.on('error', reject);
  });
}

// ── Chat Stream Handler (Connected to ContentStudio Kitchen) ────────────────


// ── Unified Agent Hub Chat (V3.7): operator.py → llm_hub.py ────────────────

function bindChatClientDisconnect(req, res, onDisconnect) {
  let handled = false;
  const handleDisconnect = () => {
    if (handled || res.writableEnded) return;
    handled = true;
    onDisconnect();
  };
  req.once('aborted', handleDisconnect);
  res.once('close', handleDisconnect);
  return () => {
    req.removeListener('aborted', handleDisconnect);
    res.removeListener('close', handleDisconnect);
  };
}

async function handleHubChat(req, res, body, userMsg) {
  const chatMode = String(body.mode || 'director').toLowerCase();
  let provider = String(body.provider || 'auto').toLowerCase();
  let model = body.model ? String(body.model) : '';
  if (provider === 'auto' || !provider) {
    provider = 'auto';
    model = 'smart-auto';
  }
  const effort = body.effort ? String(body.effort) : '';
  // Lampiran WAJIB diambil dari body; tanpa ini handler crash setelah SSE
  // header terkirim dan UI menggantung selamanya di "Menyiapkan Agent Hub".
  const attachments = Array.isArray(body.attachments)
    ? body.attachments.map((item) => String(item || '').trim()).filter(Boolean)
    : [];
  const requestedSession = String(body.session_id || body.sessionId || '').trim();

  const reqWs = body.workspace ? path.basename(String(body.workspace).trim()) : '';
  let session = requestedSession ? loadSession(requestedSession) : null;
  if (!session) {
    session = ensureActiveSession(reqWs);
  } else if (reqWs && session.workspace !== reqWs) {
    session.workspace = reqWs;
  }

  const st = readState();
  st.active_session_id = session.id;
  if (reqWs) st.active_workspace = reqWs;
  writeState(st);

  try {
    appendSessionMessage(session, 'user', userMsg);
  } catch (error) {
    return sendJson(res, 503, {
      status: 'error',
      code: 'SESSION_PERSIST_FAILED',
      error: 'Pesan tidak dikirim karena riwayat sesi gagal disimpan',
    });
  }

  res.writeHead(200, {
    'Content-Type': 'text/event-stream; charset=utf-8',
    'Cache-Control': 'no-cache',
    'Connection': 'keep-alive',
  });

  function emit(obj) {
    if (!res.writableEnded) {
      res.write(`data: ${JSON.stringify(obj)}\n\n`);
    }
  }

  function emitStatus(step, detail = '', kind = 'step') {
    const label = detail ? `${step} (${detail})` : step;
    emit({ type: 'status', kind, text: label, step, detail });
  }

  emitStatus('Menyiapkan Agent Hub');

  const heartbeatTimer = setInterval(() => {
    if (!res.writableEnded) {
      try { res.write(': keep-alive\n\n'); } catch (_) {}
    }
  }, 15000);
  if (typeof heartbeatTimer.unref === 'function') heartbeatTimer.unref();

  const activeWorkspace = session.workspace || st.active_workspace || '';
  // Deletion and spawn are serialized on the Bridge event loop. Check the
  // durable tombstone immediately before spawn; trackChatProcess registers the
  // child synchronously in the same turn so DELETE cannot miss a live writer.
  if (deletedChatSessionIds.has(session.id) ||
      fs.existsSync(path.join(DELETED_SESSIONS_DIR, path.basename(session.id)))) {
    return sendJson(res, 409, { status: 'error', error: 'Sesi sedang dihapus' });
  }
  // Python WAJIB unbuffered (-u) agar log thinking langsung sampai ke app.
  const args = ['-u', 'engine/operator.py', '--hub-chat', userMsg, '--mode', chatMode,
    '--provider', provider || 'auto', '--session-id', session.id];
  if (model) args.push('--model', model);
  if (effort) args.push('--effort', effort);
  if (activeWorkspace) args.push('--workspace', activeWorkspace);
  for (const file of attachments) args.push('--file', file);

  // stdin DITUTUP (ignore): subprocess headless tidak boleh menunggu input TTY
  // sehingga tahap "Menyiapkan Agent Hub" tidak pernah hang.
  const proc = spawn(resolvePythonBin(), args, {
    cwd: CONTENT_STUDIO_DIR,
    env: studioPythonEnv(),
    // fd 3 is a one-shot credential channel. The token is not exposed in argv,
    // the general process environment, or the agent's standard input.
    stdio: ['ignore', 'pipe', 'pipe', 'pipe'],
    detached: true,
  });
  if (proc.stdio[3]) {
    proc.stdio[3].end(BRIDGE_AUTH_TOKEN || '');
  }
  if (!trackChatProcess(session.id, proc)) return sendJson(res, 409, { status: 'error', error: 'Sesi sedang dihapus' });

  // Watchdog berlapis:
  // - MACET STARTUP: belum ada satu pun sinyal ([STEP]/[THINK]/delta) selama 30 dtk
  // - AGEN BEKERJA: sinyal tetap mengalir, jadi batas aman 180 dtk tanpa
  //   aktivitas TOTAL. Agen yang sah butuh waktu lama tidak ikut dibunuh.
  const HUB_STARTUP_TIMEOUT_MS = 30000;
  const HUB_STALL_TIMEOUT_MS = 180000;
  const CHAT_PROCESS_TIMEOUT_MS = 900000;
  const startedAt = Date.now();
  let lastProgressAt = startedAt;
  let lastStderrTail = '';
  let finished = false;
  let stallErrorEmitted = false;
  let sawAnySignal = false;

  function markProgress() {
    lastProgressAt = Date.now();
    sawAnySignal = true;
  }

  const watchdog = setInterval(() => {
    if (finished || res.writableEnded) return;
    const now = Date.now();
    const startupStalled = !sawAnySignal && !stallErrorEmitted &&
      (now - startedAt) > HUB_STARTUP_TIMEOUT_MS;
    const idleStalled = (now - lastProgressAt) > HUB_STALL_TIMEOUT_MS;
    if (!startupStalled && !idleStalled) return;
    stallErrorEmitted = true;
    const detail = String(lastStderrTail || '').trim().slice(0, 400) || 'Tidak ada log dari proses.';
    emitStatus(
      startupStalled
        ? 'Agent Hub tidak merespons dalam 30 detik (tahap Menyiapkan Agent Hub)'
        : 'Agent Hub diam tanpa aktivitas total selama 180 detik',
      'menghentikan proses', 'error');
    emit({
      type: 'error',
      text: `Proses AI dihentikan otomatis untuk mencegah hang. ${detail}`.slice(0, 600),
    });
    killChatProc(proc).catch(() => {});
  }, 2000);
  if (typeof watchdog.unref === 'function') watchdog.unref();

  const hardWatchdog = setTimeout(() => {
    if (finished || res.writableEnded) return;
    stallErrorEmitted = true;
    emitStatus('Batas waktu proses tercapai (15 menit)', 'menghentikan proses', 'error');
    emit({ type: 'error', text: 'Batas waktu proses 15 menit tercapai. Proses dihentikan.' });
    killChatProc(proc).catch(() => {});
  }, CHAT_PROCESS_TIMEOUT_MS);
  if (typeof hardWatchdog.unref === 'function') hardWatchdog.unref();

  let stdoutText = '';
  let stderrBuffer = '';
  let stderrAll = '';
  let metaSent = null;

  function stopTimers() {
    clearInterval(heartbeatTimer);
    clearInterval(watchdog);
    clearTimeout(hardWatchdog);
  }

  function handleStderrLine(rawLine) {
    const line = stripAnsi(rawLine).trim();
    if (!line) return;
    if (line.startsWith('[META]')) {
      const rawJson = line.replace(/^\[META\]\s*/, '').trim();
      try {
        const meta = JSON.parse(rawJson);
        metaSent = meta;
        if (!res.writableEnded) {
          res.write(`event: meta\ndata: ${JSON.stringify(meta)}\n\n`);
        }
        emit({ type: 'meta', ...meta });
      } catch (_) {}
      return;
    }
    if (line.startsWith('[THINK]')) {
      const thought = line.replace(/^\[THINK\]\s*/, '').slice(0, 220);
      if (thought) emitStatus(thought, '', 'thought');
      return;
    }
    if (line.startsWith('[STEP]')) {
      const step = line.replace(/^\[STEP\]\s*/, '').slice(0, 180);
      if (step) emitStatus(step, '', 'step');
      return;
    }
    if (line.startsWith('[ERR]')) {
      emitStatus(line.replace(/^\[ERR\]\s*/, '').slice(0, 220), '', 'error');
    }
  }

  // Reset stream in-band dari llm_hub: penanda mengalir di stdout yang sama
  // dengan delta, jadi urutannya terjamin. Teks parsial sesi dibuang total
  // sebelum jawaban model fallback masuk.
  const HUB_RESET_MARKER = '\x1e[RESET]\x1e';
  let hubStdoutPending = '';

  function emitHubDelta(text) {
    const clean = stripAnsi(text);
    if (!clean) return;
    stdoutText += clean;
    emit({ type: 'delta', text: clean });
  }

  function pumpHubStdout() {
    for (;;) {
      const idx = hubStdoutPending.indexOf(HUB_RESET_MARKER);
      if (idx === -1) {
        // Tahan potensi awalan penanda yang terpotong antar chunk.
        let hold = 0;
        for (let k = Math.min(HUB_RESET_MARKER.length - 1, hubStdoutPending.length); k > 0; k--) {
          if (HUB_RESET_MARKER.startsWith(hubStdoutPending.slice(-k))) { hold = k; break; }
        }
        const safe = hubStdoutPending.slice(0, hubStdoutPending.length - hold);
        hubStdoutPending = hubStdoutPending.slice(hubStdoutPending.length - hold);
        if (safe) emitHubDelta(safe);
        return;
      }
      const before = hubStdoutPending.slice(0, idx);
      hubStdoutPending = hubStdoutPending.slice(idx + HUB_RESET_MARKER.length);
      if (before) emitHubDelta(before);
      // Buang teks parsial kandidat yang gagal/timeout dari jawaban final.
      stdoutText = '';
      if (!res.writableEnded) {
        res.write(`event: reset\ndata: ${JSON.stringify({ type: 'reset', session_id: session.id })}\n\n`);
      }
      emit({ type: 'reset', session_id: session.id, text: '' });
      emitStatus('Teks parsial dibatalkan', 'menunggu fallback', 'step');
    }
  }

  proc.stdout.on('data', (chunk) => {
    if (!chunk) return;
    markProgress();
    hubStdoutPending += chunk.toString('utf8');
    pumpHubStdout();
  });

  proc.stderr.on('data', (chunk) => {
    const text = stripAnsi(chunk.toString('utf8'));
    if (text) {
      markProgress();
      lastStderrTail = `${lastStderrTail}${text}`.slice(-600);
    }
    stderrAll += text;
    stderrBuffer += text;
    const lines = stderrBuffer.split(/\r?\n/);
    stderrBuffer = lines.pop() || '';
    for (const line of lines) handleStderrLine(line);
  });

  const unbindClientDisconnect = bindChatClientDisconnect(req, res, () => {
    stopTimers();
    if (activeChatProcs.get(session.id) === proc) {
      // Keep the process registered until its exit event. Session/workspace
      // deletion must still be able to await this writer after client disconnect.
      killChatProc(proc).catch(() => {});
    }
  });
  function cleanup() {
    stopTimers();
    unbindClientDisconnect();
    if (activeChatProcs.get(session.id) === proc) activeChatProcs.delete(session.id);
  }

  proc.on('exit', (code) => {
    finished = true;
    cleanup();
    if (deletedChatSessionIds.has(session.id)) {
      if (!res.writableEnded) res.end();
      return;
    }
    if (stallErrorEmitted) {
      // Error hang sudah dikirim; jangan tampilkan jawaban sukses palsu.
      if (!res.writableEnded) res.end();
      return;
    }
    if (stderrBuffer) handleStderrLine(stderrBuffer);
    if (hubStdoutPending) {
      emitHubDelta(hubStdoutPending);
      hubStdoutPending = '';
    }
    const finalReply = stripAnsi(stdoutText).trim();
    const errTail = cleanStderr(stderrAll).split('\n').slice(-4).join(' ').slice(0, 500);

    const persistReplyAndEmit = (content, type, meta) => {
      try {
        appendSessionMessage(session, 'assistant', content, meta);
        emit({ type, text: content, session_id: session.id, ...(meta ? { meta } : {}) });
      } catch (_) {
        emit({
          type: 'error',
          code: 'SESSION_PERSIST_FAILED',
          text: 'Jawaban dibuat tetapi gagal disimpan ke riwayat. Jangan anggap percakapan ini tersimpan.',
          generated_text: content,
          session_id: session.id,
          persistence_error: true,
        });
      }
    };

    if (code === 0 && finalReply && /^\[ERR\]/i.test(finalReply)) {
      // Kegagalan provider tidak boleh tampil sebagai jawaban sukses.
      const cleanError = finalReply.replace(/^\[ERR\]\s*/i, '').trim();
      persistReplyAndEmit(cleanError, 'error', metaSent);
    } else if (code === 0 && finalReply) {
      persistReplyAndEmit(finalReply, 'done', metaSent);
    } else {
      const fallback = String(finalReply || errTail || `Agent Hub keluar dengan kode ${code}`)
        .replace(/^\[ERR\]\s*/i, '')
        .trim();
      persistReplyAndEmit(fallback, 'error');
    }
    if (!res.writableEnded) res.end();
  });

  proc.on('error', (err) => {
    finished = true;
    cleanup();
    if (!stallErrorEmitted) {
      emit({ type: 'error', text: `Gagal menjalankan Agent Hub: ${stripAnsi(err.message)}` });
    }
    if (!res.writableEnded) res.end();
  });
}

async function handleChat(req, res) {
  let body;
  try {
    body = await readJsonBody(req);
  } catch (error) {
    return sendJsonBodyError(res, error, { status: 'error', error: 'JSON tidak valid' });
  }

  const userMsg = String(body.message || '').trim();
  if (!userMsg) {
    return sendJson(res, 400, { status: 'error', error: 'Pesan kosong' });
  }

  // V3.8: Semua percakapan memakai Unified Agent Hub (Auto router + live verification).
  return handleHubChat(req, res, body, userMsg);
}

// ── Media Engine & Stock Operations ─────────────────────────────────────────

function isExecutableFile(filePath, minimumBytes = 1) {
  try {
    const stat = fs.statSync(filePath);
    if (!stat.isFile() || stat.size < minimumBytes) return false;
    fs.accessSync(filePath, fs.constants.X_OK);
    return true;
  } catch (_) {
    return false;
  }
}

function findExecutableYtDlpPath() {
  // media_fetcher._ensure_cache_bin() and every caller use this canonical path.
  // A package at PREFIX/bin is not usable by the current media-fetcher flow.
  const candidate = path.join(HOME_DIR, '.cache', 'bin', 'yt-dlp');
  return isExecutableFile(candidate, 10000) ? candidate : null;
}

function parseYtDlpVersionOutput(output) {
  const version = String(output || '').trim();
  if (!/^\d{4}\.\d{2}\.\d{2}(?:\.\d+)?$/.test(version)) {
    throw new Error('Executable yt-dlp tidak mengembalikan versi yang valid');
  }
  return version;
}

function getMediaConfig() {
  let keys = { pexelsKey: '', pixabayKey: '' };
  try {
    if (fs.existsSync(MEDIA_KEYS_FILE)) {
      keys = JSON.parse(fs.readFileSync(MEDIA_KEYS_FILE, 'utf8'));
    }
  } catch (_) {}

  const ytdlpReady = Boolean(findExecutableYtDlpPath());

  return {
    pexelsConfigured: !!(keys && keys.pexelsKey && keys.pexelsKey.trim()),
    pixabayConfigured: !!(keys && keys.pixabayKey && keys.pixabayKey.trim()),
    ytdlpReady: !!ytdlpReady,
    wikimediaActive: true,
    active: true,
  };
}

function saveMediaConfig(data) {
  fs.mkdirSync(path.dirname(MEDIA_KEYS_FILE), { recursive: true });
  let existing = {};
  try {
    if (fs.existsSync(MEDIA_KEYS_FILE)) {
      existing = JSON.parse(fs.readFileSync(MEDIA_KEYS_FILE, 'utf8'));
    }
  } catch (_) {}
  const merged = {
    ...existing,
    pexelsKey: typeof data.pexelsKey === 'string' ? data.pexelsKey.trim() : (existing.pexelsKey || ''),
    pixabayKey: typeof data.pixabayKey === 'string' ? data.pixabayKey.trim() : (existing.pixabayKey || ''),
    updated_at: new Date().toISOString(),
  };
  fs.writeFileSync(MEDIA_KEYS_FILE, JSON.stringify(merged, null, 2));
  return getMediaConfig();
}

function shouldEnsureYtDlpBeforeSearch(type, source) {
  return String(type || 'video') === 'video' && String(source || 'auto') === 'ytdlp';
}

async function ensureYtDlpReady(runUpdate = updateYtdlp) {
  let installedPath = findExecutableYtDlpPath();
  if (installedPath) return installedPath;
  await runUpdate();
  installedPath = findExecutableYtDlpPath();
  if (!installedPath) {
    throw new Error('yt-dlp belum tersedia setelah proses pembaruan');
  }
  return installedPath;
}

async function searchMedia(body) {
  const pythonBin = resolvePythonBin();
  const fetcherScript = path.join(CONTENT_STUDIO_DIR, 'engine', 'media_fetcher.py');
  if (!fs.existsSync(fetcherScript)) {
    throw new Error('Script media_fetcher.py tidak ditemukan di engine/');
  }

  const query = String(body.query || '').trim();
  if (!query) throw new Error('Query pencarian tidak boleh kosong');

  const source = String(body.source || 'auto').trim();
  const type = String(body.type || 'video').trim();
  const orientation = String(body.orientation || 'all').trim();
  const limit = Math.max(1, Math.min(20, parseInt(body.limit || '8', 10)));

  if (shouldEnsureYtDlpBeforeSearch(type, source)) {
    await ensureYtDlpReady();
  }

  const args = [
    fetcherScript, 'search',
    '--query', query,
    '--source', source,
    '--type', type,
    '--orientation', orientation,
    '--limit', String(limit)
  ];

  const env = withMediaKeysEnv(getAntigravityEnv(false));
  env.CONTENTSTUDIO_ROOT = CONTENT_STUDIO_DIR;
  env.BRIDGE_PORT = String(PORT);

  let child;
  try {
    child = await execFileAsync(pythonBin, args, { env, cwd: CONTENT_STUDIO_DIR, timeout: 45000 });
  } catch (error) {
    const diagnostic = stripAnsi(String(error && error.stderr || '')).split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean)
      .reverse()
      .find((line) => line.startsWith('[ERROR]'));
    throw new Error(
      diagnostic
        ? diagnostic.replace(/^\[ERROR\]\s*/, '')
        : String(error && error.message || 'Pencarian media gagal'),
    );
  }

  const cleanOut = stripAnsi(child.stdout || '').trim();
  try {
    const parsed = JSON.parse(cleanOut);
    if (!Array.isArray(parsed)) throw new Error('hasil pencarian bukan array');
    return parsed;
  } catch (error) {
    throw new Error('Respons pencarian media tidak valid: ' + String(error.message || error));
  }
}

async function downloadMedia(body) {
  const pythonBin = resolvePythonBin();
  const fetcherScript = path.join(CONTENT_STUDIO_DIR, 'engine', 'media_fetcher.py');
  if (!fs.existsSync(fetcherScript)) {
    throw new Error('Script media_fetcher.py tidak ditemukan di engine/');
  }

  const url = String(body.url || '').trim();
  if (!url) throw new Error('URL unduhan tidak boleh kosong');

  await ensureYtDlpReady();
  const args = [fetcherScript, 'download', '--url', url];
  if (body.filename) args.push('--filename', String(body.filename).trim());
  if (body.project) args.push('--project', path.basename(String(body.project).trim()));
  if (body.audioOnly || body.audio_only) args.push('--audio-only');
  if (body.start) args.push('--start', String(body.start).trim());
  if (body.end) args.push('--end', String(body.end).trim());

  const env = withMediaKeysEnv(getAntigravityEnv(false));
  env.CONTENTSTUDIO_ROOT = CONTENT_STUDIO_DIR;
  env.BRIDGE_PORT = String(PORT);

  // Timeout aman 10 menit (600.000 ms) untuk video panjang
  const { stdout } = await execFileAsync(pythonBin, args, { env, cwd: CONTENT_STUDIO_DIR, timeout: 600000 });
  const cleanOut = stripAnsi(stdout).trim();
  try {
    return JSON.parse(cleanOut);
  } catch (e) {
    return { status: 'ok', raw: cleanOut };
  }
}

async function updateYtdlp() {
  const pythonBin = resolvePythonBin();
  const fetcherScript = path.join(CONTENT_STUDIO_DIR, 'engine', 'media_fetcher.py');
  if (!fs.existsSync(fetcherScript)) {
    throw new Error('Script media_fetcher.py tidak ditemukan di engine/');
  }

  const env = getAntigravityEnv(false);
  env.BRIDGE_PORT = String(PORT);

  const updater = await execFileAsync(
    pythonBin,
    [fetcherScript, 'update-ytdlp'],
    { env, cwd: CONTENT_STUDIO_DIR, timeout: 90000 },
  );
  const updaterOutput = stripAnsi([updater.stdout, updater.stderr].filter(Boolean).join('\\n')).trim();
  const installed = updaterOutput.match(/yt-dlp (\d{4}\.\d{2}\.\d{2}(?:\.\d+)?) atomically installed/);
  if (!installed) {
    throw new Error('Updater tidak mengonfirmasi instalasi yt-dlp yang terverifikasi');
  }

  // Execute the candidate only after the updater's Python process has exited.
  // This keeps nested Python interpreters out of the multi-threaded updater.
  const ytdlpPath = path.join(HOME_DIR, '.cache', 'bin', 'yt-dlp');
  if (!isExecutableFile(ytdlpPath, 10000)) {
    throw new Error('Binary yt-dlp hasil update tidak ada atau tidak executable');
  }
  const verified = await execFileAsync(
    ytdlpPath,
    ['--version'],
    { env, cwd: CONTENT_STUDIO_DIR, timeout: 20000 },
  );
  const version = parseYtDlpVersionOutput(verified.stdout);
  if (version !== installed[1]) {
    throw new Error('Versi yt-dlp yang dijalankan tidak cocok dengan release yang diverifikasi');
  }
  return {
    status: 'ok',
    version,
    path: path.relative(HOME_DIR, ytdlpPath),
    raw: updaterOutput,
  };
}

function listStudioSkills() {
  const skills = [];
  const searchDirs = [
    path.join(CONTENT_STUDIO_DIR, '.agents', 'skills'),
    path.join(HOME_DIR, '.gemini', 'antigravity-app', 'builtin', 'skills'),
  ];
  const seenIds = new Set();

  for (const sDir of searchDirs) {
    if (!fs.existsSync(sDir)) continue;
    try {
      const entries = fs.readdirSync(sDir, { withFileTypes: true });
      for (const entry of entries) {
        if (!entry.isDirectory()) continue;
        const skillName = entry.name;
        if (seenIds.has(skillName)) continue;
        const skillMd = path.join(sDir, skillName, 'SKILL.md');
        let title = skillName;
        let desc = 'Antigravity specialized agent skill';
        if (fs.existsSync(skillMd)) {
          try {
            const raw = fs.readFileSync(skillMd, 'utf8');
            const nameMatch = raw.match(/^name:\s*(.+)$/m);
            const descMatch = raw.match(/^description:\s*(.+)$/m);
            if (nameMatch) title = nameMatch[1].trim();
            if (descMatch) desc = descMatch[1].trim();
          } catch (_) {}
        }
        seenIds.add(skillName);
        skills.push({
          id: skillName,
          name: title,
          description: desc,
          path: path.relative(CONTENT_STUDIO_DIR, path.join(sDir, skillName)) || skillName,
          enabled: true,
        });
      }
    } catch (_) {}
  }
  return skills;
}

function listMcpServers() {
  const mcpList = [];
  const possibleConfigs = [
    path.join(HOME_DIR, '.gemini', 'config', 'mcp_config.json'),
    path.join(HOME_DIR, '.config', 'antigravity', 'mcp_config.json'),
  ];

  for (const cfgPath of possibleConfigs) {
    if (!fs.existsSync(cfgPath)) continue;
    try {
      const raw = fs.readFileSync(cfgPath, 'utf8');
      const parsed = JSON.parse(raw);
      const servers = parsed.mcpServers || {};
      for (const [id, srv] of Object.entries(servers)) {
        mcpList.push({
          id,
          name: id,
          type: srv.serverUrl ? 'Remote' : 'Local CLI',
          target: srv.serverUrl || (srv.command ? `${srv.command} ${(srv.args || []).join(' ')}` : ''),
          status: 'Configured',
        });
      }
      if (mcpList.length > 0) break;
    } catch (_) {}
  }

  if (mcpList.length === 0) {
    const mcpFolder = path.join(HOME_DIR, '.gemini', 'antigravity-app', 'mcp');
    if (fs.existsSync(mcpFolder)) {
      try {
        const dirs = fs.readdirSync(mcpFolder, { withFileTypes: true });
        for (const d of dirs) {
          if (d.isDirectory()) {
            mcpList.push({
              id: d.name,
              name: d.name,
              type: 'Tool Server',
              target: path.join(mcpFolder, d.name),
              status: 'Ready',
            });
          }
        }
      } catch (_) {}
    }
  }

  return mcpList;
}

// ── HTTP Router ─────────────────────────────────────────────────────────────

const server = http.createServer(async (req, res) => {
  req.on('error', () => {});
  res.on('error', () => {});
  const urlObj = new URL(req.url, `http://${HOST}:${PORT}`);
  const pathname = urlObj.pathname;
  const query = Object.fromEntries(urlObj.searchParams.entries());

  // Semua endpoint bridge wajib memakai token privat aplikasi.
  // Token query hanya diterima untuk GET stream/thumbnail.
  const expectedToken = BRIDGE_AUTH_TOKEN;
  const authorized = isBridgeRequestAuthorized(req, urlObj, expectedToken);
  if (!authorized) {
    const configured = /^[A-Za-z0-9_-]{43}$/.test(expectedToken);
    return sendJson(res, configured ? 401 : 503, {
      status: 'error',
      error: configured ? 'Autentikasi bridge diperlukan' : 'Autentikasi bridge belum dikonfigurasi',
    });
  }

  if (req.method === 'GET' && pathname === '/health') {
    const st = readState();
    let active;
    try {
      active = ensureActiveSession();
    } catch (_) {
      return sendJson(res, 503, {
        status: 'error',
        code: 'SESSION_PERSIST_FAILED',
        error: 'Health check gagal karena riwayat sesi tidak dapat disimpan',
      });
    }
    const authenticated = fs.existsSync(AUTH_MARKER_FILE);
    return sendJson(res, 200, {
      status: 'ok',
      engine: 'antigravity',
      authenticated: authenticated,
      logged_in: authenticated,
      active_session_id: active.id,
      active_workspace: st.active_workspace || '',
      antigravity_installed: fs.existsSync(ANTIGRAVITY_BIN),
      pty_bridge_available: Boolean(resolvePtyBridge()),
    });
  }

  // ── Channels Endpoints ────────────────────────────────────────────────────
  if (req.method === 'GET' && pathname === '/channels') {
    try {
      const channels = readChannels();
      return sendJson(res, 200, { status: 'ok', channels });
    } catch (error) {
      return sendJson(res, 503, {
        status: 'error',
        code: error.code || 'PERSISTENCE_READ_FAILED',
        error: error.message || 'Daftar channel tidak dapat dibaca',
      });
    }
  }

  if (req.method === 'POST' && pathname === '/channels') {
    let body = {};
    try { body = await readJsonBody(req); } catch (error) {
      if (rejectJsonBodyReadFailure(res, error)) return;
    }
    try {
      const chan = createChannel(body);
      return sendJson(res, 200, { status: 'ok', channel: chan });
    } catch (e) {
      return sendJson(res, /^PERSISTENCE_/.test(e.code || '') ? 503 : 400, { status: 'error', code: e.code, error: e.message || 'Gagal membuat channel' });
    }
  }

  const chanMatch = pathname.match(/^\/channels\/([^\/]+)$/);
  if (req.method === 'PUT' && chanMatch) {
    const chanId = decodeURIComponent(chanMatch[1]);
    let body = {};
    try { body = await readJsonBody(req); } catch (error) {
      if (rejectJsonBodyReadFailure(res, error)) return;
    }
    try {
      const updated = updateChannel(chanId, body);
      return sendJson(res, 200, { status: 'ok', channel: updated });
    } catch (e) {
      return sendJson(res, /^PERSISTENCE_/.test(e.code || '') ? 503 : 400, { status: 'error', code: e.code, error: e.message || 'Gagal memperbarui channel' });
    }
  }

  if (req.method === 'DELETE' && chanMatch) {
    const chanId = decodeURIComponent(chanMatch[1]);
    try {
      const result = deleteChannel(chanId);
      return sendJson(res, 200, { status: 'ok', ...result });
    } catch (e) {
      return sendJson(res, /^PERSISTENCE_/.test(e.code || '') ? 503 : 400, { status: 'error', code: e.code, error: e.message || 'Gagal menghapus channel' });
    }
  }

  const chanDnaMatch = pathname.match(/^\/channels\/([^\/]+)\/extract-dna$/);
  if (req.method === 'POST' && chanDnaMatch) {
    const chanId = decodeURIComponent(chanDnaMatch[1]);
    let body = {};
    try { body = await readJsonBody(req); } catch (error) {
      if (rejectJsonBodyReadFailure(res, error)) return;
    }
    try {
      const updated = await extractChannelDna(chanId, body.reference_text || body.text || '');
      return sendJson(res, 200, { status: 'ok', channel: updated });
    } catch (e) {
      return sendJson(res, /^PERSISTENCE_/.test(e.code || '') ? 503 : 400, { status: 'error', code: e.code, error: e.message || 'Gagal mengekstrak DNA channel' });
    }
  }

  // ── Workspace Endpoints ───────────────────────────────────────────────────
  if (req.method === 'GET' && pathname === '/workspaces') {
    const index = getWorkspaceIndexResult();
    if (!index.ok) {
      return sendJson(res, 503, {
        status: 'error',
        code: 'WORKSPACE_INDEX_UNAVAILABLE',
        error: index.error,
      });
    }
    const st = readState();
    return sendJson(res, 200, {
      status: 'ok',
      active_workspace: st.active_workspace || '',
      workspaces: index.workspaces,
    });
  }

  if (req.method === 'POST' && pathname === '/workspaces') {
    let body = {};
    try { body = await readJsonBody(req); } catch (error) {
      if (rejectJsonBodyReadFailure(res, error)) return;
    }
    try {
      const created = createWorkspace(body.name, body.channel_id || body.channelId || null);
      const st = readState();
      st.active_workspace = created.name;
      writeState(st);
      return sendJson(res, 200, { status: 'ok', workspace: created });
    } catch (e) {
      const statusCode = ['RENDER_IN_PROGRESS', 'WORKSPACE_DELETING', 'WORKSPACE_EXISTS'].includes(e.code)
        ? 409
        : (/^PERSISTENCE_/.test(e.code || '') ? 503 : 400);
      return sendJson(res, statusCode, { status: 'error', code: e.code, error: e.message || 'Gagal membuat workspace' });
    }
  }

  const wsProjMatch = pathname.match(/^\/workspaces\/([^\/]+)\/project$/);
  if (req.method === 'GET' && wsProjMatch) {
    const wsName = decodeURIComponent(wsProjMatch[1]);
    try {
      const proj = readWorkspaceProject(wsName);
      return sendJson(res, 200, { status: 'ok', workspace: wsName, project: proj });
    } catch (e) {
      return sendJson(res, 404, { status: 'error', error: e.message || 'Gagal membaca project.json' });
    }
  }

  if (req.method === 'PUT' && wsProjMatch) {
    const wsName = decodeURIComponent(wsProjMatch[1]);
    let body = {};
    try { body = await readJsonBody(req); } catch (error) {
      if (rejectJsonBodyReadFailure(res, error)) return;
    }
    try {
      const updated = writeWorkspaceProject(wsName, body.project || body);
      return sendJson(res, 200, { status: 'ok', workspace: wsName, project: updated });
    } catch (e) {
      return sendJson(res, 400, { status: 'error', error: e.message || 'Gagal menyimpan project.json' });
    }
  }

  const wsFilesMatch = pathname.match(/^\/workspaces\/([^\/]+)\/files$/);
  if (req.method === 'GET' && wsFilesMatch) {
    const wsName = decodeURIComponent(wsFilesMatch[1]);
    const files = scanWorkspaceFiles(wsName);
    if (!files) {
      return sendJson(res, 404, { status: 'error', error: `Workspace "${wsName}" tidak ditemukan` });
    }
    return sendJson(res, 200, { status: 'ok', workspace: wsName, files });
  }

  const wsDeleteMatch = pathname.match(/^\/workspaces\/([^\/]+)$/);
  if (req.method === 'DELETE' && wsDeleteMatch) {
    const wsName = decodeURIComponent(wsDeleteMatch[1]);
    try {
      const result = await deleteWorkspace(wsName);
      return sendJson(res, 200, { status: 'ok', ...result });
    } catch (e) {
      const statusCode = ['RENDER_IN_PROGRESS', 'WORKSPACE_DELETING'].includes(e.code) ? 409 : 400;
      return sendJson(res, statusCode, { status: 'error', error: e.message || 'Gagal menghapus workspace' });
    }
  }

  const wsRenderMatch = pathname.match(/^\/workspaces\/([^\/]+)\/render$/);
  if (req.method === 'POST' && wsRenderMatch) {
    const wsName = decodeURIComponent(wsRenderMatch[1]);
    const cleanName = path.basename(wsName);
    const wsPath = path.join(WORKSPACES_DIR, cleanName);
    if (!fs.existsSync(wsPath)) {
      return sendJson(res, 404, { status: 'error', error: `Workspace "${cleanName}" tidak ditemukan` });
    }
    try {
      assertWorkspaceNotRendering(cleanName);
    } catch (error) {
      return sendJson(res, 409, { status: 'error', error: error.message });
    }

    let proj;
    try {
      proj = readWorkspaceProject(cleanName);
    } catch (e) {
      return sendJson(res, 400, { status: 'error', error: e.message || 'Gagal membaca project.json' });
    }

    if (!Array.isArray(proj.scenes) || proj.scenes.length === 0) {
      return sendJson(res, 400, { status: 'error', error: 'Tambahkan minimal 1 adegan sebelum render' });
    }

    const existingJob = renderJobs.get(cleanName);
    if (existingJob && existingJob.status === 'running') {
      return sendJson(res, 200, { status: 'ok', job_id: existingJob.id, message: 'Render job already running' });
    }

    let body = {};
    try { body = await readJsonBody(req); } catch (error) {
      if (rejectJsonBodyReadFailure(res, error)) return;
    }

    const job = createTrackedRenderJob({
      id: `render_${Date.now()}_${Math.random().toString(36).substring(2, 6)}`,
      workspace: cleanName,
      status: 'running',
      progress: 5,
      step: 'Memulai pipeline render...',
      output_file: null,
      size: 0,
      error: null,
      cancel_requested: false,
      created_at: new Date().toISOString(),
    }, RENDER_JOBS_DIR);
    renderJobs.set(cleanName, job);

    executeRenderPipeline(cleanName, proj, body, job).catch((err) => {
      const cancelled = Boolean(job.cancel_requested) || err.code === 'RENDER_CANCELLED';
      const status = cancelled ? 'cancelled' : 'error';
      const message = err.message || 'Render error';
      const updates = {
        status,
        error: message,
        step: (cancelled ? 'Render dibatalkan: ' : 'Gagal: ') + message,
      };
      try {
        job.status = updates.status;
        job.error = updates.error;
        job.step = updates.step;
      } catch (persistError) {
        // The durable manifest may be unwritable (for example, ENOSPC).
        // Keep the failure visible to the running client without pretending
        // this fallback state survived a Bridge restart.
        try {
          updateRenderJobInMemory(job, {
            ...updates,
            error: message + ' (status render tidak dapat disimpan)',
            persistence_error: true,
          });
        } catch (stateError) {
          console.error('[RENDER_JOB_STATE_FAILED]', {
            job_id: job.id,
            code: stateError && stateError.code ? stateError.code : 'UNKNOWN',
          });
        }
        console.error('[RENDER_JOB_PERSIST_FAILED]', {
          job_id: job.id,
          code: persistError && persistError.code ? persistError.code : 'UNKNOWN',
        });
      }
    });

    return sendJson(res, 200, { status: 'ok', job_id: job.id, message: 'Render job started' });
  }

  const wsRenderStatusMatch = pathname.match(/^\/workspaces\/([^\/]+)\/render\/status$/);
  if (req.method === 'GET' && wsRenderStatusMatch) {
    const wsName = decodeURIComponent(wsRenderStatusMatch[1]);
    const cleanName = path.basename(wsName);
    const job = renderJobs.get(cleanName);
    if (!job) {
      return sendJson(res, 200, {
        status: 'idle',
        progress: 0,
        step: 'Belum ada proses render',
        output_file: null,
        size: 0,
        error: null,
      });
    }
    return sendJson(res, 200, job);
  }

  const wsRenderCancelMatch = pathname.match(/^\/workspaces\/([^\/]+)\/render\/cancel$/);
  if (req.method === 'POST' && wsRenderCancelMatch) {
    const wsName = decodeURIComponent(wsRenderCancelMatch[1]);
    const cleanName = path.basename(wsName);
    const result = requestRenderCancellation(cleanName);
    if (!result.ok) {
      return sendJson(res, result.code === 'CANCEL_SIGNAL_FAILED' ? 503 : 409, {
        status: 'error',
        code: result.code,
        error: result.error || 'Tidak ada render aktif yang dapat dibatalkan',
        job: result.job,
      });
    }
    return sendJson(res, 202, {
      status: 'ok',
      message: 'Permintaan pembatalan render diterima',
      job: result.job,
    });
  }

  const wsSavePatMatch = pathname.match(/^\/workspaces\/([^\/]+)\/save-as-pattern$/);
  if (req.method === 'POST' && wsSavePatMatch) {
    const wsName = decodeURIComponent(wsSavePatMatch[1]);
    let body = {};
    try { body = await readJsonBody(req); } catch (error) {
      if (rejectJsonBodyReadFailure(res, error)) return;
    }
    try {
      const pat = saveWorkspaceAsPattern(wsName, body);
      return sendJson(res, 200, { status: 'ok', pattern: pat });
    } catch (e) {
      return sendJson(res, 400, { status: 'error', error: e.message || 'Gagal menyimpan pola dari proyek' });
    }
  }

  const wsApplyPatMatch = pathname.match(/^\/workspaces\/([^\/]+)\/apply-pattern$/);
  if (req.method === 'POST' && wsApplyPatMatch) {
    const wsName = decodeURIComponent(wsApplyPatMatch[1]);
    let body = {};
    try { body = await readJsonBody(req); } catch (error) {
      if (rejectJsonBodyReadFailure(res, error)) return;
    }
    try {
      const updatedProj = applyPatternToWorkspace(wsName, body);
      return sendJson(res, 200, { status: 'ok', project: updatedProj, scenes: updatedProj.scenes || [] });
    } catch (e) {
      return sendJson(res, /^PERSISTENCE_/.test(e.code || '') ? 503 : 400, { status: 'error', code: e.code, error: e.message || 'Gagal menerapkan pola ke proyek' });
    }
  }

  const wsPromoteDnaMatch = pathname.match(/^\/workspaces\/([^\/]+)\/promote-dna$/);
  if (req.method === 'POST' && wsPromoteDnaMatch) {
    const wsName = decodeURIComponent(wsPromoteDnaMatch[1]);
    try {
      const result = promoteWorkspaceDna(wsName);
      return sendJson(res, 200, { status: 'ok', ...result });
    } catch (e) {
      return sendJson(res, /^PERSISTENCE_/.test(e.code || '') ? 503 : 400, { status: 'error', code: e.code, error: e.message || 'Gagal mempromosikan ritme ke DNA channel' });
    }
  }

  const wsSyncVoMatch = pathname.match(/^\/workspaces\/([^\/]+)\/sync-vo-duration$/);
  if (req.method === 'POST' && wsSyncVoMatch) {
    const wsName = decodeURIComponent(wsSyncVoMatch[1]);
    try {
      const result = await syncVoDuration(wsName);
      return sendJson(res, 200, result);
    } catch (e) {
      return sendJson(res, 400, { status: 'error', error: e.message || 'Gagal sinkronisasi durasi audio VO' });
    }
  }

  const wsPubKitMatch = pathname.match(/^\/workspaces\/([^\/]+)\/publish-kit$/);
  if (req.method === 'POST' && wsPubKitMatch) {
    const wsName = decodeURIComponent(wsPubKitMatch[1]);
    try {
      const kit = await generatePublishKit(wsName);
      return sendJson(res, 200, { status: 'ok', publish_kit: kit });
    } catch (e) {
      return sendJson(res, /^PERSISTENCE_/.test(e.code || '') ? 503 : 400, { status: 'error', code: e.code, error: e.message || 'Gagal membuat Publish Kit' });
    }
  }

  // ── Living Patterns Endpoints ─────────────────────────────────────────────
  if (req.method === 'GET' && pathname === '/patterns') {
    try {
      const patterns = readPatterns();
      return sendJson(res, 200, { status: 'ok', patterns });
    } catch (error) {
      return sendJson(res, 503, {
        status: 'error',
        code: error.code || 'PERSISTENCE_READ_FAILED',
        error: error.message || 'Daftar pola tidak dapat dibaca',
      });
    }
  }

  if (req.method === 'POST' && pathname === '/patterns') {
    let body = {};
    try { body = await readJsonBody(req); } catch (error) {
      if (rejectJsonBodyReadFailure(res, error)) return;
    }
    try {
      const created = createPattern(body);
      return sendJson(res, 200, { status: 'ok', pattern: created });
    } catch (e) {
      return sendJson(res, /^PERSISTENCE_/.test(e.code || '') ? 503 : 400, { status: 'error', code: e.code, error: e.message || 'Gagal membuat pola ritme' });
    }
  }

  const patDeleteMatch = pathname.match(/^\/patterns\/([^\/]+)$/);
  if (req.method === 'DELETE' && patDeleteMatch) {
    const patId = decodeURIComponent(patDeleteMatch[1]);
    try {
      const result = deletePattern(patId);
      return sendJson(res, 200, { status: 'ok', ...result });
    } catch (e) {
      return sendJson(res, /^PERSISTENCE_/.test(e.code || '') ? 503 : 400, { status: 'error', code: e.code, error: e.message || 'Gagal menghapus pola ritme' });
    }
  }

  // ── Asset Library Endpoints ───────────────────────────────────────────────
  if (req.method === 'GET' && pathname === '/library') {
    const category = urlObj.searchParams.get('category');
    const assets = listLibraryAssets(category);
    return sendJson(res, 200, { status: 'ok', assets });
  }

  const libDeleteMatch = pathname.match(/^\/library\/([^\/]+)\/([^\/]+)$/);
  if (req.method === 'DELETE' && libDeleteMatch) {
    const cat = decodeURIComponent(libDeleteMatch[1]);
    const name = decodeURIComponent(libDeleteMatch[2]);
    try {
      const result = deleteLibraryAsset(cat, name);
      return sendJson(res, 200, { status: 'ok', ...result });
    } catch (e) {
      return sendJson(res, 400, { status: 'error', error: e.message || 'Gagal menghapus aset library' });
    }
  }

  if (req.method === 'POST' && pathname === '/library/copy-to-workspace') {
    let body = {};
    try { body = await readJsonBody(req); } catch (error) {
      if (rejectJsonBodyReadFailure(res, error)) return;
    }
    try {
      const result = copyLibraryAssetToWorkspace(
        body.category,
        body.file_name || body.fileName || body.filename || body.name,
        body.workspace,
        body.target_dir
      );
      return sendJson(res, 200, { status: 'ok', ...result });
    } catch (e) {
      return sendJson(res, 400, { status: 'error', error: e.message || 'Gagal menyalin aset ke workspace' });
    }
  }

  // ── Sessions Endpoints ────────────────────────────────────────────────────
  if (req.method === 'GET' && pathname === '/sessions') {
    const st = readState();
    const sessions = listSessions();
    return sendJson(res, 200, {
      status: 'ok',
      active_session_id: st.active_session_id || (sessions[0] ? sessions[0].id : ''),
      active_workspace: st.active_workspace || '',
      sessions,
    });
  }

  if (req.method === 'GET' && pathname.startsWith('/sessions/')) {
    const id = pathname.slice('/sessions/'.length);
    const ses = loadSession(id);
    if (!ses) return sendJson(res, 404, { status: 'error', error: 'Sesi tidak ditemukan' });
    const st = readState();
    st.active_session_id = ses.id;
    if (ses.workspace) st.active_workspace = ses.workspace;
    writeState(st);
    return sendJson(res, 200, { status: 'ok', session: ses });
  }

  if (req.method === 'POST' && pathname === '/sessions') {
    let body = {};
    try { body = await readJsonBody(req); } catch (error) {
      if (rejectJsonBodyReadFailure(res, error)) return;
    }
    if (body.id) {
      const existing = loadSession(body.id);
      if (existing) {
        const st = readState();
        st.active_session_id = existing.id;
        if (existing.workspace) st.active_workspace = existing.workspace;
        writeState(st);
        return sendJson(res, 200, { status: 'ok', session: existing });
      }
    }
    try {
      const created = createSession(body.title || 'Sesi Baru', body.workspace || '');
      return sendJson(res, 200, { status: 'ok', session: created });
    } catch (_) {
      return sendJson(res, 503, {
        status: 'error',
        code: 'SESSION_PERSIST_FAILED',
        error: 'Sesi baru tidak dapat disimpan',
      });
    }
  }

  if (req.method === 'DELETE' && pathname.startsWith('/sessions/')) {
    const id = path.basename(pathname.slice('/sessions/'.length));
    if (!(await terminateChatSession(id))) {
      return sendJson(res, 500, { status: 'error', error: 'Tidak dapat mengamankan penghapusan sesi' });
    }
    const filePath = path.join(SESSIONS_DIR, `${id}.json`);
    if (fs.existsSync(filePath)) {
      fs.unlinkSync(filePath);
    }
    const st = readState();
    if (st.active_session_id === id) {
      st.active_session_id = '';
      writeState(st);
    }
    return sendJson(res, 200, { status: 'ok', deleted: id });
  }


  // ── Unified Agent Hub Endpoints (V3.8) ────────────────────────────────────
  if (req.method === 'GET' && pathname === '/api/models') {
    try {
      const { catalog, usage } = await buildHubCatalog();
      const verifiedProviders = (catalog.providers || []).filter((p) => {
        if (p.id === 'antigravity') return true;
        return Array.isArray(p.models) && p.models.length > 0;
      });
      return sendJson(res, 200, {
        status: 'ok',
        auto: { provider: 'auto', label: 'Auto (Terbaik per Tugas)' },
        active_provider: catalog.active_provider,
        active_model: catalog.active_model,
        reasoning_effort: catalog.reasoning_effort,
        auto_fallback: catalog.auto_fallback,
        fallback_order: catalog.fallback_order,
        providers: verifiedProviders,
        quota: usage.providers || {},
        usage_day: usage.day || '',
        usage_month: usage.month || '',
        last_sync: usage.last_sync || '',
      });
    } catch (e) {
      return sendJson(res, 500, { status: 'error', error: e.message });
    }
  }

  if (req.method === 'POST' && pathname === '/api/settings/providers/test') {
    let body;
    try { body = await readJsonBody(req); } catch (error) { return sendJsonBodyError(res, error, { ok: false, error: 'JSON tidak valid' }); }
    const provider = String(body.provider || '').toLowerCase().trim();
    const key = String(body.api_key || body.key || '').trim();
    const baseUrl = String(body.base_url || '').trim();
    const modelId = String(body.model_id || body.model || '').trim();
    const args = ['engine/provider_config.py', 'test-provider', '--provider', provider, '--stdin-json'];
    try {
      const result = await runStudioPythonWithStdin(
        args,
        JSON.stringify({ api_key: key, base_url: baseUrl, model_id: modelId }),
        30000,
      );
      return sendJson(res, 200, result);
    } catch (e) {
      return sendJson(res, 200, { ok: false, error: e.message || 'Gagal memverifikasi provider' });
    }
  }

  if (req.method === 'GET' && pathname === '/api/providers/status') {
    const provider = String(query.provider || 'antigravity').toLowerCase().trim();
    const force = String(query.force || '') === '1';
    const args = ['engine/provider_config.py', 'cli-status', '--provider', provider];
    if (force) args.push('--force');
    try {
      const result = await runStudioPython(args, 30000);
      return sendJson(res, 200, result);
    } catch (e) {
      return sendJson(res, 200, { status: 'error', provider, auth_status: 'unavailable', authenticated: false, error: e.message });
    }
  }

  // Login interaktif headless: backend membuka sesi login, menangkap URL OAuth
  // Google, dan mempertahankan proses hidup menunggu kode di stdin (3 menit).
  if (req.method === 'POST' && pathname === '/api/providers/login') {
    let body;
    try { body = await readJsonBody(req); } catch (error) { return sendJsonBodyError(res, error, { ok: false, error: 'JSON tidak valid' }); }
    const provider = String(body.provider || 'antigravity').toLowerCase().trim();
    try {
      const result = await runStudioPython(
        ['engine/provider_config.py', 'cli-login', '--provider', provider, '--wait', '30'], 45000);
      return sendJson(res, 200, result);
    } catch (e) {
      return sendJson(res, 200, { ok: false, provider, state: 'failed', url: '', error: e.message || 'Login CLI gagal' });
    }
  }

  if (req.method === 'GET' && pathname === '/api/providers/login/status') {
    const provider = String(query.provider || 'antigravity').toLowerCase().trim();
    try {
      const result = await runStudioPython(
        ['engine/provider_config.py', 'cli-login-status', '--provider', provider], 20000);
      return sendJson(res, 200, result);
    } catch (e) {
      return sendJson(res, 200, { ok: false, provider, state: 'failed', error: e.message });
    }
  }

  if (req.method === 'POST' && pathname === '/api/providers/login/code') {
    let body;
    try { body = await readJsonBody(req); } catch (error) { return sendJsonBodyError(res, error, { ok: false, error: 'JSON tidak valid' }); }
    const provider = String(body.provider || 'antigravity').toLowerCase().trim();
    const code = String(body.code || '').trim();
    if (!code) {
      return sendJson(res, 400, { ok: false, provider, error: 'Kode otorisasi kosong' });
    }
    try {
      const result = await runStudioPythonWithStdin(
        ['engine/provider_config.py', 'cli-login-code', '--provider', provider, '--stdin-json'],
        JSON.stringify({ code }),
        40000,
      );
      return sendJson(res, 200, result);
    } catch (e) {
      return sendJson(res, 200, { ok: false, provider, state: 'failed', error: e.message || 'Kode login gagal dikirim' });
    }
  }

  if (req.method === 'POST' && pathname === '/api/models/refresh') {
    try {
      const result = await runStudioPython(['engine/usage_tracker.py', 'refresh'], 90000);
      return sendJson(res, 200, { status: 'ok', ...result });
    } catch (e) {
      return sendJson(res, 500, { status: 'error', error: e.message });
    }
  }

  if (req.method === 'GET' && pathname === '/api/settings/providers') {
    try {
      const settings = await runStudioPython(['engine/provider_config.py', 'settings'], 30000);
      const { catalog, usage } = await buildHubCatalog();
      return sendJson(res, 200, {
        status: 'ok', ...settings, providers: catalog.providers,
        quota: usage.providers || {}, last_sync: usage.last_sync || '',
      });
    } catch (e) {
      return sendJson(res, 500, { status: 'error', error: e.message });
    }
  }

  if (req.method === 'POST' && pathname === '/api/settings/providers') {
    let body;
    try { body = await readJsonBody(req); } catch (error) { return sendJsonBodyError(res, error, { status: 'error', error: 'JSON tidak valid' }); }
    try {
      const saved = await runStudioPythonWithStdin(
        ['engine/provider_config.py', 'save-settings', '--stdin-json'],
        JSON.stringify(body),
        30000,
      );
      return sendJson(res, 200, { status: 'ok', ...saved });
    } catch (e) {
      return sendJson(res, 500, { status: 'error', error: e.message });
    }
  }

  if (req.method === 'POST' && pathname === '/api/upload-attachment') {
    const rawName = String(req.headers['x-file-name'] || query.name || 'lampiran');
    const baseName = path.basename(rawName).replace(/[^A-Za-z0-9._-]/g, '_').slice(0, 80) || 'lampiran';
    const ext = path.extname(baseName).toLowerCase();
    const allowed = ['.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp', '.heic', '.mp4', '.mov', '.mkv', '.webm', '.avi'];
    if (!allowed.includes(ext)) {
      return sendJson(res, 400, { status: 'error', error: 'Format lampiran tidak didukung' });
    }
    try {
      const buf = await readRawBody(req, 25 * 1024 * 1024);
      if (!buf || buf.length === 0) {
        return sendJson(res, 400, { status: 'error', error: 'File kosong' });
      }
      const attachDir = path.join(WORKSPACES_DIR, '_attachments');
      fs.mkdirSync(attachDir, { recursive: true });
      const stored = `${Date.now()}_${baseName}`;
      const fullPath = path.join(attachDir, stored);
      fs.writeFileSync(fullPath, buf);
      return sendJson(res, 200, {
        status: 'ok',
        path: fullPath,
        relative_path: path.join('workspaces', '_attachments', stored),
        name: baseName,
        kind: ['.mp4', '.mov', '.mkv', '.webm', '.avi'].includes(ext) ? 'video' : 'image',
        size: buf.length,
      });
    } catch (e) {
      return sendJson(res, 500, { status: 'error', error: e.message });
    }
  }

  // ── Chat Endpoints ────────────────────────────────────────────────────────
  if (req.method === 'POST' && pathname === '/chat/stop') {
    let body = {};
    try { body = await readJsonBody(req); } catch (error) {
      if (rejectJsonBodyReadFailure(res, error)) return;
    }
    const stopSession = String(body.session_id || body.sessionId || query.session_id || '').trim();
    if (!stopSession) {
      return sendJson(res, 400, {
        status: 'error',
        error: 'session_id wajib diisi agar Stop hanya menghentikan sesi yang dipilih',
      });
    }
    const target = activeChatProcs.get(stopSession) || null;
    if (target) {
      activeChatProcs.delete(stopSession);
      killChatProc(target);
    }
    return sendJson(res, 200, { status: 'ok', stopped: Boolean(target), session_id: stopSession });
  }

  if (req.method === 'POST' && pathname === '/chat') {
    try {
      return await handleChat(req, res);
    } catch (error) {
      if (res.headersSent || res.writableEnded) {
        if (!res.writableEnded) res.end();
        return;
      }
      const persistenceFailure = error && error.code === 'SESSION_PERSIST_FAILED';
      return sendJson(res, persistenceFailure ? 503 : 500, {
        status: 'error',
        code: persistenceFailure ? 'SESSION_PERSIST_FAILED' : 'CHAT_REQUEST_FAILED',
        error: persistenceFailure
          ? 'Pesan tidak dikirim karena riwayat sesi gagal disimpan'
          : 'Permintaan chat gagal diproses',
      });
    }
  }

  // ── Media Engine & Stock Endpoints ─────────────────────────────────────────
  if (req.method === 'GET' && pathname === '/media/config') {
    const cfg = getMediaConfig();
    return sendJson(res, 200, { status: 'ok', ...cfg });
  }

  if (req.method === 'POST' && pathname === '/media/config') {
    let body;
    try { body = await readJsonBody(req); } catch (error) { return sendJsonBodyError(res, error, { status: 'error', error: 'JSON tidak valid' }); }
    const updated = saveMediaConfig(body);
    return sendJson(res, 200, { status: 'ok', ...updated });
  }

  if (req.method === 'POST' && pathname === '/media/search') {
    let body;
    try { body = await readJsonBody(req); } catch (error) { return sendJsonBodyError(res, error, { status: 'error', error: 'JSON tidak valid' }); }
    try {
      const items = await searchMedia(body);
      return sendJson(res, 200, { status: 'ok', items });
    } catch (e) {
      return sendJson(res, 500, { status: 'error', error: e.message });
    }
  }

  if (req.method === 'POST' && pathname === '/media/download') {
    let body;
    try { body = await readJsonBody(req); } catch (error) { return sendJsonBodyError(res, error, { status: 'error', error: 'JSON tidak valid' }); }
    try {
      const result = await downloadMedia(body);
      return sendJson(res, 200, { status: 'ok', ...result });
    } catch (e) {
      return sendJson(res, 500, { status: 'error', error: e.message });
    }
  }

  if (req.method === 'POST' && pathname === '/media/update-ytdlp') {
    try {
      const result = await updateYtdlp();
      return sendJson(res, 200, { status: 'ok', ...result });
    } catch (e) {
      return sendJson(res, 500, { status: 'error', error: e.message });
    }
  }

  // ── Memory Endpoints (Cross-Session Project & Global) ─────────────────────
  if (req.method === 'GET' && pathname === '/memory') {
    try {
      const qProject = query.project ? path.basename(String(query.project).trim()) : '';
      const globalMem = readMemory('');
      const projectMem = qProject ? readMemory(qProject) : [];
      return sendJson(res, 200, { status: 'ok', project: qProject, projectMemory: projectMem, globalMemory: globalMem });
    } catch (error) {
      return sendJson(res, 503, {
        status: 'error',
        code: error.code || 'PERSISTENCE_READ_FAILED',
        error: error.message || 'Memori tidak dapat dibaca',
      });
    }
  }

  if (req.method === 'POST' && pathname === '/memory') {
    let body;
    try {
      body = await readJsonBody(req);
    } catch (error) {
      return sendJsonBodyError(res, error, { status: 'error', error: 'JSON tidak valid' });
    }
    const qProject = body.project ? path.basename(String(body.project).trim()) : '';
    const note = String(body.note || '').trim();
    if (!note) {
      return sendJson(res, 400, { status: 'error', error: 'Catatan memori kosong' });
    }
    const cat = ['decision', 'style', 'rejected', 'fact'].includes(body.category) ? body.category : 'decision';
    const entry = {
      id: `mem_${Date.now()}`,
      note,
      category: cat,
      createdAt: new Date().toISOString()
    };
    try {
      const items = readMemory(qProject);
      items.push(entry);
      writeMemory(qProject, items);
      return sendJson(res, 200, { status: 'ok', project: qProject, entry });
    } catch (error) {
      return sendJson(res, 503, {
        status: 'error',
        code: error.code || 'PERSISTENCE_WRITE_FAILED',
        error: error.message || 'Memori tidak dapat disimpan',
      });
    }
  }

  if (req.method === 'DELETE' && pathname === '/memory') {
    let body = {};
    try {
      body = await readJsonBody(req);
    } catch (error) {
      if (rejectJsonBodyReadFailure(res, error)) return;
    }
    const qProject = (body.project || query.project) ? path.basename(String(body.project || query.project).trim()) : '';
    const memId = String(body.id || query.id || '').trim();
    if (!memId) {
      return sendJson(res, 400, { status: 'error', error: 'ID memori kosong' });
    }
    try {
      const items = readMemory(qProject);
      const filtered = items.filter((item) => item.id !== memId);
      writeMemory(qProject, filtered);
      return sendJson(res, 200, { status: 'ok', project: qProject, removed_id: memId });
    } catch (error) {
      return sendJson(res, 503, {
        status: 'error',
        code: error.code || 'PERSISTENCE_WRITE_FAILED',
        error: error.message || 'Memori tidak dapat diperbarui',
      });
    }
  }

  // ── Extensions: Skills & MCP Endpoints ────────────────────────────────────
  if (req.method === 'GET' && pathname === '/extensions/skills') {
    const skills = listStudioSkills();
    return sendJson(res, 200, { status: 'ok', skills });
  }

  if (req.method === 'GET' && pathname === '/extensions/mcp') {
    const mcp = listMcpServers();
    return sendJson(res, 200, { status: 'ok', mcp });
  }

  // ── Media Indexer & Streamer Endpoints (V3.8) ──────────────────────────────
  if (req.method === 'GET' && (pathname === '/api/gallery/tree' || pathname === '/api/media' || pathname === '/api/media/index')) {
    return handleMediaIndexSafely(req, res, urlObj);
  }

  if (req.method === 'GET' && pathname === '/api/media/stream') {
    return handleMediaStream(req, res, urlObj);
  }

  if (req.method === 'GET' && pathname === '/api/media/thumb') {
    handleMediaThumb(req, res, urlObj).catch((err) => {
      try {
        res.statusCode = 500;
        res.end(`Gagal membuat thumbnail: ${err.message}`);
      } catch (_) {}
    });
    return;
  }

  if ((req.method === 'POST' && pathname === '/api/media/delete') || (req.method === 'DELETE' && pathname === '/api/media')) {
    handleMediaDelete(req, res).catch(() => {
      try {
        sendJson(res, 500, { ok: false, error: 'Gagal menghapus media', deleted: [], failed: [] });
      } catch (_) {}
    });
    return;
  }

  // ── Projects API Alias (V3.8) ─────────────────────────────────────────────
  if (req.method === 'GET' && pathname === '/api/projects') {
    const index = getWorkspaceIndexResult();
    if (!index.ok) {
      return sendJson(res, 503, {
        status: 'error',
        code: 'WORKSPACE_INDEX_UNAVAILABLE',
        error: index.error,
      });
    }
    return sendJson(res, 200, { status: 'ok', projects: index.workspaces });
  }

  const projApiDeleteMatch = pathname.match(/^\/api\/projects\/([^\/]+)$/);
  if (req.method === 'DELETE' && projApiDeleteMatch) {
    const wsName = decodeURIComponent(projApiDeleteMatch[1]);
    try {
      const result = await deleteWorkspace(wsName);
      return sendJson(res, 200, { status: 'ok', ...result });
    } catch (e) {
      const statusCode = e.code === 'RENDER_IN_PROGRESS' ? 409 : 400;
      return sendJson(res, statusCode, { status: 'error', error: e.message || 'Gagal menghapus proyek' });
    }
  }

  // ── TTS & Audio Mastering (dipakai LinuxRuntimeManager) ─────────────────────
  if (req.method === 'POST' && pathname === '/tts') {
    handleTts(req, res).catch((err) => {
      try { sendJson(res, 500, { status: 'error', error: `TTS gagal: ${err && err.message ? err.message : err}` }); } catch (_) {}
    });
    return;
  }

  if (req.method === 'POST' && pathname === '/audio/master') {
    handleAudioMaster(req, res).catch((err) => {
      try { sendJson(res, 500, { status: 'error', error: `Mastering gagal: ${err && err.message ? err.message : err}` }); } catch (_) {}
    });
    return;
  }

  return sendJson(res, 404, { status: 'error', error: 'Endpoint tidak ditemukan' });
});

if (require.main === module) {
  server.keepAliveTimeout = 65000;
  server.headersTimeout = 66000;
  server.listen(PORT, HOST, () => {
    console.log(`[studio-bridge] listening on http://${HOST}:${PORT}`);
  });
}

module.exports = {
  runStudioPythonWithStdin,
  isBridgeRequestAuthorized,
  stripAnsi,
  cleanStderr,
  resolveRenderDimensions,
  listWorkspaces,
  getWorkspaceIndexResult,
  scanMediaFiles,
  createWorkspace,
  deleteWorkspace,
  scanWorkspaceFiles,
  readChannels,
  writeChannels,
  createChannel,
  updateChannel,
  deleteChannel,
  readWorkspaceProject,
  writeWorkspaceProject,
  listLibraryAssets,
  deleteLibraryAsset,
  copyLibraryAssetToWorkspace,
  handleTts,
  handleAudioMaster,
  readPatterns,
  writePatterns,
  createPattern,
  deletePattern,
  saveWorkspaceAsPattern,
  applyPatternToWorkspace,
  extractChannelDna,
  promoteWorkspaceDna,
  syncVoDuration,
  generatePublishKit,
  listStudioSkills,
  listMcpServers,
  getMediaConfig,
  findExecutableYtDlpPath,
  parseYtDlpVersionOutput,
  ensureYtDlpReady,
  shouldEnsureYtDlpBeforeSearch,
  saveMediaConfig,
  withMediaKeysEnv,
  readJsonBody,
  bodyErrorStatus,
  MAX_JSON_BODY_BYTES,
  resolveSafeMediaPath,
  resolveDeletableMediaPath,
  buildGalleryTree,
  handleMediaIndexSafely,
  createPinnedMediaReadStream,
  handleMediaStream,
  terminateChatSession,
  trackChatProcess,
  killChatProc,
  saveSession,
  appendSessionMessage,
  bindChatClientDisconnect,
  handleHubChat,
  assertWorkspaceNotRendering,
  requestRenderCancellation,
  runRenderCommand,
  validateRenderProbe,
  readProcessStartTime,
  killOrphanRenderProcess,
  searchMedia,
  downloadMedia,
  updateYtdlp,
  readMemory,
  writeMemory,
};
