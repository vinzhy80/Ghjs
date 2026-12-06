#!/usr/bin/env python3
"""
ContentStudio Autonomous Media Engine (engine/media_fetcher.py)

Features:
  * `update-ytdlp` – install a pinned, SHA-256-verified yt-dlp release into $HOME/.cache/bin/yt-dlp,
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
import hashlib
import html
import subprocess
import shutil
import ipaddress
import socket
import argparse
import urllib.request
import urllib.error
import urllib.parse
import time
import re
from pathlib import Path
from typing import Optional

from engine.runtime import get_root_dir, get_workspace_dir as resolve_workspace_dir

YTDLP_VERSION = "2026.11.23"
YTDLP_SHA256 = "e8665ed64d6b9172773e812f891fb707a0cb1ee8d9ef4fc1acb00cabee4c5256"
YTDLP_MAX_BYTES = 10 * 1024 * 1024

def _get_ffmpeg_bin() -> str:
    cache_bin = _ensure_cache_bin() / "ffmpeg"
    if cache_bin.exists():
        return str(cache_bin)
    which = shutil.which("ffmpeg")
    if which:
        return which
    prefix = os.environ.get("PREFIX", "").strip()
    candidates = [os.path.join(prefix, "bin", "ffmpeg")] if prefix else []
    candidates.append("/system/bin/ffmpeg")
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return "ffmpeg"

def _get_ffprobe_bin() -> str:
    cache_bin = _ensure_cache_bin() / "ffprobe"
    if cache_bin.exists():
        return str(cache_bin)
    which = shutil.which("ffprobe")
    if which:
        return which
    prefix = os.environ.get("PREFIX", "").strip()
    candidates = [os.path.join(prefix, "bin", "ffprobe")] if prefix else []
    candidates.append("/system/bin/ffprobe")
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return "ffprobe"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _log_step(message: str) -> None:
    sys.stderr.write(f"[STEP] {message}\n")
    sys.stderr.flush()

def _ensure_cache_bin() -> Path:
    cache_dir = Path(os.getenv("HOME", "~")) / ".cache" / "bin"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir

def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _download_file(
    url: str,
    dest: Path,
    timeout: int = 30,
    expected_sha256: str = "",
    max_bytes: int = YTDLP_MAX_BYTES,
) -> None:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise RuntimeError("Binary download requires a valid HTTPS URL")
    safe_url = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))
    part_path = dest.with_name(dest.name + ".part")
    _log_step(f"Downloading verified binary from {safe_url}")
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            final_url = urllib.parse.urlsplit(resp.geturl())
            if final_url.scheme != "https":
                raise RuntimeError("Binary download redirected away from HTTPS")
            content_length = resp.headers.get("Content-Length")
            if content_length:
                try:
                    if int(content_length) > max_bytes:
                        raise RuntimeError("Downloaded binary exceeds the size limit")
                except ValueError:
                    pass
            total = 0
            with open(part_path, "wb") as out:
                while True:
                    chunk = resp.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > max_bytes:
                        raise RuntimeError("Downloaded binary exceeds the size limit")
                    out.write(chunk)
        if not expected_sha256:
            raise RuntimeError("A pinned SHA-256 digest is required for binary downloads")
        actual_sha256 = _sha256_file(part_path)
        if actual_sha256.lower() != expected_sha256.lower():
            raise RuntimeError("Downloaded binary SHA-256 verification failed")
        os.replace(part_path, dest)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Binary download failed: HTTP {exc.code}") from None
    except urllib.error.URLError:
        raise RuntimeError("Binary download failed: network or TLS error") from None
    finally:
        try:
            if part_path.exists():
                part_path.unlink()
        except OSError:
            pass
    _log_step(f"SHA-256 verified; saved {dest.name} ({dest.stat().st_size} bytes)")

# ---------------------------------------------------------------------------
# yt‑dlp setup
# ---------------------------------------------------------------------------

def update_ytdlp() -> None:
    cache_bin = _ensure_cache_bin()
    ytdlp_path = cache_bin / "yt-dlp"
    if ytdlp_path.is_file():
        try:
            if _sha256_file(ytdlp_path) == YTDLP_SHA256:
                ytdlp_path.chmod(0o755)
                _log_step(f"yt-dlp {YTDLP_VERSION} already verified")
                return
        except OSError:
            pass

    url = f"https://github.com/yt-dlp/yt-dlp/releases/download/{YTDLP_VERSION}/yt-dlp"
    # Download to a temporary file, verify the pinned digest, then atomically replace.
    # A failed update never deletes or overwrites the last working binary.
    _download_file(url, ytdlp_path, expected_sha256=YTDLP_SHA256, max_bytes=YTDLP_MAX_BYTES)
    ytdlp_path.chmod(0o755)
    _log_step(f"yt-dlp {YTDLP_VERSION} verified and executable")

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

def _orientation_matches(width: int, height: int, orientation: str) -> bool:
    if width <= 0 or height <= 0:
        return False
    if orientation == "portrait":
        return height > width
    if orientation == "landscape":
        return width > height
    return True


def _choose_video_file(files: list, orientation: str):
    candidates = []
    for item in files:
        if not isinstance(item, dict) or not item.get("url") and not item.get("link"):
            continue
        width = int(item.get("width") or 0)
        height = int(item.get("height") or 0)
        if not _orientation_matches(width, height, orientation):
            continue
        candidates.append(item)
    if not candidates:
        return None
    efficient = [
        item for item in candidates
        if max(int(item.get("width") or 0), int(item.get("height") or 0)) <= 1920
    ]
    return max(
        efficient or candidates,
        key=lambda item: int(item.get("width") or 0) * int(item.get("height") or 0),
    )


def _search_pexels_videos(query: str, limit: int, key: str, orientation: str = "all"):
    params = {"query": query, "per_page": min(max(1, limit * 2), 30)}
    if orientation in ("portrait", "landscape"):
        params["orientation"] = orientation
    url = "https://api.pexels.com/v1/videos/search?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": key, "User-Agent": "ContentStudio/2.0"})
    _log_step("Pexels video search")
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.load(resp)

    results = []
    for video in data.get("videos", []):
        selected = _choose_video_file(video.get("video_files") or [], orientation)
        if not selected:
            continue
        pictures = video.get("video_pictures") or []
        thumbnail = video.get("image") or (pictures[0].get("picture", "") if pictures else "")
        results.append({
            "id": str(video.get("id")),
            "provider": "pexels",
            "type": "video",
            "title": f"Pexels video {video.get('id')}",
            "thumbnailUrl": thumbnail,
            "downloadUrl": selected.get("link", ""),
            "sourceUrl": video.get("url", ""),
            "width": int(selected.get("width") or 0),
            "height": int(selected.get("height") or 0),
            "durationSec": float(video.get("duration") or 0),
            "author": (video.get("user") or {}).get("name", ""),
            "licenseName": "Pexels License",
            "licenseUrl": "https://www.pexels.com/license/",
        })
        if len(results) >= limit:
            break
    return results


def _search_pixabay_videos(query: str, limit: int, key: str, orientation: str = "all"):
    params = {
        "key": key,
        "q": query,
        "per_page": min(max(3, limit * 2), 30),
        "video_type": "film",
        "safesearch": "true",
    }
    url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(params)
    _log_step("Pixabay video search")
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Pixabay video API request failed: HTTP {exc.code}") from None
    except urllib.error.URLError:
        raise RuntimeError("Pixabay video API request failed: network or TLS error") from None

    results = []
    for hit in data.get("hits", []):
        variants = list((hit.get("videos") or {}).values())
        selected = _choose_video_file(variants, orientation)
        if not selected:
            continue
        results.append({
            "id": str(hit.get("id")),
            "provider": "pixabay",
            "type": "video",
            "title": hit.get("tags", ""),
            "thumbnailUrl": selected.get("thumbnail", ""),
            "downloadUrl": selected.get("url", ""),
            "sourceUrl": hit.get("pageURL", ""),
            "width": int(selected.get("width") or 0),
            "height": int(selected.get("height") or 0),
            "durationSec": float(hit.get("duration") or 0),
            "author": hit.get("user", ""),
            "licenseName": "Pixabay License",
            "licenseUrl": "https://pixabay.com/service/license-summary/",
            "licenseName": "Pixabay License",
            "licenseUrl": "https://pixabay.com/service/license-summary/",
        })
        if len(results) >= limit:
            break
    return results


def _plain_metadata_text(value) -> str:
    raw = value.get("value", "") if isinstance(value, dict) else value
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(raw or "")))).strip()


def _wikimedia_license_allowed(name: str) -> bool:
    normalized = re.sub(r"\s+", " ", str(name or "")).strip()
    upper = normalized.upper()
    if not upper:
        return False
    if "PUBLIC DOMAIN" in upper or "CC0" in upper:
        return True
    if re.search(r"\b(NC|ND)\b", upper):
        return False
    return bool(re.match(r"^CC BY(?:-SA)?(?:\s|$)", upper))


def _search_wikimedia(query: str, limit: int):
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": query,
        "gsrlimit": min(max(1, limit * 3), 30),
        "prop": "imageinfo|info",
        "inprop": "url",
        "iiprop": "url|size|extmetadata",
        "iiurlwidth": 400,
    }
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    _log_step(f"Wikimedia search: {query}")
    with urllib.request.urlopen(url, timeout=15) as resp:
        data = json.load(resp)
    results = []
    for page in data.get("query", {}).get("pages", {}).values():
        img = (page.get("imageinfo") or [{}])[0]
        metadata = img.get("extmetadata") or {}
        license_name = _plain_metadata_text(metadata.get("LicenseShortName"))
        if not _wikimedia_license_allowed(license_name):
            continue
        author = _plain_metadata_text(metadata.get("Artist")) or _plain_metadata_text(metadata.get("Credit"))
        results.append({
            "id": str(page.get("pageid")),
            "provider": "wikimedia",
            "type": "photo",
            "title": page.get("title", ""),
            "sourceUrl": page.get("fullurl", ""),
            "thumbnailUrl": img.get("thumburl", ""),
            "downloadUrl": img.get("url", ""),
            "width": img.get("width", 0),
            "height": img.get("height", 0),
            "durationSec": 0,
            "author": author,
            "licenseName": license_name,
            "licenseUrl": _plain_metadata_text(metadata.get("LicenseUrl")),
        })
        if len(results) >= limit:
            break
    return results

def _search_pexels(query: str, limit: int, key: str):
    url = f"https://api.pexels.com/v1/search?query={urllib.parse.quote(query)}&per_page={limit}"
    req = urllib.request.Request(url, headers={"Authorization": key})
    _log_step("Pexels search")
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.load(resp)
    results = []
    for photo in data.get("photos", []):
        results.append({
            "id": str(photo.get("id")),
            "provider": "pexels",
            "type": "photo",
            "title": photo.get("url", ""),
            "sourceUrl": photo.get("url", ""),
            "thumbnailUrl": photo.get("src", {}).get("medium", ""),
            "downloadUrl": photo.get("src", {}).get("original", ""),
            "width": photo.get("width", 0),
            "height": photo.get("height", 0),
            "durationSec": 0,
            "author": photo.get("photographer", ""),
            "licenseName": "Pexels License",
            "licenseUrl": "https://www.pexels.com/license/",
        })
    return results[:limit]

def _search_pixabay(query: str, limit: int, key: str):
    params = {"key": key, "q": query, "per_page": limit, "image_type": "photo"}
    url = "https://pixabay.com/api/?" + urllib.parse.urlencode(params)
    _log_step("Pixabay search")
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Pixabay API request failed: HTTP {exc.code}") from None
    except urllib.error.URLError:
        raise RuntimeError("Pixabay API request failed: network or TLS error") from None
    results = []
    for hit in data.get("hits", []):
        results.append({
            "id": str(hit.get("id")),
            "provider": "pixabay",
            "type": "photo",
            "title": hit.get("tags", ""),
            "sourceUrl": hit.get("pageURL", ""),
            "thumbnailUrl": hit.get("previewURL", ""),
            "downloadUrl": hit.get("largeImageURL", ""),
            "width": hit.get("imageWidth", 0),
            "height": hit.get("imageHeight", 0),
            "durationSec": 0,
            "author": hit.get("user", ""),
        })
    return results[:limit]

def _search_ytdlp(query: str, limit: int):
    # yt‑dlp can perform a YouTube search and return JSON lines.
    cache_bin = _ensure_cache_bin()
    ytdlp = cache_bin / "yt-dlp"
    if not ytdlp.exists():
        _log_step("yt‑dlp not found – running update‑ytdlp first")
        update_ytdlp()
    cmd = [str(ytdlp), f"ytsearch{limit}:{query}", "--dump-json", "--skip-download", "--no-warnings"]
    _log_step(f"yt‑dlp search command: {' '.join(cmd)}")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    results = []
    for line in proc.stdout.splitlines():
        try:
            entry = json.loads(line)
            results.append({
                "id": entry.get("id", ""),
                "provider": "yt-dlp",
                "type": "video",
                "title": entry.get("title", ""),
                "thumbnailUrl": entry.get("thumbnail", ""),
                "downloadUrl": f"https://www.youtube.com/watch?v={entry.get('id')}",
                "sourceUrl": f"https://www.youtube.com/watch?v={entry.get('id')}",
                "width": 0,
                "height": 0,
                "durationSec": entry.get("duration", 0),
                "author": entry.get("uploader", ""),
                "licenseName": "Not verified",
                "licenseUrl": "",
            })
        except Exception:
            continue
    return results

def search(args):
    parser = argparse.ArgumentParser(prog="media_fetcher.py search")
    parser.add_argument("--query", required=True)
    parser.add_argument("--source", default="auto", choices=["auto", "ytdlp", "wikimedia", "pexels", "pixabay"])
    parser.add_argument("--type", default="photo", choices=["video", "photo", "audio"])
    parser.add_argument("--orientation", default="all", choices=["portrait", "landscape", "all"])
    parser.add_argument("--limit", type=int, default=8)
    opts = parser.parse_args(args)

    # Resolve BYOK keys
    key_path = Path(os.getenv("HOME", "~")) / ".cache" / "media_keys.json"
    pexels_key = pixabay_key = None
    if key_path.exists():
        try:
            keys = json.load(open(key_path))
            pexels_key = keys.get("pexelsKey")
            pixabay_key = keys.get("pixabayKey")
        except Exception:
            pass

    results = []
    sources = []
    if opts.source == "auto":
        sources = ["ytdlp", "wikimedia", "pexels", "pixabay"]
    else:
        sources = [opts.source]

    for src in sources:
        try:
            if src == "wikimedia" and opts.type == "photo":
                results.extend(_search_wikimedia(opts.query, opts.limit))
            elif src == "pexels" and pexels_key and opts.type == "photo":
                results.extend(_search_pexels(opts.query, opts.limit, pexels_key))
            elif src == "pixabay" and pixabay_key and opts.type == "photo":
                results.extend(_search_pixabay(opts.query, opts.limit, pixabay_key))
            elif src == "ytdlp" and opts.type == "video":
                results.extend(_search_ytdlp(opts.query, opts.limit))
        except Exception as e:
            _log_step(f"Error during {src} search: {e}")

    # Trim to limit overall
    results = results[: opts.limit]
    json.dump(results, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.flush()

def _load_stock_keys() -> tuple:
    """Baca BYOK stok visual dari ~/.cache/media_keys.json (tanpa mencetak key)."""
    key_path = Path(os.getenv("HOME", "~")) / ".cache" / "media_keys.json"
    pexels_key = pixabay_key = None
    if key_path.exists():
        try:
            keys = json.load(open(key_path))
            pexels_key = keys.get("pexelsKey")
            pixabay_key = keys.get("pixabayKey")
        except Exception:
            pass
    return pexels_key, pixabay_key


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
        if media_type == "video":
            sources = ["pexels", "pixabay", "ytdlp"]
        elif media_type == "photo":
            sources = ["pexels", "pixabay", "wikimedia"]
        else:
            sources = []
    else:
        sources = [source]

    results = []
    for src in sources:
        try:
            if src == "wikimedia" and media_type == "photo":
                results.extend(_search_wikimedia(q, limit))
            elif src == "pexels" and pexels_key and media_type == "photo":
                results.extend(_search_pexels(q, limit, pexels_key))
            elif src == "pixabay" and pixabay_key and media_type == "photo":
                results.extend(_search_pixabay(q, limit, pixabay_key))
            elif src == "pexels" and pexels_key and media_type == "video":
                results.extend(_search_pexels_videos(q, limit, pexels_key, orientation))
            elif src == "pixabay" and pixabay_key and media_type == "video":
                results.extend(_search_pixabay_videos(q, limit, pixabay_key, orientation))
            elif src == "ytdlp" and media_type == "video":
                results.extend(_search_ytdlp(q, limit))
        except Exception as exc:
            _log_step(f"Pencarian {src} gagal: {exc}")
        if len(results) >= limit:
            break
    return results[:limit]


# ---------------------------------------------------------------------------
# Media Auto-QA ("Mata" Agent)
# ---------------------------------------------------------------------------

def run_qa(file_path: str, expected_ratio: str = None) -> dict:
    _log_step("Memeriksa kualitas media (QA)...")
    p = Path(file_path)
    if not p.exists():
        return {
            "ok": False,
            "passed": False,
            "width": 0,
            "height": 0,
            "durationSec": 0,
            "orientation": "unknown",
            "codec": "",
            "hasAudio": False,
            "issues": [f"File tidak ditemukan: {file_path}"],
            "qaFrames": []
        }

    ffprobe = _get_ffprobe_bin()
    ffmpeg = _get_ffmpeg_bin()

    width = 0
    height = 0
    duration_sec = 0.0
    codec = ""
    has_audio = False
    issues = []

    # 1. Probe video stream
    try:
        cmd_v = [
            ffprobe, "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height,codec_name,duration",
            "-of", "json",
            str(p)
        ]
        res_v = subprocess.run(cmd_v, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=10)
        if res_v.returncode == 0 and res_v.stdout:
            data_v = json.loads(res_v.stdout)
            streams = data_v.get("streams", [])
            if streams:
                st = streams[0]
                width = int(st.get("width", 0))
                height = int(st.get("height", 0))
                codec = st.get("codec_name", "")
                if st.get("duration"):
                    try:
                        duration_sec = float(st.get("duration"))
                    except Exception:
                        pass
    except Exception as e:
        _log_step(f"Warning saat ffprobe video: {e}")

    # 2. Probe format (duration & bitrate)
    try:
        cmd_f = [
            ffprobe, "-v", "error",
            "-show_entries", "format=duration,bit_rate",
            "-of", "json",
            str(p)
        ]
        res_f = subprocess.run(cmd_f, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=10)
        if res_f.returncode == 0 and res_f.stdout:
            data_f = json.loads(res_f.stdout)
            fmt = data_f.get("format", {})
            if duration_sec <= 0 and fmt.get("duration"):
                try:
                    duration_sec = float(fmt.get("duration"))
                except Exception:
                    pass
    except Exception as e:
        _log_step(f"Warning saat ffprobe format: {e}")

    # 3. Probe audio stream
    try:
        cmd_a = [
            ffprobe, "-v", "error",
            "-select_streams", "a:0",
            "-show_entries", "stream=codec_name",
            "-of", "json",
            str(p)
        ]
        res_a = subprocess.run(cmd_a, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=10)
        if res_a.returncode == 0 and res_a.stdout:
            data_a = json.loads(res_a.stdout)
            if data_a.get("streams"):
                has_audio = True
                if not codec:
                    codec = data_a["streams"][0].get("codec_name", "")
    except Exception as e:
        _log_step(f"Warning saat ffprobe audio: {e}")

    # 4. Orientation determination
    if height > width and width > 0:
        orientation = "vertical"
    elif width > height and height > 0:
        orientation = "horizontal"
    elif width == height and width > 0:
        orientation = "square"
    else:
        orientation = "unknown"

    # 5. Quality & spec evaluation
    if width == 0 and height == 0 and duration_sec <= 0:
        issues.append("File rusak atau tidak dapat dibaca oleh ffprobe")
    elif width > 0 and height > 0 and min(width, height) < 480:
        issues.append(f"Resolusi terlalu rendah: {width}x{height} (minimal 480p)")

    is_media_with_time = duration_sec > 0 or p.suffix.lower() in [".mp4", ".mov", ".mkv", ".webm", ".mp3", ".wav", ".aac", ".m4a"]
    if is_media_with_time and 0 < duration_sec < 1.0:
        issues.append(f"Durasi terlalu pendek: {duration_sec:.1f} detik (kurang dari 1 detik)")

    if expected_ratio:
        exp = expected_ratio.strip()
        if exp == "9:16" and orientation == "horizontal":
            issues.append("Orientasi horizontal bertolak belakang dengan expected ratio 9:16")
        elif exp == "16:9" and orientation == "vertical":
            issues.append("Orientasi vertical bertolak belakang dengan expected ratio 16:9")

    # Audio-only downloads must contain a decodable audio stream.
    if p.suffix.lower() in {".mp3", ".wav", ".aac", ".m4a", ".ogg", ".flac"} and not has_audio:
        issues.append("Stream audio tidak ditemukan atau tidak dapat diverifikasi")

    # 6. Extract 3 keyframes
    qa_frames = []
    qa_dir = Path(os.getenv("HOME", "~")) / ".cache" / "qa_frames"
    try:
        qa_dir.mkdir(parents=True, exist_ok=True)
        stem = re.sub(r"[^a-zA-Z0-9_-]", "_", p.stem)
        if width > 0 and height > 0:
            if duration_sec >= 1.0:
                points = [0.10 * duration_sec, 0.50 * duration_sec, 0.85 * duration_sec]
                for idx, t_sec in enumerate(points, start=1):
                    frame_dest = qa_dir / f"{stem}_kf{idx}.png"
                    cmd_kf = [
                        ffmpeg, "-y",
                        "-ss", f"{t_sec:.2f}",
                        "-i", str(p),
                        "-vframes", "1",
                        "-vf", "scale='min(480,iw)':-1",
                        str(frame_dest)
                    ]
                    subprocess.run(cmd_kf, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
                    if frame_dest.exists() and frame_dest.stat().st_size > 0:
                        qa_frames.append(str(frame_dest))
            else:
                frame_dest = qa_dir / f"{stem}_kf1.png"
                cmd_kf = [
                    ffmpeg, "-y",
                    "-i", str(p),
                    "-vframes", "1",
                    "-vf", "scale='min(480,iw)':-1",
                    str(frame_dest)
                ]
                subprocess.run(cmd_kf, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
                if frame_dest.exists() and frame_dest.stat().st_size > 0:
                    qa_frames.append(str(frame_dest))
    except Exception as e:
        _log_step(f"Warning saat ekstraksi QA keyframe: {e}")

    passed = (len(issues) == 0)
    result = {
        "ok": True,
        "passed": passed,
        "width": width,
        "height": height,
        "durationSec": round(duration_sec, 2),
        "orientation": orientation,
        "codec": codec,
        "hasAudio": has_audio,
        "issues": issues,
        "qaFrames": qa_frames
    }
    return result

def qa(args):
    parser = argparse.ArgumentParser(prog="media_fetcher.py qa")
    parser.add_argument("--file", required=True)
    parser.add_argument("--expected-ratio", default=None, choices=["9:16", "16:9"])
    opts = parser.parse_args(args)
    res = run_qa(opts.file, opts.expected_ratio)
    json.dump(res, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    sys.stdout.flush()

# ---------------------------------------------------------------------------
# Download implementation
# ---------------------------------------------------------------------------

def _validate_public_https_url(raw_url: str):
    parsed = urllib.parse.urlsplit(str(raw_url or "").strip())
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("URL media harus HTTPS dan memiliki hostname valid")
    if parsed.username or parsed.password:
        raise ValueError("URL dengan kredensial tertanam tidak diizinkan")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Port URL tidak valid") from exc
    if port not in (None, 443):
        raise ValueError("Hanya port HTTPS standar yang diizinkan")

    host = parsed.hostname.rstrip(".").lower()
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal", ".test", ".invalid")):
        raise ValueError("Host lokal/internal tidak diizinkan")
    try:
        addresses = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, port or 443, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise ValueError(f"Host unduhan tidak dapat di-resolve: {host}") from exc
        addresses = []
        for info in infos:
            try:
                addresses.append(ipaddress.ip_address(info[4][0].split("%", 1)[0]))
            except (ValueError, IndexError, TypeError):
                continue
    if not addresses or any(not address.is_global for address in addresses):
        raise ValueError("Unduhan ke alamat IP non-publik tidak diizinkan")
    return parsed


def _path_is_within(root: Path, target: Path) -> bool:
    root_real = Path(os.path.realpath(root))
    target_real = Path(os.path.realpath(target))
    try:
        return os.path.commonpath((str(root_real), str(target_real))) == str(root_real)
    except ValueError:
        return False


def download(args):
    def emit_error(message: str, file_path: Optional[str] = None):
        payload = {"status": "error", "error": message}
        if file_path:
            payload["file"] = file_path
        json.dump(payload, sys.stdout, ensure_ascii=False)
        sys.stdout.write("\n")
        return None

    parser = argparse.ArgumentParser(prog="media_fetcher.py download")
    parser.add_argument("--url", required=True)
    parser.add_argument("--filename")
    parser.add_argument("--project")
    parser.add_argument("--audio-only", action="store_true")
    parser.add_argument("--start")
    parser.add_argument("--end")
    opts = parser.parse_args(args)

    cache_bin = _ensure_cache_bin()
    ytdlp = cache_bin / "yt-dlp"
    try:
        installed_ytdlp_sha256 = _sha256_file(ytdlp) if ytdlp.is_file() else ""
    except OSError:
        installed_ytdlp_sha256 = ""
    if installed_ytdlp_sha256 != YTDLP_SHA256:
        _log_step("yt-dlp is missing or does not match the pinned release – verifying installation")
        update_ytdlp()

    try:
        parsed_url = _validate_public_https_url(opts.url)
    except ValueError as exc:
        return emit_error(str(exc))

    if opts.filename:
        safe_filename = Path(opts.filename).name
        if (
            safe_filename != opts.filename
            or safe_filename in {"", ".", ".."}
            or not re.fullmatch(r"[A-Za-z0-9._ -]{1,120}", safe_filename)
        ):
            return {"ok": False, "error": "Nama file output tidak valid"}
        out_template = safe_filename
    else:
        out_template = "%(title)s.%(ext)s"

    # Destination directory
    root_dir = Path(get_root_dir()).resolve()
    library_root = (root_dir / "library").resolve()
    lib_media_dir = library_root / "media"
    lib_media_dir.mkdir(parents=True, exist_ok=True)
    if not _path_is_within(root_dir, library_root) or not _path_is_within(library_root, lib_media_dir):
        return emit_error("Folder media library keluar dari batas penyimpanan ContentStudio")
    try:
        free_gb = shutil.disk_usage(lib_media_dir).free / (1024 ** 3)
    except OSError as exc:
        return emit_error(f"Tidak dapat memeriksa ruang penyimpanan: {exc}")
    if free_gb < 1.0:
        return emit_error(f"Ruang kosong kurang dari 1 GB (tersedia {free_gb:.2f} GB)")
    before_files = set(lib_media_dir.iterdir()) if lib_media_dir.exists() else set()

    cmd = [str(ytdlp), opts.url, "--no-playlist", "--socket-timeout", "30",
           "--retries", "3", "--fragment-retries", "3", "--no-overwrites",
           "--max-filesize", "512M", "--max-downloads", "1",
           "-o", str(lib_media_dir / out_template),
           "--no-write-thumbnail", "--no-write-subs", "--no-write-auto-subs",
           "--no-write-description", "--no-write-info-json"]
    if opts.audio_only:
        cmd.extend(["-x", "--audio-format", "mp3"])
    if opts.start and opts.end:
        cmd.extend(["--download-sections", f"*{opts.start}-{opts.end}"])
    ffmpeg_dir = str(cache_bin)
    cmd.append(f"--ffmpeg-location={ffmpeg_dir}")
    safe_url = urllib.parse.urlunsplit(
        (parsed_url.scheme, parsed_url.netloc, parsed_url.path, "", "")
    )
    _log_step(f"Running yt-dlp download for {safe_url}")
    try:
        timeout_seconds = max(60, min(int(os.getenv("CONTENTSTUDIO_MEDIA_DOWNLOAD_TIMEOUT", "1800")), 7200))
    except (TypeError, ValueError):
        timeout_seconds = 1800
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"Media download timed out after {timeout_seconds} seconds") from None
    if proc.returncode != 0:
        raise RuntimeError(f"yt-dlp download failed (exit {proc.returncode})")

    after_files = set(lib_media_dir.iterdir()) if lib_media_dir.exists() else set()
    media_exts = {".mp4", ".mkv", ".mov", ".webm", ".m4v", ".mp3", ".wav", ".aac", ".m4a", ".ogg", ".flac"}
    new_files = [
        item for item in (after_files - before_files)
        if item.is_file() and item.suffix.lower() in media_exts and not item.name.endswith(".part")
    ]
    downloaded_file = max(new_files, key=lambda item: item.stat().st_mtime) if new_files else None
    if downloaded_file is None:
        json.dump({"status": "error", "error": "yt-dlp selesai tanpa menghasilkan file media"}, sys.stdout)
        sys.stdout.write("\n")
        return

    # If a project was supplied, copy to appropriate workspace folder
    project_saved_path = None
    if opts.project and downloaded_file:
        try:
            ws_dir = Path(resolve_workspace_dir(opts.project)).resolve()
            from engine.runtime import get_workspaces_dir
            workspaces_root = Path(get_workspaces_dir()).resolve()
        except Exception as exc:
            return emit_error(f"Workspace tidak valid: {exc}", str(downloaded_file))
        if not _path_is_within(workspaces_root, ws_dir) or not ws_dir.is_dir():
            return emit_error("Workspace tujuan tidak ditemukan atau berada di luar direktori workspace.", str(downloaded_file))
        target_dir = ws_dir / ("audio" if (opts.audio_only or downloaded_file.suffix.lower() in [".mp3", ".wav", ".aac"]) else "assets")
        target_dir.mkdir(parents=True, exist_ok=True)
        target_real = target_dir.resolve()
        if not _path_is_within(ws_dir, target_real):
            return emit_error("Folder aset proyek keluar dari batas workspace", str(downloaded_file))
        stem, suffix = downloaded_file.stem, downloaded_file.suffix
        dest = target_real / downloaded_file.name
        index = 1
        while dest.exists():
            dest = target_real / f"{stem}_{index}{suffix}"
            index += 1
        if not _path_is_within(ws_dir, dest):
            return emit_error("Path tujuan unduhan keluar dari batas workspace", str(downloaded_file))
        shutil.copy2(downloaded_file, dest)
        project_saved_path = str(dest)
        _log_step(f"Copied media into project '{opts.project}' -> {dest.name}")

    _log_step("Download completed")

    # Run Auto-QA
    target_check = project_saved_path if project_saved_path else str(downloaded_file)
    qa_res = run_qa(target_check)
    if not qa_res.get("passed", False):
        if project_saved_path and os.path.isfile(project_saved_path):
            os.remove(project_saved_path)
        json.dump({
            "status": "error",
            "error": "Media gagal melewati QA",
            "file": str(downloaded_file),
            "qa": qa_res,
        }, sys.stdout, ensure_ascii=False)
        sys.stdout.write("\n")
        return

    res_out = {
        "status": "ok",
        "file": str(downloaded_file),
        "projectFile": project_saved_path,
        "project": opts.project,
        "qa": qa_res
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
