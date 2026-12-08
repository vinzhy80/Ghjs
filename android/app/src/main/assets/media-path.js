'use strict';

const fs = require('fs');
const path = require('path');

/**
 * Resolve a relative media path only when its canonical target remains inside
 * one of the configured roots. realpathSync is required because statSync and
 * ordinary path.resolve checks follow symlinks after lexical validation.
 *
 * Returns the canonical absolute file path, or null for invalid, missing,
 * non-file, or out-of-root targets.
 */
function resolveSafeMediaPath(relPath, roots, fsImpl = fs, pathImpl = path) {
  if (typeof relPath !== 'string' || relPath.length === 0 || relPath.includes('\0')) return null;
  if (!Array.isArray(roots) || roots.length === 0) return null;

  let decoded;
  try {
    // URLSearchParams already decodes once; decode a remaining encoded layer
    // so double-encoded traversal is not interpreted differently downstream.
    decoded = decodeURIComponent(relPath);
  } catch (_) {
    return null;
  }

  decoded = decoded.replace(/\\/g, '/').replace(/^\/+/, '');
  if (!decoded || decoded.includes('\0')) return null;
  const segments = decoded.split('/');
  if (segments.some((segment) => segment === '.' || segment === '..')) return null;

  for (const root of roots) {
    try {
      const canonicalRoot = fsImpl.realpathSync(root);
      const candidate = pathImpl.resolve(root, decoded);
      const lexicalRelative = pathImpl.relative(root, candidate);
      if (!lexicalRelative || lexicalRelative.startsWith('..' + pathImpl.sep) ||
          lexicalRelative === '..' || pathImpl.isAbsolute(lexicalRelative)) continue;

      const canonicalTarget = fsImpl.realpathSync(candidate);
      const canonicalRelative = pathImpl.relative(canonicalRoot, canonicalTarget);
      if (!canonicalRelative || canonicalRelative === '..' ||
          canonicalRelative.startsWith('..' + pathImpl.sep) ||
          pathImpl.isAbsolute(canonicalRelative)) continue;
      if (!fsImpl.statSync(canonicalTarget).isFile()) continue;
      return canonicalTarget;
    } catch (_) {
      // Missing roots/files and broken or inaccessible symlinks are rejected.
    }
  }
  return null;
}

module.exports = { resolveSafeMediaPath };
