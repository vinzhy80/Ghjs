'use strict';

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const RENDER_JOB_FIELDS = [
  'id',
  'workspace',
  'status',
  'progress',
  'step',
  'output_file',
  'size',
  'error',
  'created_at',
  'updated_at',
  'cancel_requested',
  'output_validation',
  'pending_output_file',
  'previous_output_file',
  'process_pid',
  'process_start_time',
];

function safeWorkspaceKey(value) {
  const name = String(value || '');
  if (!name || path.basename(name) !== name || !/^[a-zA-Z0-9_-]+$/.test(name)) {
    throw new Error('Nama workspace render tidak valid');
  }
  return name;
}

function renderJobPath(directory, workspace) {
  return path.join(directory, safeWorkspaceKey(workspace) + '.json');
}

function serializableRenderJob(job) {
  const out = {};
  for (const field of RENDER_JOB_FIELDS) {
    if (job[field] !== undefined) out[field] = job[field];
  }
  return out;
}

function persistRenderJob(job, directory) {
  const target = renderJobPath(directory, job.workspace);
  fs.mkdirSync(directory, { recursive: true, mode: 0o700 });
  const temp = target + '.' + process.pid + '.' + crypto.randomBytes(6).toString('hex') + '.tmp';
  let fd;
  try {
    fd = fs.openSync(temp, 'wx', 0o600);
    fs.writeFileSync(fd, JSON.stringify(serializableRenderJob(job), null, 2), 'utf8');
    fs.fsyncSync(fd);
    fs.closeSync(fd);
    fd = undefined;
    fs.renameSync(temp, target);
    return target;
  } catch (error) {
    if (fd !== undefined) {
      try { fs.closeSync(fd); } catch (_) {}
    }
    try { fs.unlinkSync(temp); } catch (_) {}
    throw error;
  }
}

const trackedRenderJobTargets = new WeakMap();

function createTrackedRenderJob(job, directory) {
  const target = { ...job };
  const proxy = new Proxy(target, {
    set(current, property, value) {
      // Persist a candidate snapshot before publishing it to the in-memory job.
      // A disk-full/permission/rename failure must not leave memory ahead of
      // the last durable manifest.
      const next = {
        ...current,
        [property]: value,
        updated_at: new Date().toISOString(),
      };
      delete next.persistence_error;
      persistRenderJob(next, directory);
      if (Object.prototype.hasOwnProperty.call(current, 'persistence_error')) {
        delete current.persistence_error;
      }
      Object.assign(current, next);
      return true;
    },
  });
  persistRenderJob(target, directory);
  trackedRenderJobTargets.set(proxy, target);
  return proxy;
}

/**
 * Keep a terminal failure visible to the current Bridge process when the
 * render manifest itself cannot be written. This is deliberately in-memory
 * only; the last durable manifest remains intact and restart recovery will
 * report its running job as interrupted.
 */
function updateRenderJobInMemory(job, updates) {
  const target = trackedRenderJobTargets.get(job);
  if (!target || !updates || typeof updates !== 'object' || Array.isArray(updates)) {
    throw new TypeError('Tracked render job and updates are required');
  }
  Object.assign(target, updates);
  target.updated_at = new Date().toISOString();
  return target;
}

function recoverRenderJobs(directory, onInterrupted = null) {
  const jobs = new Map();
  fs.mkdirSync(directory, { recursive: true, mode: 0o700 });
  for (const entry of fs.readdirSync(directory)) {
    const file = path.join(directory, entry);
    if (entry.endsWith('.tmp')) {
      try { fs.unlinkSync(file); } catch (_) {}
      continue;
    }
    if (!entry.endsWith('.json')) continue;
    try {
      const job = JSON.parse(fs.readFileSync(file, 'utf8'));
      const workspace = safeWorkspaceKey(job.workspace);
      if (entry !== workspace + '.json' || !job.id || !job.status) continue;
      if (job.status === 'running') {
        if (typeof onInterrupted === 'function') {
          try { onInterrupted(job); } catch (_) {}
        }
        job.status = 'interrupted';
        job.progress = Math.min(Number(job.progress) || 0, 99);
        job.step = 'Render terhenti karena Bridge dimulai ulang';
        job.error = 'Bridge restart sebelum render selesai. Jalankan render ulang untuk membuat hasil baru.';
        job.cancel_requested = false;
        job.updated_at = new Date().toISOString();
        persistRenderJob(job, directory);
      }
      jobs.set(workspace, job);
    } catch (_) {
      // Ignore malformed manifests; never let one corrupt file block Bridge startup.
    }
  }
  return jobs;
}

module.exports = {
  safeWorkspaceKey,
  renderJobPath,
  persistRenderJob,
  createTrackedRenderJob,
  updateRenderJobInMemory,
  recoverRenderJobs,
};
