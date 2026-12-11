#!/usr/bin/env python3
"""
ContentStudio Autonomous Media Engine (engine/media_fetcher.py)

Features:
  * `update-ytdlp` – download the latest yt‑dlp zipapp into $HOME/.cache/bin/yt‑dlp,
    make it executable, and ensure FFmpeg/FFprobe shims are available.
  * `search` – unified multi‑source stock media search (auto, ytdlp, wikimedia, pexels, pixabay).
  * `download` – download a media URL (direct file or platform video) using yt‑dlp + optional FFmpeg slicing.

All steps print to *stderr* with a `[STEP] …` prefix and flush immediately.
"""

import sys
import os

_script_dir = os.path.dirname(os.path.abspath(__file__))
if sys.path and sys.path[0] == _script_dir:
    sys.path.pop(0)
_root_dir = os.path.dirname(_script_dir)
if _root_dir not in sys.path:
    sys.path.append(_root_dir)

import json
import subprocess
import shutil
import argparse
import urllib.parse
import time
import re
import tempfile
import uuid
from pathlib import Path
from typing import Optional
import stat

from engine.egress_proxy import PublicEgressProxy
from engine.workspace_paths import validate_workspace_name

def _get_ffmpeg_bin() -> str:
    cache_bin = _ensure_cache_bin() / "ffmpeg"
    if cache_bin.exists():
        return str(cache_bin)
    which = shutil.which("ffmpeg")
    if which:
        return which
    for p in ["/data/user/0/com.agy/files/usr/bin/ffmpeg", "/data/data/com.agy/files/usr/bin/ffmpeg", "/system/bin/ffmpeg"]:
        if os.path.exists(p):
            return p
    return "ffmpeg"

def _get_ffprobe_bin() -> str:
    cache_bin = _ensure_cache_bin() / "ffprobe"
    if cache_bin.exists():
        return str(cache_bin)
    which = shutil.which("ffprobe")
    if which:
        return which
    for p in ["/data/user/0/com.agy/files/usr/bin/ffprobe", "/data/data/com.agy/files/usr/bin/ffprobe", "/system/bin/ffprobe"]:
        if os.path.exists(p):
            return p
    return "ffprobe"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _log_step(message: str) -> None:
    sys.stderr.write(f"[STEP] {message}\n")
    sys.stderr.flush()



def _curl_env(proxy_url: str) -> dict:
    env = os.environ.copy()
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        env[key] = proxy_url
    env["NO_PROXY"] = ""
    env["no_proxy"] = ""
    return env


def _curl_args(curl_bin: str, proxy_url: str, timeout: float, headers: Optional[dict] = None) -> list:
    duration = max(1.0, float(timeout))
    args = [
        curl_bin, "-q", "--silent", "--show-error", "--fail",
        "--connect-timeout", str(min(15.0, duration)),
        "--max-time", str(duration),
        "--proxy", proxy_url, "--noproxy", "",
        "--proto", "=http,https",
    ]
    for name, value in (headers or {}).items():
        args.extend(["--header", f"{name}: {value}"])
    return args


def _curl_request(url: str, *, headers: Optional[dict] = None,
                  timeout: float = 15, max_bytes: int = 8 * 1024 * 1024) -> bytes:
    """Fetch bounded public HTTP metadata without loading Python TLS/OpenSSL."""
    if not isinstance(max_bytes, int) or max_bytes < 1:
        raise ValueError("Batas ukuran respons HTTP tidak valid")
    from engine.public_network import resolve_public_http_target
    resolve_public_http_target(url)
    curl_bin = shutil.which("curl")
    if not curl_bin:
        raise RuntimeError("curl tidak tersedia pada runtime Termux; instal paket curl")
    with PublicEgressProxy() as proxy:
        args = _curl_args(curl_bin, proxy.proxy_url, timeout, headers)
        args.extend(["--max-filesize", str(max_bytes), "--output", "-", url])
        result = subprocess.run(
            args, capture_output=True, text=False,
            timeout=float(timeout) + 10.0, env=_curl_env(proxy.proxy_url), check=False,
        )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or b"curl request failed").decode("utf-8", errors="replace").strip()[:300]
        raise RuntimeError(f"HTTP request gagal (curl exit {result.returncode}): {detail}")
    body = result.stdout or b""
    if not body:
        raise RuntimeError("Respons HTTP kosong")
    if len(body) > max_bytes:
        raise RuntimeError("Respons HTTP melampaui batas ukuran")
    return body


def _curl_request_follow_https_redirects(
    url: str,
    *,
    headers: Optional[dict] = None,
    timeout: float = 15,
    max_bytes: int = 4 * 1024 * 1024,
    allowed_final_hosts: tuple[str, ...] = ("github.com",),
) -> tuple[bytes, str]:
    """Fetch a bounded HTTPS resource, following HTTPS-only redirects through the pinned proxy."""
    parsed_url = urllib.parse.urlsplit(url)
    if parsed_url.scheme != "https" or not parsed_url.hostname:
        raise ValueError("URL metadata harus menggunakan HTTPS")
    if not isinstance(max_bytes, int) or max_bytes < 1:
        raise ValueError("Batas ukuran respons HTTP tidak valid")
    from engine.public_network import resolve_public_http_target
    resolve_public_http_target(url)
    curl_bin = shutil.which("curl")
    if not curl_bin:
        raise RuntimeError("curl tidak tersedia pada runtime Termux; instal paket curl")
    marker = b"\n__CONTENTSTUDIO_EFFECTIVE_URL__"
    with PublicEgressProxy() as proxy:
        args = _curl_args(curl_bin, proxy.proxy_url, timeout, headers)
        args.extend([
            "--location", "--max-redirs", "5", "--proto-redir", "=https",
            "--max-filesize", str(max_bytes), "--output", "-",
            "--write-out", "\\n__CONTENTSTUDIO_EFFECTIVE_URL__%{url_effective}", url,
        ])
        result = subprocess.run(
            args, capture_output=True, text=False,
            timeout=float(timeout) + 10.0,
            env=_curl_env(proxy.proxy_url), check=False,
        )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or b"metadata request failed").decode(
            "utf-8", errors="replace"
        ).strip()[:300]
        raise RuntimeError(f"HTTP metadata gagal (curl exit {result.returncode}): {detail}")
    output = result.stdout or b""
    marker_index = output.rfind(marker)
    if marker_index < 0:
        raise RuntimeError("curl tidak mengembalikan URL akhir metadata")
    body = output[:marker_index]
    effective = output[marker_index + len(marker):].decode("utf-8", errors="replace").strip()
    final_url = urllib.parse.urlsplit(effective)
    allowed = {host.lower() for host in allowed_final_hosts}
    if (
        final_url.scheme != "https"
        or not final_url.hostname
        or final_url.hostname.lower() not in allowed
        or final_url.username is not None
        or final_url.password is not None
    ):
        raise RuntimeError("Redirect metadata keluar dari host HTTPS resmi yang diizinkan")
    if not body or len(body) > max_bytes:
        raise RuntimeError("Respons metadata kosong atau melampaui batas ukuran")
    return body, effective


def _curl_download(url: str, destination: Path, *, headers: Optional[dict] = None,
                   timeout: float = 60, max_bytes: int = 64 * 1024 * 1024,
                   min_bytes: int = 1) -> int:
    """Download through the public-IP-pinning proxy and atomically publish."""
    if not isinstance(max_bytes, int) or max_bytes < 1:
        raise ValueError("Batas ukuran unduhan tidak valid")
    if not isinstance(min_bytes, int) or min_bytes < 1 or min_bytes > max_bytes:
        raise ValueError("Batas minimum ukuran unduhan tidak valid")
    from engine.public_network import resolve_public_http_target
    resolve_public_http_target(url)
    curl_bin = shutil.which("curl")
    if not curl_bin:
        raise RuntimeError("curl tidak tersedia pada runtime Termux; instal paket curl")
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix="." + target.name + ".curl-", suffix=".part", dir=str(target.parent))
    os.close(fd)
    staged = Path(temp_name)
    try:
        with PublicEgressProxy() as proxy:
            args = _curl_args(curl_bin, proxy.proxy_url, timeout, headers)
            args.extend([
                "--location", "--max-redirs", "8", "--proto-redir", "=http,https",
                "--max-filesize", str(max_bytes), "--output", str(staged), url,
            ])
            result = subprocess.run(
                args, capture_output=True, text=False,
                timeout=float(timeout) + 15.0, env=_curl_env(proxy.proxy_url), check=False,
            )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or b"curl download failed").decode("utf-8", errors="replace").strip()[:300]
            raise RuntimeError(f"Unduhan HTTP gagal (curl exit {result.returncode}): {detail}")
        size = staged.stat().st_size if staged.exists() else 0
        if size < min_bytes:
            raise RuntimeError("Ukuran unduhan terlalu kecil")
        if size > max_bytes:
            raise RuntimeError("Unduhan HTTP melampaui batas ukuran")
        with staged.open("rb+") as stream:
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(str(staged), str(target))
        return size
    finally:
        try:
            staged.unlink(missing_ok=True)
        except OSError:
            pass



_YTDLP_COOKIE_MAX_BYTES = 2 * 1024 * 1024
_YTDLP_COOKIE_RELATIVE_PATH = Path(".config") / "contentstudio" / "yt-dlp-cookies.txt"


def _validate_ytdlp_cookie_file_text(content: str) -> int:
    """Validate a bounded Netscape cookie file without exposing cookie values."""
    if not isinstance(content, str) or not content or "\x00" in content:
        raise RuntimeError("File cookies YouTube kosong atau bukan teks Netscape")
    if len(content.encode("utf-8")) > _YTDLP_COOKIE_MAX_BYTES:
        raise RuntimeError("File cookies YouTube melebihi batas 2 MiB")
    lines = content.splitlines()
    header_ok = any(
        line.strip() in {"# Netscape HTTP Cookie File", "# HTTP Cookie File"}
        for line in lines[:8]
    )
    if not header_ok:
        raise RuntimeError("Format cookies harus Netscape HTTP Cookie File")

    count = 0
    has_youtube_cookie = False
    for line in lines:
        if not line or (line.startswith("#") and not line.startswith("#HttpOnly_")):
            continue
        fields = line.split("\t")
        if len(fields) != 7:
            raise RuntimeError("Baris cookies YouTube tidak valid")
        domain = fields[0].removeprefix("#HttpOnly_").lstrip(".").lower()
        if (
            not domain
            or not re.fullmatch(r"[a-z0-9.-]+", domain)
            or fields[1].upper() not in {"TRUE", "FALSE"}
            or not fields[2].startswith("/")
            or fields[3].upper() not in {"TRUE", "FALSE"}
            or not fields[4].isdigit()
            or not fields[5]
        ):
            raise RuntimeError("Atribut cookies YouTube tidak valid")
        count += 1
        if domain == "youtube.com" or domain.endswith(".youtube.com"):
            has_youtube_cookie = True
    if count == 0 or not has_youtube_cookie:
        raise RuntimeError("File cookies tidak berisi cookie domain YouTube")
    return count


def _ytdlp_cookie_args() -> list:
    """Pass an app-private user cookie jar only after path, mode and format checks."""
    home = Path(os.environ.get("HOME") or str(Path.home()))
    try:
        home = home.resolve(strict=True)
    except OSError as exc:
        raise RuntimeError("Home runtime untuk cookies YouTube tidak tersedia") from exc

    config_dir = home / ".config"
    app_config_dir = config_dir / "contentstudio"
    for directory in (config_dir, app_config_dir):
        if directory.is_symlink():
            raise RuntimeError("Direktori cookies YouTube tidak boleh berupa symlink")
        if directory.exists() and not directory.is_dir():
            raise RuntimeError("Direktori cookies YouTube tidak valid")
    cookie_file = app_config_dir / "yt-dlp-cookies.txt"
    try:
        metadata = cookie_file.lstat()
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise RuntimeError("File cookies YouTube tidak dapat diperiksa") from exc

    if stat.S_ISLNK(metadata.st_mode) or not stat.S_ISREG(metadata.st_mode):
        raise RuntimeError("File cookies YouTube harus berupa file reguler privat")
    if metadata.st_size <= 0 or metadata.st_size > _YTDLP_COOKIE_MAX_BYTES:
        raise RuntimeError("Ukuran file cookies YouTube tidak valid")
    if stat.S_IMODE(metadata.st_mode) & 0o077:
        raise RuntimeError("Izin file cookies YouTube harus privat (0600)")
    try:
        resolved = cookie_file.resolve(strict=True)
        if resolved.parent != app_config_dir.resolve(strict=True):
            raise RuntimeError("Path cookies YouTube keluar dari direktori privat aplikasi")
        content = cookie_file.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise RuntimeError("File cookies YouTube tidak dapat dibaca") from exc
    _validate_ytdlp_cookie_file_text(content)
    return ["--cookies", str(resolved)]


def _ensure_cache_bin() -> Path:
    cache_dir = Path(os.getenv("HOME", "~")) / ".cache" / "bin"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir

def _download_file(
    url: str,
    dest: Path,
    timeout: int = 30,
    max_bytes: int = 64 * 1024 * 1024,
    min_bytes: int = 1,
) -> None:
    """Bounded HTTPS download through curl and PublicEgressProxy."""
    _log_step(f"Downloading {url} → {dest}")
    size = _curl_download(
        url, Path(dest),
        headers={"User-Agent": "ContentStudio/3.6 (media acquisition)"},
        timeout=timeout, max_bytes=max_bytes, min_bytes=min_bytes,
    )
    _log_step(f"Saved {Path(dest).name} ({size} bytes)")


# ---------------------------------------------------------------------------
# yt‑dlp setup
# ---------------------------------------------------------------------------

def _ytdlp_version_from_latest_release_page(url: str) -> str:
    """Accept only the canonical yt-dlp release tag reached from GitHub /releases/latest."""
    parsed = urllib.parse.urlsplit(url)
    prefix = "/yt-dlp/yt-dlp/releases/tag/"
    if (
        parsed.scheme != "https"
        or parsed.netloc.lower() != "github.com"
        or not parsed.path.startswith(prefix)
        or parsed.query
        or parsed.fragment
    ):
        raise RuntimeError("GitHub yt-dlp latest page did not resolve to an official release tag")
    version = parsed.path[len(prefix):]
    if not re.fullmatch(r"[0-9]{4}[.][0-9]{2}[.][0-9]{2}([.][0-9]+)?", version):
        raise RuntimeError("GitHub yt-dlp latest release tag is invalid")
    return version


def _get_ytdlp_release_asset_from_page() -> tuple[str, str, Optional[int]]:
    """Fallback to GitHub's official immutable release page and SHA2-256SUMS asset."""
    latest_url = "https://github.com/yt-dlp/yt-dlp/releases/latest"
    _page, final_url = _curl_request_follow_https_redirects(
        latest_url, timeout=20, max_bytes=4 * 1024 * 1024,
        allowed_final_hosts=("github.com",),
    )
    version = _ytdlp_version_from_latest_release_page(final_url)
    checksums_url = (
        f"https://github.com/yt-dlp/yt-dlp/releases/download/{version}/SHA2-256SUMS"
    )
    checksums, _ = _curl_request_follow_https_redirects(
        checksums_url, timeout=20, max_bytes=64 * 1024,
        allowed_final_hosts=("github.com", "release-assets.githubusercontent.com"),
    )
    digest = ""
    for line in checksums.decode("utf-8", errors="strict").splitlines():
        match = re.fullmatch(r"[ ]*([0-9a-fA-F]{64})[ ]+[*]?yt-dlp[ ]*", line)
        if match:
            digest = match.group(1).lower()
            break
    if not digest:
        raise RuntimeError("Official yt-dlp SHA2-256SUMS does not contain the yt-dlp asset digest")
    asset_url = f"https://github.com/yt-dlp/yt-dlp/releases/download/{version}/yt-dlp"
    _log_step("GitHub API rate limited; resolved yt-dlp version and SHA-256 via official release assets")
    return asset_url, digest, None


def _get_ytdlp_release_asset() -> tuple[str, str, Optional[int]]:
    """Resolve the official release asset and SHA-256; use release assets on API 403/429."""
    api_url = "https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest"
    try:
        raw = _curl_request(
            api_url,
            headers={"Accept": "application/vnd.github+json",
                     "User-Agent": "ContentStudio/3.6 (yt-dlp update metadata)"},
            timeout=20, max_bytes=4 * 1024 * 1024,
        )
    except RuntimeError as exc:
        if not re.search(r"(^|[^0-9])(403|429)([^0-9]|$)", str(exc)):
            raise
        return _get_ytdlp_release_asset_from_page()
    try:
        release = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("GitHub yt-dlp release metadata is not valid JSON") from exc
    if not isinstance(release, dict) or not isinstance(release.get("assets"), list):
        raise RuntimeError("GitHub yt-dlp release metadata is invalid")
    asset = next((item for item in release["assets"]
                  if isinstance(item, dict) and item.get("name") == "yt-dlp"), None)
    if not asset:
        raise RuntimeError("Official yt-dlp release asset is missing")
    url = str(asset.get("browser_download_url") or "")
    digest = str(asset.get("digest") or "")
    try:
        size = int(asset.get("size") or 0)
    except (TypeError, ValueError):
        size = 0
    if not url.startswith("https://github.com/yt-dlp/yt-dlp/releases/download/"):
        raise RuntimeError("Official yt-dlp asset URL is invalid")
    if not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest):
        raise RuntimeError("GitHub release does not provide a valid SHA-256 digest")
    if size < 100 * 1024 or size > 64 * 1024 * 1024:
        raise RuntimeError("Official yt-dlp release asset size is outside the allowed range")
    return url, digest.split(":", 1)[1].lower(), size

def _ytdlp_release_version_from_url(url: str) -> str:
    """Read the release tag from the official, hash-pinned GitHub asset URL."""
    parsed = urllib.parse.urlsplit(url)
    prefix = "/yt-dlp/yt-dlp/releases/download/"
    if parsed.scheme != "https" or parsed.netloc.lower() != "github.com":
        raise RuntimeError("Official yt-dlp release URL is invalid")
    if not parsed.path.startswith(prefix):
        raise RuntimeError("Official yt-dlp release path is invalid")
    parts = parsed.path[len(prefix):].split("/")
    if len(parts) != 2 or parts[1] != "yt-dlp":
        raise RuntimeError("Official yt-dlp release asset path is invalid")
    version = parts[0]
    if not re.fullmatch(r"\d{4}\.\d{2}\.\d{2}(?:\.\d+)?", version):
        raise RuntimeError("Official yt-dlp release version is invalid")
    return version


def _sha256_file(path: Path) -> str:
    """Use Termux coreutils instead of loading OpenSSL libcrypto into Android Python."""
    result = subprocess.run(
        ["sha256sum", str(path)],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "sha256sum failed").strip()[:240]
        raise RuntimeError(f"Unable to verify yt-dlp SHA-256: {detail}")
    digest = (result.stdout or "").strip().split(maxsplit=1)[0].lower()
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise RuntimeError("sha256sum returned an invalid SHA-256 digest")
    return digest


def update_ytdlp() -> None:
    cache_bin = _ensure_cache_bin()
    ytdlp_path = cache_bin / "yt-dlp"
    url, expected_digest, expected_size = _get_ytdlp_release_asset()
    version = _ytdlp_release_version_from_url(url)
    fd, temp_name = tempfile.mkstemp(prefix=".yt-dlp-", suffix=".tmp", dir=str(cache_bin))
    os.close(fd)
    staged = Path(temp_name)
    try:
        download_limit = expected_size if expected_size is not None else 32 * 1024 * 1024
        _download_file(url, staged, timeout=60, max_bytes=download_limit)
        actual_size = staged.stat().st_size
        if expected_size is not None and actual_size != expected_size:
            raise RuntimeError("yt-dlp artifact size does not match official release metadata")
        if actual_size < 100 * 1024 or actual_size > download_limit:
            raise RuntimeError("yt-dlp artifact size is outside the allowed range")
        if _sha256_file(staged) != expected_digest:
            raise RuntimeError("yt-dlp SHA-256 checksum does not match official release metadata")
        with staged.open("rb") as stream:
            header = stream.read(128)
        if not header.startswith(b"#!") or b"python" not in header.lower():
            raise RuntimeError("Downloaded yt-dlp artifact is not a Python executable script")
        staged.chmod(0o755)
        # Never start the downloaded Python zipapp from this multi-threaded
        # updater process. On Android/Termux that nested interpreter startup
        # can corrupt the parent allocator (Scudo SIGABRT). The official
        # release size, SHA-256 digest and Python shebang authenticate the
        # staged file. Bridge executes --version after this process exits.
        os.replace(str(staged), str(ytdlp_path))
        ytdlp_path.chmod(0o755)
        _log_step(f"yt-dlp {version} atomically installed")
    finally:
        try:
            if staged.exists():
                staged.unlink()
        except OSError:
            pass

    # FFmpeg shim – look for libffmpeg.so / ffmpeg in PATH
    ffmpeg_shim_dir = cache_bin
    ffmpeg_shim = ffmpeg_shim_dir / "ffmpeg"
    ffprobe_shim = ffmpeg_shim_dir / "ffprobe"
    # If real ffmpeg exists in PATH we are fine; otherwise try shared libs.
    def _create_shim(name: str, lib_name: str):
        if shutil.which(name):
            _log_step(f"System {name} found in PATH – no shim needed")
            return
        lib_path = shutil.which(lib_name)  # may be None
        if lib_path:
            _log_step(f"Creating shim for {name} -> {lib_path}")
            script = f"#!/usr/bin/env bash\nexec \"{lib_path}\" \"$@\""
            shim_path = ffmpeg_shim_dir / name
            shim_path.write_text(script)
            shim_path.chmod(0o755)
        else:
            _log_step(f"Warning: {name} not found and no shared lib {lib_name} – yt‑dlp may fail")
    _create_shim("ffmpeg", "ffmpeg")
    _create_shim("ffprobe", "ffprobe")
    _log_step("FFmpeg/FFprobe shim preparation complete")

# ---------------------------------------------------------------------------
# Search implementations
# ---------------------------------------------------------------------------

def _search_wikimedia(query: str, limit: int):
    params = {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": query, "gsrlimit": limit, "prop": "imageinfo",
        "iiprop": "url|size|metadata", "iiurlwidth": 400, "gsrnamespace": 6,
    }
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    _log_step(f"Wikimedia search: {query}")
    raw = _curl_request(
        url, headers={"User-Agent": "ContentStudio/3.6 (Wikimedia Commons media search)"},
        timeout=15, max_bytes=4 * 1024 * 1024,
    )
    data = json.loads(raw.decode("utf-8"))
    results = []
    for page in data.get("query", {}).get("pages", {}).values():
        img = page.get("imageinfo", [{}])[0]
        results.append({
            "id": str(page.get("pageid")), "provider": "wikimedia", "type": "photo",
            "title": page.get("title", ""), "thumbnailUrl": img.get("thumburl", ""),
            "downloadUrl": img.get("url", ""), "width": img.get("width", 0),
            "height": img.get("height", 0), "durationSec": 0, "author": "",
        })
    return results[:limit]


def _search_wikimedia_videos(query: str, limit: int):
    """Search keyless, freely licensed Wikimedia Commons video files."""
    params = {
        "action": "query",
        "format": "json",
        "formatversion": 2,
        "generator": "search",
        "gsrsearch": f"filetype:video {query}",
        "gsrlimit": max(1, min(20, int(limit))),
        "gsrnamespace": 6,
        "prop": "imageinfo",
        "iiprop": "url|size|mime|mediatype|user",
        "iiurlwidth": 400,
    }
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    _log_step(f"Wikimedia Commons video search: {query}")
    raw = _curl_request(
        url,
        headers={"User-Agent": "ContentStudio/3.6 (Wikimedia Commons video search)"},
        timeout=20,
        max_bytes=4 * 1024 * 1024,
    )
    data = json.loads(raw.decode("utf-8"))
    pages = data.get("query", {}).get("pages", [])
    if isinstance(pages, dict):
        pages = list(pages.values())
    results = []
    for page in pages:
        if not isinstance(page, dict):
            continue
        imageinfo = page.get("imageinfo") or []
        if not imageinfo or not isinstance(imageinfo[0], dict):
            continue
        info = imageinfo[0]
        media_url = str(info.get("url") or "")
        thumbnail = str(info.get("thumburl") or "")
        mime = str(info.get("mime") or "").lower()
        media_type = str(info.get("mediatype") or "").upper()
        parsed = urllib.parse.urlsplit(media_url)
        extension = Path(parsed.path).suffix.lower()
        if (
            parsed.scheme != "https"
            or parsed.hostname != "upload.wikimedia.org"
            or media_type != "VIDEO"
            or not mime.startswith("video/")
            or extension not in {".webm", ".ogv", ".ogg", ".mp4", ".mkv"}
        ):
            continue
        title = str(page.get("title") or "")
        user = str(info.get("user") or "")
        results.append({
            "id": str(page.get("pageid") or title),
            "provider": "wikimedia",
            "type": "video",
            "title": title.removeprefix("File:"),
            "thumbnailUrl": thumbnail,
            "downloadUrl": media_url,
            "width": int(info.get("width") or 0),
            "height": int(info.get("height") or 0),
            "durationSec": 0,
            "author": user,
            "credit": user or "Wikimedia Commons",
            "source": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
            "sourcePageUrl": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
        })
    return results[:limit]


def _search_pexels(query: str, limit: int, key: str):
    url = f"https://api.pexels.com/v1/search?query={urllib.parse.quote(query)}&per_page={limit}"
    _log_step("Pexels search")
    raw = _curl_request(
        url, headers={"Authorization": key, "User-Agent": "ContentStudio/3.6 (Pexels stock search)"},
        timeout=15, max_bytes=4 * 1024 * 1024,
    )
    data = json.loads(raw.decode("utf-8"))
    results = []
    for photo in data.get("photos", []):
        results.append({
            "id": str(photo.get("id")), "provider": "pexels", "type": "photo",
            "title": photo.get("url", ""), "thumbnailUrl": photo.get("src", {}).get("medium", ""),
            "downloadUrl": photo.get("src", {}).get("original", ""), "width": photo.get("width", 0),
            "height": photo.get("height", 0), "durationSec": 0, "author": photo.get("photographer", ""),
            "credit": photo.get("photographer", "Pexels"),
            "source": photo.get("url", ""),
            "sourcePageUrl": photo.get("url", ""),
        })
    return results[:limit]


def _search_pexels_videos(query: str, limit: int, key: str, orientation: str = "all"):
    """Search the official Pexels video API and select a bounded MP4 rendition."""
    params = {"query": query, "per_page": max(1, min(80, int(limit)))}
    if orientation in {"portrait", "landscape", "square"}:
        params["orientation"] = orientation
    url = "https://api.pexels.com/v1/videos/search?" + urllib.parse.urlencode(params)
    _log_step("Pexels video search")
    raw = _curl_request(
        url,
        headers={"Authorization": key, "User-Agent": "ContentStudio/3.6 (Pexels video search)"},
        timeout=20,
        max_bytes=4 * 1024 * 1024,
    )
    data = json.loads(raw.decode("utf-8"))
    results = []
    for video in data.get("videos") or []:
        if not isinstance(video, dict):
            continue
        files = [
            item for item in (video.get("video_files") or [])
            if isinstance(item, dict)
            and str(item.get("file_type") or "").lower() == "video/mp4"
            and str(item.get("link") or "").startswith("https://")
            and int(item.get("width") or 0) > 0
            and int(item.get("height") or 0) > 0
        ]
        if not files:
            continue
        hd = [
            item for item in files
            if int(item.get("width") or 0) * int(item.get("height") or 0) <= 1920 * 1080
        ]
        selected = max(
            hd or files,
            key=lambda item: int(item.get("width") or 0) * int(item.get("height") or 0),
        )
        results.append({
            "id": str(video.get("id") or ""),
            "provider": "pexels",
            "type": "video",
            "title": str(video.get("url") or f"Pexels video {video.get('id') or ''}"),
            "thumbnailUrl": str(video.get("image") or ""),
            "downloadUrl": str(selected.get("link") or ""),
            "width": int(selected.get("width") or 0),
            "height": int(selected.get("height") or 0),
            "durationSec": int(video.get("duration") or 0),
            "author": str((video.get("user") or {}).get("name") or ""),
            "credit": str((video.get("user") or {}).get("name") or "Pexels"),
            "source": str(video.get("url") or ""),
            "sourcePageUrl": str(video.get("url") or ""),
        })
    return results[:limit]


def _search_pixabay(query: str, limit: int, key: str):
    params = {"key": key, "q": query, "per_page": limit, "image_type": "photo"}
    url = "https://pixabay.com/api/?" + urllib.parse.urlencode(params)
    _log_step("Pixabay search")
    raw = _curl_request(
        url, headers={"User-Agent": "ContentStudio/3.6 (Pixabay stock search)"},
        timeout=15, max_bytes=4 * 1024 * 1024,
    )
    data = json.loads(raw.decode("utf-8"))
    results = []
    for hit in data.get("hits", []):
        results.append({
            "id": str(hit.get("id")), "provider": "pixabay", "type": "photo",
            "title": hit.get("tags", ""), "thumbnailUrl": hit.get("previewURL", ""),
            "downloadUrl": hit.get("largeImageURL", ""), "width": hit.get("imageWidth", 0),
            "height": hit.get("imageHeight", 0), "durationSec": 0, "author": hit.get("user", ""),
            "credit": hit.get("user", "Pixabay"),
            "source": hit.get("pageURL", ""),
            "sourcePageUrl": hit.get("pageURL", ""),
        })
    return results[:limit]

def _search_pixabay_videos(query: str, limit: int, key: str):
    """Search Pixabay's public video endpoint and prefer its medium MP4 rendition."""
    params = {
        "key": key,
        "q": query,
        "per_page": max(3, min(200, int(limit))),
        "safesearch": "true",
    }
    url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(params)
    _log_step("Pixabay video search")
    raw = _curl_request(
        url,
        headers={"User-Agent": "ContentStudio/3.6 (Pixabay video search)"},
        timeout=20,
        max_bytes=4 * 1024 * 1024,
    )
    data = json.loads(raw.decode("utf-8"))
    results = []
    for hit in data.get("hits") or []:
        if not isinstance(hit, dict):
            continue
        renditions = hit.get("videos") or {}
        selected = None
        for quality in ("medium", "small", "large", "tiny"):
            candidate = renditions.get(quality) or {}
            link = str(candidate.get("url") or "")
            if (
                link.startswith("https://")
                and int(candidate.get("width") or 0) > 0
                and int(candidate.get("height") or 0) > 0
            ):
                selected = candidate
                break
        if not selected:
            continue
        results.append({
            "id": str(hit.get("id") or ""),
            "provider": "pixabay",
            "type": "video",
            "title": str(hit.get("tags") or ""),
            "thumbnailUrl": str(selected.get("thumbnail") or ""),
            "downloadUrl": str(selected.get("url") or ""),
            "width": int(selected.get("width") or 0),
            "height": int(selected.get("height") or 0),
            "durationSec": int(hit.get("duration") or 0),
            "author": str(hit.get("user") or ""),
            "credit": str(hit.get("user") or "Pixabay"),
            "source": str(hit.get("pageURL") or ""),
            "sourcePageUrl": str(hit.get("pageURL") or ""),
        })
    return results[:limit]



def _require_installed_ytdlp() -> Path:
    """Require the Bridge to install/verify yt-dlp in its own process first."""
    ytdlp = _ensure_cache_bin() / "yt-dlp"
    if not ytdlp.is_file() or not os.access(ytdlp, os.X_OK):
        raise RuntimeError(
            "yt-dlp belum terpasang; jalankan pembaruan melalui Bridge sebelum mencari atau mengunduh."
        )
    return ytdlp


# Keep yt-dlp's maintained client set as the first choice. YouTube changes
# client availability frequently; only try alternate public clients after a
# client-specific challenge/format failure. Authenticated cookies select
# yt-dlp's own authenticated default clients and must never be overridden.
_YTDLP_PUBLIC_PLAYER_CLIENT_FALLBACKS = ("mweb", "ios_producer")


def _ytdlp_player_client_attempts(cookie_args: list) -> list:
    attempts = [("default", [])]
    if cookie_args:
        return attempts
    for client in _YTDLP_PUBLIC_PLAYER_CLIENT_FALLBACKS:
        attempts.append((
            client,
            ["--extractor-args", f"youtube:player_client={client}"],
        ))
    return attempts


def _is_retryable_ytdlp_client_error(detail: str) -> bool:
    lowered = str(detail or "").lower()
    challenge = (
        "sign in to confirm" in lowered
        and (
            "not a bot" in lowered
            or "confirm you're human" in lowered
            or "confirm you are human" in lowered
            or "confirm you're a human" in lowered
            or "confirm you are a human" in lowered
        )
    )
    format_error = any(phrase in lowered for phrase in (
        "no video formats found",
        "requested format is not available",
        "requested format not available",
        "this video is not available",
        "http error 403",
        "http error 410",
    ))
    return challenge or format_error


def _is_youtube_url(url: str) -> bool:
    try:
        host = (urllib.parse.urlsplit(str(url or "")).hostname or "").lower().rstrip(".")
    except ValueError:
        return False
    return host == "youtu.be" or host == "youtube.com" or host.endswith(".youtube.com")


def _ytdlp_proxy_environment(proxy_url: str) -> dict:
    env = os.environ.copy()
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        env[key] = proxy_url
    env["NO_PROXY"] = ""
    env["no_proxy"] = ""
    return env


def _search_ytdlp(query: str, limit: int):
    """Search YouTube with current yt-dlp defaults and bounded public-client fallbacks."""
    ytdlp = _require_installed_ytdlp()
    cookie_args = _ytdlp_cookie_args()
    attempts = _ytdlp_player_client_attempts(cookie_args)
    errors = []

    for index, (client_name, client_args) in enumerate(attempts):
        try:
            with PublicEgressProxy() as proxy:
                safe_args = [
                    str(ytdlp),
                    "--ignore-config",
                    *cookie_args,
                    *client_args,
                    "--socket-timeout", "20",
                    "--retries", "1",
                    "--extractor-retries", "1",
                    f"ytsearch{limit}:{query}",
                    "--dump-json",
                    "--skip-download",
                    "--no-warnings",
                ]
                cmd = safe_args[:1] + ["--proxy", proxy.proxy_url] + safe_args[1:]
                _log_step(f"yt-dlp search using {client_name} client")
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=120,
                    check=False,
                    env=_ytdlp_proxy_environment(proxy.proxy_url),
                )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("Pencarian yt-dlp melewati batas waktu 120 detik") from exc

        diagnostic = (proc.stderr or proc.stdout or "unknown error").strip()
        results = []
        if proc.returncode == 0:
            for line in (proc.stdout or "").splitlines():
                try:
                    entry = json.loads(line)
                    if not isinstance(entry, dict) or not entry.get("id"):
                        continue
                    video_id = str(entry.get("id") or "")
                    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
                        continue
                    results.append({
                        "id": video_id,
                        "provider": "yt-dlp",
                        "type": "video",
                        "title": entry.get("title", ""),
                        "thumbnailUrl": entry.get("thumbnail", ""),
                        "downloadUrl": f"https://www.youtube.com/watch?v={video_id}",
                        "width": 0,
                        "height": 0,
                        "durationSec": entry.get("duration", 0),
                        "author": entry.get("uploader", ""),
                        "credit": entry.get("uploader", "YouTube"),
                        "source": f"https://www.youtube.com/watch?v={video_id}",
                        "sourcePageUrl": f"https://www.youtube.com/watch?v={video_id}",
                    })
                except (TypeError, ValueError):
                    continue
            if results:
                return results[:limit]
            if not diagnostic:
                return []

        errors.append((client_name, diagnostic[:240]))
        has_fallback = index + 1 < len(attempts)
        if has_fallback and _is_retryable_ytdlp_client_error(diagnostic):
            _log_step(f"YouTube client {client_name} ditolak; mencoba fallback {attempts[index + 1][0]}")
            continue
        break

    attempted = ", ".join(name for name, _ in attempts[:len(errors)])
    detail = errors[-1][1] if errors else "unknown error"
    raise RuntimeError(
        f"Pencarian YouTube gagal setelah client {attempted or 'default'}: {detail[:240]}"
    )

def _format_media_search_failure(errors) -> str:
    """Return safe, actionable diagnostics when every attempted source failed."""
    messages = []
    for source, error in (errors or [])[:3]:
        detail = str(error or "").strip()
        lowered = detail.lower()
        if source == "ytdlp" and "sign in to confirm" in lowered and (
            "not a bot" in lowered
            or "confirm you're human" in lowered
            or "confirm you are human" in lowered
        ):
            messages.append(
                "[youtube] Sign in to confirm you're not a bot. "
                "YouTube membatasi akses anonim; periksa atau impor ulang cookies.txt "
                "format Netscape melalui Pengaturan > Akses YouTube."
            )
        else:
            messages.append(f"{source}: {detail[:220] or type(error).__name__}")
    return "Pencarian media gagal: " + " | ".join(messages)


def search(args):
    parser = argparse.ArgumentParser(prog="media_fetcher.py search")
    parser.add_argument("--query", required=True)
    parser.add_argument("--source", default="auto", choices=["auto", "ytdlp", "wikimedia", "pexels", "pixabay"])
    parser.add_argument("--type", default="photo", choices=["video", "photo", "audio"])
    parser.add_argument("--orientation", default="all", choices=["portrait", "landscape", "all"])
    parser.add_argument("--limit", type=int, default=8)
    opts = parser.parse_args(args)

    pexels_key, pixabay_key = _load_stock_keys()
    
    results = []
    errors = []
    sources = []
    if opts.source == "auto":
        sources = ["ytdlp", "wikimedia", "pexels", "pixabay"]
    else:
        sources = [opts.source]

    for src in sources:
        try:
            if src == "wikimedia":
                if opts.type == "photo":
                    results.extend(_search_wikimedia(opts.query, opts.limit))
                elif opts.type == "video":
                    results.extend(_search_wikimedia_videos(opts.query, opts.limit))
            elif src == "pexels" and pexels_key:
                if opts.type == "photo":
                    results.extend(_search_pexels(opts.query, opts.limit, pexels_key))
                elif opts.type == "video":
                    results.extend(_search_pexels_videos(opts.query, opts.limit, pexels_key, opts.orientation))
            elif src == "pixabay" and pixabay_key:
                if opts.type == "photo":
                    results.extend(_search_pixabay(opts.query, opts.limit, pixabay_key))
                elif opts.type == "video":
                    results.extend(_search_pixabay_videos(opts.query, opts.limit, pixabay_key))
            elif src == "pexels" and opts.source == "pexels" and opts.type in {"photo", "video"}:
                raise RuntimeError("API key Pexels belum dikonfigurasi di Pengaturan Media.")
            elif src == "pixabay" and opts.source == "pixabay" and opts.type in {"photo", "video"}:
                raise RuntimeError("API key Pixabay belum dikonfigurasi di Pengaturan Media.")
            elif src == "ytdlp" and opts.type == "video":
                results.extend(_search_ytdlp(opts.query, opts.limit))
        except Exception as e:
            errors.append((src, e))
            _log_step(f"Error during {src} search: {e}")

    # An empty result after a provider failure is not a successful search.
    # Keep the JSON array contract for successful/no-result searches.
    results = results[: opts.limit]
    if not results and errors:
        print(_format_media_search_failure(errors), file=sys.stderr, flush=True)
        raise SystemExit(1)
    json.dump(results, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.flush()

def _stock_media_keys_path() -> Path:
    """Resolve the shared Bridge/Python stock-media key file.

    The explicit Bridge path wins. Standalone engine use prefers the
    ContentStudio canonical path, then reads the legacy ~/.cache file only
    when no canonical file exists, preserving existing user installations.
    """
    home = Path(os.getenv("HOME", "~")).expanduser()
    explicit = str(os.getenv("CONTENTSTUDIO_MEDIA_KEYS_FILE") or "").strip()
    if explicit:
        preferred = Path(explicit).expanduser()
        if preferred.is_file():
            return preferred
        legacy = home / ".cache" / "media_keys.json"
        return legacy if legacy.is_file() else preferred

    root = str(os.getenv("CONTENTSTUDIO_ROOT") or "").strip()
    content_root = Path(root).expanduser() if root else home / "ContentStudio"
    canonical = content_root / ".cache" / "media_keys.json"
    legacy = home / ".cache" / "media_keys.json"
    if canonical.is_file() or not legacy.is_file():
        return canonical
    return legacy


def _load_stock_keys() -> tuple:
    """Load Pexels/Pixabay keys without exposing them in logs or output."""
    key_path = _stock_media_keys_path()
    try:
        with key_path.open("r", encoding="utf-8") as stream:
            keys = json.load(stream)
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None, None

    if not isinstance(keys, dict):
        return None, None
    pexels = keys.get("pexelsKey")
    pixabay = keys.get("pixabayKey")
    return (
        pexels.strip() if isinstance(pexels, str) and pexels.strip() else None,
        pixabay.strip() if isinstance(pixabay, str) and pixabay.strip() else None,
    )


def search_media(query: str, media_type: str = "video", limit: int = 6,
                 orientation: str = "all", source: str = "auto") -> list:
    """Cari media stok in-process (tanpa argparse) untuk loop tool agen."""
    q = (query or "").strip()
    if not q:
        return []
    media_type = media_type if media_type in ("video", "photo", "audio") else "video"
    limit = max(1, min(12, int(limit or 6)))
    pexels_key, pixabay_key = _load_stock_keys()

    if source == "auto":
        sources = ["ytdlp", "wikimedia", "pexels", "pixabay"]
    else:
        sources = [source]

    results = []
    errors = []
    for src in sources:
        try:
            if src == "wikimedia":
                if media_type == "photo":
                    results.extend(_search_wikimedia(q, limit))
                elif media_type == "video":
                    results.extend(_search_wikimedia_videos(q, limit))
            elif src == "pexels" and pexels_key:
                if media_type == "photo":
                    results.extend(_search_pexels(q, limit, pexels_key))
                elif media_type == "video":
                    results.extend(_search_pexels_videos(q, limit, pexels_key, orientation))
            elif src == "pixabay" and pixabay_key:
                if media_type == "photo":
                    results.extend(_search_pixabay(q, limit, pixabay_key))
                elif media_type == "video":
                    results.extend(_search_pixabay_videos(q, limit, pixabay_key))
            elif src == "pexels" and source == "pexels" and media_type in {"photo", "video"}:
                raise RuntimeError("API key Pexels belum dikonfigurasi di Pengaturan Media.")
            elif src == "pixabay" and source == "pixabay" and media_type in {"photo", "video"}:
                raise RuntimeError("API key Pixabay belum dikonfigurasi di Pengaturan Media.")
            elif src == "ytdlp" and media_type == "video":
                results.extend(_search_ytdlp(q, limit))
        except Exception as exc:
            errors.append((src, exc))
            _log_step(f"Pencarian {src} gagal: {exc}")
    results = results[:limit]
    if not results and errors:
        raise RuntimeError(_format_media_search_failure(errors))
    return results



# ---------------------------------------------------------------------------
# Media Auto-QA ("Mata" Agent)
# ---------------------------------------------------------------------------

def run_qa(file_path: str, expected_ratio: str = None) -> dict:
    """Fail-closed structural media validation using one authoritative ffprobe result."""
    _log_step("Memeriksa kualitas media (QA)...")
    p = Path(file_path)
    base = {"ok": False, "passed": False, "width": 0, "height": 0, "durationSec": 0,
            "orientation": "unknown", "codec": "", "hasAudio": False, "issues": [], "qaFrames": []}
    if not p.is_file():
        base["issues"] = [f"File tidak ditemukan: {file_path}"]
        return base
    try:
        if p.stat().st_size <= 0:
            base["issues"] = ["File media kosong"]
            return base
    except OSError as exc:
        base["issues"] = [f"File media tidak dapat diakses: {exc}"]
        return base

    image_exts = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
    audio_exts = {".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg", ".opus"}
    is_image, is_audio = p.suffix.lower() in image_exts, p.suffix.lower() in audio_exts
    issues = []
    ffprobe, ffmpeg = _get_ffprobe_bin(), _get_ffmpeg_bin()
    try:
        probe = subprocess.run([ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15)
        if probe.returncode != 0:
            detail = (probe.stderr or "").strip()[:240]
            raise RuntimeError(f"ffprobe exit {probe.returncode}" + (f": {detail}" if detail else ""))
        payload = json.loads(probe.stdout or "")
        if not isinstance(payload, dict) or not isinstance(payload.get("streams"), list):
            raise ValueError("Struktur JSON ffprobe tidak valid atau daftar stream hilang")
        fmt = payload.get("format") or {}
        if not isinstance(fmt, dict):
            raise ValueError("Metadata format ffprobe tidak valid")
    except Exception as exc:
        base["issues"] = [f"Probe media gagal atau tidak dapat dipastikan: {str(exc)[:240]}"]
        return base

    base["ok"] = True
    streams = payload["streams"]
    videos = [x for x in streams if isinstance(x, dict) and x.get("codec_type") == "video"]
    audios = [x for x in streams if isinstance(x, dict) and x.get("codec_type") == "audio"]
    base["hasAudio"] = bool(audios)
    primary = (audios[0] if is_audio and audios else (videos[0] if videos else {}))
    try:
        base["width"] = int(primary.get("width") or 0) if not is_audio else 0
        base["height"] = int(primary.get("height") or 0) if not is_audio else 0
    except (TypeError, ValueError):
        issues.append("Dimensi stream tidak valid")
    base["codec"] = str(primary.get("codec_name") or "")
    raw_duration = fmt.get("duration")
    if raw_duration in (None, ""):
        raw_duration = primary.get("duration")
    try:
        duration = float(raw_duration) if raw_duration not in (None, "") else 0.0
        if not (duration >= 0 and duration < float("inf")):
            raise ValueError("durasi bukan angka finite")
        base["durationSec"] = round(duration, 2)
    except (TypeError, ValueError, OverflowError):
        issues.append("Metadata durasi tidak valid")

    width, height = base["width"], base["height"]
    if is_audio:
        if not audios:
            issues.append("Audio stream wajib tidak ditemukan")
        if base["durationSec"] <= 0:
            issues.append("Durasi audio tidak valid")
    elif is_image:
        if not videos or width <= 0 or height <= 0:
            issues.append("Image tidak memiliki stream/dimensi yang dapat dibaca")
    else:
        if not videos:
            issues.append("Video stream wajib tidak ditemukan")
        if width <= 0 or height <= 0:
            issues.append("Dimensi video tidak valid")
        if base["durationSec"] <= 0:
            issues.append("Durasi video tidak valid")
    if width > 0 and height > 0 and min(width, height) < 480:
        issues.append(f"Resolusi terlalu rendah: {width}x{height} (minimal 480p)")
    if not is_image and base["durationSec"] > 0 and base["durationSec"] < 1.0:
        issues.append(f"Durasi terlalu pendek: {base['durationSec']:.1f} detik (kurang dari 1 detik)")
    if height > width > 0:
        base["orientation"] = "vertical"
    elif width > height > 0:
        base["orientation"] = "horizontal"
    elif width == height and width > 0:
        base["orientation"] = "square"
    if expected_ratio == "9:16" and base["orientation"] == "horizontal":
        issues.append("Orientasi horizontal bertolak belakang dengan expected ratio 9:16")
    elif expected_ratio == "16:9" and base["orientation"] == "vertical":
        issues.append("Orientasi vertical bertolak belakang dengan expected ratio 16:9")

    frames = []
    if not is_audio and not is_image and width > 0 and height > 0 and base["durationSec"] >= 1:
        try:
            qa_dir = Path(os.getenv("HOME", "~")) / ".cache" / "qa_frames"
            qa_dir.mkdir(parents=True, exist_ok=True)
            stem = re.sub(r"[^a-zA-Z0-9_-]", "_", p.stem)
            for idx, point in enumerate((0.10, 0.50, 0.85), start=1):
                dest = qa_dir / f"{stem}_{os.getpid()}_kf{idx}.png"
                frame = subprocess.run([ffmpeg, "-y", "-ss", f"{base['durationSec'] * point:.2f}", "-i", str(p),
                                        "-vframes", "1", "-vf", "scale='min(480,iw)':-1", str(dest)],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
                if frame.returncode == 0 and dest.is_file() and dest.stat().st_size > 0:
                    frames.append(str(dest))
        except Exception as exc:
            _log_step(f"Ekstraksi keyframe QA dilewati: {exc}")
    base["qaFrames"], base["issues"] = frames, issues
    base["passed"] = not issues
    return base

def qa(args):
    parser = argparse.ArgumentParser(prog="media_fetcher.py qa")
    parser.add_argument("--file", required=True)
    parser.add_argument("--expected-ratio", default=None, choices=["9:16", "16:9"])
    opts = parser.parse_args(args)
    res = run_qa(opts.file, opts.expected_ratio)
    json.dump(res, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    sys.stdout.flush()
    sys.exit(0 if res.get("passed") is True else 1)

# ---------------------------------------------------------------------------
# Download implementation
# ---------------------------------------------------------------------------

def _validate_media_download_url(raw_url: str) -> str:
    """Validate the caller-supplied URL before invoking yt-dlp.

    This uses the same public-address policy as Python-owned network fetches.
    yt-dlp may still issue independent extractor, redirect, manifest, and
    segment requests; those need a separate process egress boundary.
    """
    if not isinstance(raw_url, str):
        raise ValueError("URL unduhan harus berupa teks HTTP(S)")
    url = raw_url.strip()
    if (not url or url != raw_url or len(url) > 4096
            or any(ord(char) < 32 or ord(char) == 127 for char in url)):
        raise ValueError("URL unduhan kosong, terlalu panjang, atau mengandung karakter kontrol")
    from engine.public_network import resolve_public_http_target
    parsed, _pinned_ip = resolve_public_http_target(url)
    default_port = 443 if parsed.scheme == "https" else 80
    port = parsed.port if parsed.port is not None else default_port
    if port != default_port:
        raise ValueError("Unduhan yt-dlp hanya mendukung port HTTP 80 dan HTTPS 443")
    return url

def _resolve_download_project_dir(project_name: str) -> Optional[Path]:
    try:
        name = validate_workspace_name(project_name)
    except ValueError as exc:
        raise ValueError("Nama project tidak valid") from exc

    workspaces_path = Path("workspaces")
    if not workspaces_path.exists():
        return None
    if workspaces_path.is_symlink() or not workspaces_path.is_dir():
        raise ValueError("Root workspace harus berupa direktori lokal, bukan symlink")
    workspaces_root = workspaces_path.resolve(strict=True)
    candidate = workspaces_root / name
    try:
        metadata = candidate.lstat()
    except FileNotFoundError:
        return None
    if candidate.is_symlink() or not candidate.is_dir():
        raise ValueError("Workspace project harus berupa direktori lokal, bukan symlink")
    resolved = candidate.resolve(strict=True)
    if resolved.parent != workspaces_root:
        raise ValueError("Workspace project berada di luar direktori workspace")
    return candidate


def _ensure_project_media_dir(workspace: Path, folder: str) -> Path:
    if folder not in {"assets", "audio"}:
        raise ValueError("Folder media project tidak valid")
    target = workspace / folder
    target.mkdir(exist_ok=True)
    metadata = target.lstat()
    if target.is_symlink() or not target.is_dir() or target.resolve(strict=True).parent != workspace.resolve(strict=True):
        raise ValueError("Folder media project harus berupa direktori lokal")
    return target


def download(args):
    parser = argparse.ArgumentParser(prog="media_fetcher.py download")
    parser.add_argument("--url", required=True)
    parser.add_argument("--filename")
    parser.add_argument("--project")
    parser.add_argument("--audio-only", action="store_true")
    parser.add_argument("--start")
    parser.add_argument("--end")
    opts = parser.parse_args(args)

    safe_url = _validate_media_download_url(opts.url)
    if opts.project and _resolve_download_project_dir(opts.project) is None:
        raise ValueError(
            f"Workspace project '{opts.project}' tidak ditemukan; unduhan dibatalkan."
        )

    cache_bin = _ensure_cache_bin()
    ytdlp = _require_installed_ytdlp()

    lib_media_dir = Path("library/media")
    lib_media_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(opts.filename).name if opts.filename else "%(title)s.%(ext)s"
    if safe_name in ("", ".", ".."):
        raise ValueError("Nama file unduhan tidak valid")

    safe_protocols = r'^(https?|http_dash_segments|m3u8_native)$'
    safe_format = (
        'bestvideo[protocol~="' + safe_protocols + '"]+'
        'bestaudio[protocol~="' + safe_protocols + '"]/'
        'best[protocol~="' + safe_protocols + '"]'
    )
    cookie_args = _ytdlp_cookie_args()
    attempts = (
        _ytdlp_player_client_attempts(cookie_args)
        if _is_youtube_url(safe_url)
        else [("default", [])]
    )
    allowed_exts = {
        ".mp4", ".mov", ".mkv", ".webm", ".m4v", ".mp3", ".wav",
        ".aac", ".m4a", ".flac", ".ogg", ".opus", ".jpg", ".jpeg",
        ".png", ".webp", ".bmp", ".gif",
    }
    errors = []
    final_file = None
    qa_res = None

    # Separate staging directories prevent partial artifacts from one failed
    # player client from being accepted as output from another attempt.
    with tempfile.TemporaryDirectory(prefix=".download-", dir=str(lib_media_dir)) as staging:
        for index, (client_name, client_args) in enumerate(attempts):
            attempt_dir = Path(staging) / f"client-{index}"
            attempt_dir.mkdir(parents=True, exist_ok=True)
            out_template = str(attempt_dir / safe_name)

            try:
                with PublicEgressProxy() as proxy:
                    cmd = [
                        str(ytdlp),
                        "--ignore-config",
                        *cookie_args,
                        *client_args,
                        "--hls-prefer-native",
                        "--format", safe_format,
                        "--proxy", proxy.proxy_url,
                        safe_url,
                        "--no-playlist",
                        "-o", out_template,
                    ]
                    if opts.audio_only:
                        cmd.extend(["-x", "--audio-format", "mp3"])
                    if opts.start and opts.end:
                        cmd.extend(["--download-sections", f"*{opts.start}-{opts.end}"])
                    cmd.append(f"--ffmpeg-location={cache_bin}")
                    _log_step(f"yt-dlp download using {client_name} client")
                    subprocess.run(
                        cmd,
                        check=True,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                        timeout=600,
                        env=_ytdlp_proxy_environment(proxy.proxy_url),
                    )
            except subprocess.CalledProcessError as exc:
                detail = (exc.stderr or exc.stdout or str(exc)).strip()[:300]
                errors.append((client_name, detail))
                has_fallback = index + 1 < len(attempts)
                if has_fallback and _is_retryable_ytdlp_client_error(detail):
                    _log_step(
                        f"YouTube download client {client_name} ditolak; "
                        f"mencoba fallback {attempts[index + 1][0]}"
                    )
                    continue
                raise RuntimeError("Unduhan yt-dlp gagal: " + detail) from exc
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError("Unduhan yt-dlp melewati batas waktu 600 detik") from exc

            artifacts = []
            for candidate in attempt_dir.rglob("*"):
                if not candidate.is_file() or candidate.suffix.lower() not in allowed_exts:
                    continue
                try:
                    if candidate.stat().st_size > 0:
                        artifacts.append(candidate)
                except OSError:
                    continue

            if len(artifacts) != 1:
                detail = "Unduhan tidak menghasilkan tepat satu file media baru yang valid"
                errors.append((client_name, detail))
                if index + 1 < len(attempts):
                    _log_step(
                        f"YouTube client {client_name} tidak menghasilkan satu file; "
                        f"mencoba fallback {attempts[index + 1][0]}"
                    )
                    continue
                raise RuntimeError(detail)

            candidate = artifacts[0]
            qa_res = run_qa(str(candidate))
            if isinstance(qa_res, dict) and qa_res.get("passed") is True:
                final_file = lib_media_dir / (
                    "download-" + uuid.uuid4().hex + candidate.suffix.lower()
                )
                os.replace(str(candidate), str(final_file))
                break

            issues = qa_res.get("issues", []) if isinstance(qa_res, dict) else []
            detail = "Media hasil unduhan gagal QA: " + "; ".join(map(str, issues))[:300]
            errors.append((client_name, detail))
            if index + 1 < len(attempts):
                _log_step(
                    f"Media dari client {client_name} gagal QA; "
                    f"mencoba fallback {attempts[index + 1][0]}"
                )
                continue
            raise RuntimeError(detail)

    if final_file is None:
        summary = "; ".join(f"{name}: {detail}" for name, detail in errors[-3:])
        raise RuntimeError("Unduhan YouTube gagal pada semua client: " + (summary or "unknown error"))

    project_saved_path = None
    if opts.project:
        ws_dir = _resolve_download_project_dir(opts.project)
        if ws_dir is None:
            raise RuntimeError(
                f"Workspace project '{opts.project}' tidak tersedia lagi; media tidak dapat disalin ke project."
            )
        audio_extensions = {".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg", ".opus"}
        media_folder = "audio" if opts.audio_only or final_file.suffix.lower() in audio_extensions else "assets"
        target_dir = _ensure_project_media_dir(ws_dir, media_folder)
        dest = target_dir / final_file.name
        tmp_dest = dest.with_name(dest.name + "." + uuid.uuid4().hex + ".part")
        try:
            shutil.copy2(final_file, tmp_dest)
            if not tmp_dest.is_file() or tmp_dest.stat().st_size != final_file.stat().st_size:
                raise RuntimeError("Salinan media project tidak lengkap")
            os.replace(str(tmp_dest), str(dest))
            project_saved_path = str(dest)
        finally:
            try:
                if tmp_dest.exists():
                    tmp_dest.unlink()
            except OSError:
                pass
        _log_step(f"Media disalin ke project '{opts.project}'")

    res_out = {
        "status": "ok",
        "file": str(final_file),
        "projectFile": project_saved_path,
        "project": opts.project,
        "qa": qa_res,
    }
    json.dump(res_out, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    sys.stdout.flush()

# ---------------------------------------------------------------------------
# Hybrid Router wrapper (kompatibel dengan engine/assets/router.py)
# ---------------------------------------------------------------------------

def resolve_via_router(project: str, force: bool = False, scene: int = None) -> dict:
    """Delegasikan resolusi aset seluruh scene ke router hybrid 5 worker."""
    from engine.assets.router import resolve_assets
    return resolve_assets(project, force=force, only=scene)

def resolve_assets_cmd(args):
    parser = argparse.ArgumentParser(prog="media_fetcher.py resolve-assets")
    parser.add_argument("--project", required=True)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--scene", type=int, default=None)
    opts = parser.parse_args(args)
    _log_step(f"Resolving assets via hybrid router for '{opts.project}'")
    res = resolve_via_router(opts.project, force=opts.force, scene=opts.scene)
    json.dump(res, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    sys.stdout.flush()
    sys.exit(0 if res.get("status") == "ok" else 1)

# ---------------------------------------------------------------------------
# CLI dispatcher
# ---------------------------------------------------------------------------

def main():
    if len(sys.argv) < 2:
        sys.stderr.write("Usage: media_fetcher.py <command> [options]\n")
        sys.exit(1)
    cmd = sys.argv[1]
    if cmd == "update-ytdlp":
        update_ytdlp()
    elif cmd == "search":
        search(sys.argv[2:])
    elif cmd == "download":
        download(sys.argv[2:])
    elif cmd == "qa":
        qa(sys.argv[2:])
    elif cmd == "resolve-assets":
        resolve_assets_cmd(sys.argv[2:])
    else:
        sys.stderr.write(f"Unknown command: {cmd}\n")
        sys.exit(2)

if __name__ == "__main__":
    main()
