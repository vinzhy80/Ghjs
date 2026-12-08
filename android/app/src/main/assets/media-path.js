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

module.exports = { resolveSafeMediaPath, isPathInside, hasSymlinkComponent };
