#!/usr/bin/env bash
#
# Download Termux bootstrap archives into APK assets.
# Run this before building the APK.
#
# Usage:
#   ./scripts/download-bootstrap.sh [--arch ARCH]
#
# ARCH defaults to "aarch64". Other valid values: arm, x86_64, i686

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
ASSETS_DIR="$PROJECT_DIR/app/src/main/assets"

ARCH="${1:-aarch64}"

# Use the latest bootstrap from Termux releases
BOOTSTRAP_VERSION="bootstrap-2026.11.29-r1+apt.android-7"
BOOTSTRAP_URL="https://github.com/termux/termux-packages/releases/download/${BOOTSTRAP_VERSION}/bootstrap-${ARCH}.zip"

# Alternative: SourceForge mirror
MIRROR_URL="https://sourceforge.net/projects/termux-packages.mirror/files/${BOOTSTRAP_VERSION}/bootstrap-${ARCH}.zip/download"

DEST="$ASSETS_DIR/bootstrap-\${ARCH}.zip"

case "$ARCH" in
    aarch64) EXPECTED_SHA256="a8f258ab7f34d004c58d82c816040c8829e274ca1d22bcb2dec4b0beaade5be1" ;;
    arm)     EXPECTED_SHA256="29ea01ddbe12cb4e64ecab2ba0b47e73bcffebc40b540ec8527c4e7ab624506d" ;;
    i686)    EXPECTED_SHA256="b34a84228de5cf7901447df9713a0f50c7f5fbf8d2b63d4967c49fa4e3b96011" ;;
    x86_64)  EXPECTED_SHA256="b7ac20e2076d36fb286f4f19ac2a9404bf9f9eb4395293f4c9c16cc0a8eb7096" ;;
    *) echo "ERROR: Unsupported architecture: $ARCH"; exit 1 ;;
esac

verify_checksum() {
    local actual
    if command -v sha256sum >/dev/null 2>&1; then
        actual="$(sha256sum "$1" | awk '{print $1}')"
    elif command -v shasum >/dev/null 2>&1; then
        actual="$(shasum -a 256 "$1" | awk '{print $1}')"
    else
        echo "ERROR: sha256sum or shasum is required."
        return 1
    fi
    if [ "$actual" != "$EXPECTED_SHA256" ]; then
        echo "ERROR: Bootstrap SHA-256 mismatch for $ARCH."
        return 1
    fi
}

mkdir -p "$ASSETS_DIR"

if [ -f "$DEST" ]; then
    if verify_checksum "$DEST"; then
        echo "Verified bootstrap already exists at $DEST"
        exit 0
    fi
    echo "Removing invalid cached bootstrap archive."
    rm -f "$DEST"
fi

echo "Downloading bootstrap-${ARCH}.zip..."
echo "  URL: $BOOTSTRAP_URL"

if curl -fSL --retry 3 -o "$DEST" "$BOOTSTRAP_URL" 2>/dev/null; then
    echo "Downloaded from GitHub releases."
elif curl -fSL --retry 3 -L -o "$DEST" "$MIRROR_URL" 2>/dev/null; then
    echo "Downloaded from SourceForge mirror."
else
    echo "ERROR: Failed to download bootstrap archive."
    echo "You can manually download it and place it at:"
    echo "  $DEST"
    echo ""
    echo "Download from:"
    echo "  $BOOTSTRAP_URL"
    echo "  or $MIRROR_URL"
    rm -f "$DEST"
    exit 1
fi

if ! verify_checksum "$DEST"; then
    rm -f "$DEST"
    exit 1
fi

SIZE=$(wc -c < "$DEST" | tr -d ' ')
echo "Bootstrap SHA-256 verified: $EXPECTED_SHA256"
echo "Bootstrap saved to $DEST ($SIZE bytes)"
