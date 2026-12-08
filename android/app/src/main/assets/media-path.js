'use strict';

const fs = require('fs');
const path = require('path');

function isPathInside(parent, candidate, pathImpl) {
  const relative = pathImpl.relative(parent, candidate);
  return relative !== '' && relative !== '..' &&
    !relative.startsWith('..' + pathImpl.sep) && !pathImpl.isAbsolute(relative);
}

function hasSymlinkComponent(root, candidate, fsImpl, pathImpl) {
  const relative = pathImpl.relative(root, candidate);
  let current = root;
  for (const segment of relative.split(pathImpl.sep)) {
    if (!segment) continue;
    current = pathImpl.join(current, segment);
    if (fsImpl.lstatSync(current).isSymbolicLink()) return true;
  }
  return false;
}

/**
 * Resolve a media path only when it remains inside an allowed canonical root.
 * Symlinks are rejected at every path component to keep Gallery indexing,
 * streaming and deletion policy consistent and reduce path-alias race surface.
 *
 * Returns the canonical absolute file path, or null for invalid, missing,
 * non-file, symlink, or out-of-root targets.
 */
function resolveSafeMediaPath(relPath, roots, fsImpl = fs, pathImpl = path) {
  if (typeof relPath !== 'string' || relPath.length === 0 || relPath.includes('\0')) return null;
  if (!Array.isArray(roots) || roots.length === 0) return null;

  let decoded;
  try {
    // URLSearchParams decodes once; decode a remaining encoded layer so
    // double-encoded traversal is not interpreted differently downstream.
    decoded = decodeURIComponent(relPath);
  } catch (_) {
    return null;
  }

  decoded = decoded.replace(/\\/g, '/').replace(/^\/+/, '');
  if (!decoded || decoded.includes('\0')) return null;
  const segments = decoded.split('/');
  if (segments.some((segment) => segment === '.' || segment === '..' || segment === '')) return null;

  for (const root of roots) {
    try {
      const canonicalRoot = fsImpl.realpathSync(root);
      const candidate = pathImpl.resolve(root, decoded);
      if (!isPathInside(pathImpl.resolve(root), candidate, pathImpl)) continue;
      if (hasSymlinkComponent(pathImpl.resolve(root), candidate, fsImpl, pathImpl)) continue;

      const canonicalTarget = fsImpl.realpathSync(candidate);
      if (!isPathInside(canonicalRoot, canonicalTarget, pathImpl)) continue;
      if (!fsImpl.statSync(canonicalTarget).isFile()) continue;
      return canonicalTarget;
    } catch (_) {
      // Missing roots/files and broken or inaccessible paths are rejected.
    }
  }
  return null;
}


function decodeRelativeSegments(relPath) {
  if (typeof relPath !== 'string' || !relPath || relPath.includes('\0')) return null;
  let decoded;
  try { decoded = decodeURIComponent(relPath); } catch (_) { return null; }
  decoded = decoded.replace(/\\\\/g, '/').replace(/^\\/+/, '');
  const segments = decoded.split('/');
  if (!decoded || decoded.includes('\0') || segments.some((part) => !part || part === '.' || part === '..')) return null;
  return segments;
}

function procFdPath(fd, child = '') {
  if (process.platform !== 'linux' && process.platform !== 'android') {
    throw new Error('Secure descriptor-relative media access is unavailable on this platform');
  }
  return child ? `/proc/self/fd/${fd}/${child}` : `/proc/self/fd/${fd}`;
}

/** Open a validated media file and return a pinned descriptor, not a path to reopen later. */
function openContainedMediaFile(relPath, roots, fsImpl = fs, pathImpl = path) {
  const full = resolveSafeMediaPath(relPath, roots, fsImpl, pathImpl);
  if (!full) return null;
  let fd;
  try {
    const noFollow = fsImpl.constants.O_NOFOLLOW;
    if (!Number.isInteger(noFollow)) throw new Error('O_NOFOLLOW is unavailable');
    fd = fsImpl.openSync(full, fsImpl.constants.O_RDONLY | noFollow);
    const stat = fsImpl.fstatSync(fd);
    if (!stat.isFile()) throw new Error('Media target is not a regular file');
    const actual = fsImpl.realpathSync(procFdPath(fd));
    const insideAllowedRoot = roots.some((root) => {
      try { return isPathInside(fsImpl.realpathSync(root), actual, pathImpl); } catch (_) { return false; }
    });
    if (!insideAllowedRoot) throw new Error('Opened media descriptor escaped its allowed root');
    return { fd, full: actual, stat };
  } catch (_) {
    if (fd !== undefined) { try { fsImpl.closeSync(fd); } catch (_) {} }
    return null;
  }
}

/**
 * Remove a file relative to pinned directory descriptors. Parent components
 * are opened one-by-one with O_NOFOLLOW; unlink operates on the final name
 * under the pinned parent (unlink never follows a final symlink).
 */
function unlinkContainedMediaFile(relPath, root, allowedTopDirs, fsImpl = fs, pathImpl = path) {
  const segments = decodeRelativeSegments(relPath);
  if (!segments || !Array.isArray(allowedTopDirs) || !allowedTopDirs.includes(segments[0])) return false;
  const flags = fsImpl.constants.O_RDONLY | fsImpl.constants.O_DIRECTORY | fsImpl.constants.O_NOFOLLOW;
  if (!Number.isInteger(fsImpl.constants.O_DIRECTORY) || !Number.isInteger(fsImpl.constants.O_NOFOLLOW)) {
    throw new Error('Secure directory-relative deletion is unavailable');
  }
  let dirFd;
  try {
    const canonicalRoot = fsImpl.realpathSync(root);
    dirFd = fsImpl.openSync(canonicalRoot, flags);
    const openedRoot = fsImpl.realpathSync(procFdPath(dirFd));
    if (openedRoot !== canonicalRoot) throw new Error('Media root changed during open');
    for (const segment of segments.slice(0, -1)) {
      const nextFd = fsImpl.openSync(procFdPath(dirFd, segment), flags);
      const actualDir = fsImpl.realpathSync(procFdPath(nextFd));
      if (!isPathInside(canonicalRoot, actualDir, pathImpl)) {
        fsImpl.closeSync(nextFd);
        throw new Error('Media parent escaped its allowed root');
      }
      fsImpl.closeSync(dirFd);
      dirFd = nextFd;
    }
    const targetPath = procFdPath(dirFd, segments[segments.length - 1]);
    const targetStat = fsImpl.lstatSync(targetPath);
    if (targetStat.isSymbolicLink() || !targetStat.isFile()) return false;
    fsImpl.unlinkSync(targetPath);
    return true;
  } catch (_) {
    return false;
  } finally {
    if (dirFd !== undefined) { try { fsImpl.closeSync(dirFd); } catch (_) {} }
  }
}

module.exports = { resolveSafeMediaPath, isPathInside, hasSymlinkComponent, openContainedMediaFile, unlinkContainedMediaFile };
