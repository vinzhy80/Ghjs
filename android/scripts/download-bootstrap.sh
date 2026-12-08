#!/usr/bin/env bash
#
# Download a pinned Termux ARM64 bootstrap archive and verify its SHA-256.
# Hashes and version are aligned with the official Termux app bootstrap metadata.
#
# Usage:
#   ./scripts/download-bootstrap.sh [ARCH]
# ARCH defaults to aarch64. Supported: aarch64, arm, i686, x86_64.
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
ASSETS_DIR="$PROJECT_DIR/app/src/main/assets"
ARCH="${1:-aarch64}"

# Keep this version and the checksums synchronized with Termux's official app
# bootstrap metadata. Do not update either without verifying every archive hash.
BOOTSTRAP_VERSION="bootstrap-2026.02.12-r1+apt.android-7"
case "$ARCH" in
    aarch64) EXPECTED_SHA256="ea2aeba8819e517db711f8c32369e89e7c52cee73e07930ff91185e1ab93f4f3" ;;
    arm)     EXPECTED_SHA256="a38f4d3b2f735f83be2bf54eff463e86dc32a3e2f9f861c1557c4378d249c018" ;;
    i686)    EXPECTED_SHA256="f5bc0b025b9f3b420b5fcaeefc064f888f5f22a0d6fd7090f4aac0c33eb3555b" ;;
    x86_64)  EXPECTED_SHA256="b7fd0f2e3a4de534be3144f9f91acc768630fc463eaf134ab2e64c545e834f7a" ;;
    *) echo "ERROR: Unsupported architecture: $ARCH" >&2; exit 1 ;;
esac

if ! command -v sha256sum >/dev/null 2>&1; then
    echo "ERROR: sha256sum is required to verify the bootstrap archive." >&2
    exit 1
fi

verify_checksum() {
    local file="$1"
    printf '%s  %s\n' "$EXPECTED_SHA256" "$file" | sha256sum --check --status
}

mkdir -p "$ASSETS_DIR"
DEST="$ASSETS_DIR/bootstrap-$ARCH.zip"
TMP_DEST="$DEST.tmp.$$"
trap 'rm -f "$TMP_DEST"' EXIT

if [ -f "$DEST" ]; then
    if verify_checksum "$DEST"; then
        echo "Verified bootstrap already exists at $DEST"
        exit 0
    fi
    echo "Removing bootstrap archive with invalid SHA-256."
    rm -f "$DEST"
fi

BOOTSTRAP_URL="https://github.com/termux/termux-packages/releases/download/$BOOTSTRAP_VERSION/bootstrap-$ARCH.zip"
MIRROR_URL="https://sourceforge.net/projects/termux-packages.mirror/files/$BOOTSTRAP_VERSION/bootstrap-$ARCH.zip/download"

echo "Downloading pinned Termux bootstrap for $ARCH..."
if ! curl -fSL --retry 3 --retry-delay 2 -o "$TMP_DEST" "$BOOTSTRAP_URL"; then
    rm -f "$TMP_DEST"
    if ! curl -fSL --retry 3 --retry-delay 2 -o "$TMP_DEST" "$MIRROR_URL"; then
        echo "ERROR: Both official GitHub release and SourceForge mirror downloads failed." >&2
        exit 1
    fi
fi

if ! verify_checksum "$TMP_DEST"; then
    echo "ERROR: Bootstrap SHA-256 mismatch for $ARCH; refusing to publish the archive." >&2
    exit 1
fi

mv -f "$TMP_DEST" "$DEST"
SIZE="$(wc -c < "$DEST" | tr -d ' ')"
echo "Bootstrap SHA-256 verified: $EXPECTED_SHA256"
echo "Bootstrap saved to $DEST ($SIZE bytes)"
