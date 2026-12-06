# Third-Party Notices

## AnyClaw — Android Bootstrap Installer

ContentStudio's Android bootstrap extraction implementation in
`android/app/src/main/java/com/contentstudio/app/runtime/BootstrapInstaller.kt`
is adapted from the AnyClaw Android bootstrap installer.

Source: https://github.com/OpenClawAndroid/openclaw-android-assistant
Original file: `android/app/src/main/java/com/codex/mobile/BootstrapInstaller.kt`
License: MIT
Copyright (c) 2026 OpenClaw Foundation

The ContentStudio version has been modified, including path-validation and
symlink-confinement hardening.

MIT License

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.


## yt-dlp — Runtime Media Downloader

ContentStudio downloads the platform-independent `yt-dlp` zipimport executable at runtime.
Pinned release: `2026.11.23`.

Source: https://github.com/yt-dlp/yt-dlp
License: Unlicense. The zipimport release executable also contains ISC-licensed
code from `meriyah` and MIT-licensed code from `astring`. See the upstream
[third-party license inventory](https://github.com/yt-dlp/yt-dlp/blob/master/THIRD_PARTY_LICENSES.txt).

## Termux Bootstrap and Runtime Packages

The Android APK embeds the ARM64 Termux bootstrap archive downloaded and
SHA-256-verified by `android/scripts/download-bootstrap.sh`. Node.js, Python,
FFmpeg and other runtime packages are installed from the Termux package
repositories.

These packages do **not** share one blanket license. Each package is governed
by its own upstream license and package metadata. The Termux package
repository documents that package patches follow the underlying package
license; its build infrastructure outside package directories is Apache-2.0.

Sources:
- https://github.com/termux/termux-packages
- https://github.com/termux/termux-packages/blob/master/LICENSE.md

A complete package-by-package runtime SBOM and bundled license-text export
remain required before treating a public APK release as fully cleared for
redistribution.
