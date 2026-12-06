#!/usr/bin/env python3
"""
ContentStudio Autonomous Media Engine (engine/media_fetcher.py)

Features:
  * `update-ytdlp` – report the runtime-managed yt-dlp Python package and FFmpeg/FFprobe availability.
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
import importlib
import subprocess
import shutil
import argparse
import urllib.request
import urllib.error
import urllib.parse
from engine.net import open_request, validate_public_url
from engine.egress import get_ytdlp_proxy_url, redact_egress_secret
import time
import re
from pathlib import Path

from engine.runtime import get_root_dir, get_workspace_dir as resolve_workspace_dir

try:
    import yt_dlp
    HAS_YT_DLP = True
except ImportError:
    yt_dlp = None
    HAS_YT_DLP = False

def _get_ffmpeg_bin() -> str:
    located = shutil.which("ffmpeg")
    if located:
        return located
    prefix = os.environ.get("PREFIX", "").strip()
    if prefix:
        candidate = Path(prefix) / "bin" / "ffmpeg"
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    system_candidate = Path("/system/bin/ffmpeg")
    if system_candidate.is_file() and os.access(system_candidate, os.X_OK):
        return str(system_candidate)
    return "ffmpeg"


def _get_ffprobe_bin() -> str:
    located = shutil.which("ffprobe")
    if located:
        return located
    prefix = os.environ.get("PREFIX", "").strip()
    if prefix:
        candidate = Path(prefix) / "bin" / "ffprobe"
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    system_candidate = Path("/system/bin/ffprobe")
    if system_candidate.is_file() and os.access(system_candidate, os.X_OK):
        return str(system_candidate)
    return "ffprobe"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _log_step(message: str) -> None:
    sys.stderr.write(f"[STEP] {message}\n")
    sys.stderr.flush()

# ---------------------------------------------------------------------------
# yt-dlp package status
# ---------------------------------------------------------------------------

def update_ytdlp() -> None:
    """Update only the pinned Python package through the authenticated local proxy."""
    global yt_dlp, HAS_YT_DLP
    target_version = "2026.12.06"
    try:
        current_version = getattr(getattr(yt_dlp, "version", None), "__version__", "") if HAS_YT_DLP else ""
        if current_version != target_version:
            proxy_url = get_ytdlp_proxy_url()
            child_env = os.environ.copy()
            child_env.update({
                "HTTP_PROXY": proxy_url,
                "HTTPS_PROXY": proxy_url,
                "http_proxy": proxy_url,
                "https_proxy": proxy_url,
                "NO_PROXY": "127.0.0.1,localhost",
                "no_proxy": "127.0.0.1,localhost",
            })
            completed = subprocess.run(
                [
                    sys.executable, "-m", "pip", "install",
                    "--upgrade", "--no-cache-dir", "--disable-pip-version-check",
                    "--no-input", "yt-dlp==" + target_version,
                ],
                env=child_env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=180,
                check=False,
            )
            if completed.returncode != 0:
                raise RuntimeError(redact_egress_secret(completed.stdout or "pip install failed")[-300:])
            importlib.invalidate_caches()
            yt_dlp = importlib.import_module("yt_dlp")
            importlib.reload(yt_dlp)
            HAS_YT_DLP = True

        version_module = importlib.import_module("yt_dlp.version")
        current_version = getattr(version_module, "__version__", "")
        if current_version != target_version:
            raise RuntimeError("Versi yt-dlp tidak sesuai pin runtime: " + str(current_version))
        _log_step("yt-dlp Python package terverifikasi (versi " + current_version + ").")
        _log_step("FFmpeg: " + str(_get_ffmpeg_bin()) + " | FFprobe: " + str(_get_ffprobe_bin()))
    except Exception as exc:
        raise RuntimeError("Pembaruan yt-dlp gagal: " + redact_egress_secret(exc)[:240]) from None


# ---------------------------------------------------------------------------
# Search implementations
# ---------------------------------------------------------------------------

def _search_wikimedia(query: str, limit: int):
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": query,
        "gsrlimit": limit,
        "prop": "imageinfo",
        "iiprop": "url|size|metadata",
        "iiurlwidth": 400,
    }
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    _log_step(f"Wikimedia search: {query}")
    with open_request(url, timeout=15) as resp:
        data = json.load(resp)
    results = []
    for page in data.get("query", {}).get("pages", {}).values():
        img = page.get("imageinfo", [{}])[0]
        results.append({
            "id": str(page.get("pageid")),
            "provider": "wikimedia",
            "type": "photo",
            "title": page.get("title", ""),
            "thumbnailUrl": img.get("thumburl", ""),
            "downloadUrl": img.get("url", ""),
            "width": img.get("width", 0),
            "height": img.get("height", 0),
            "durationSec": 0,
            "author": "",
        })
    return results[:limit]

def _search_pexels(query: str, limit: int, key: str):
    url = f"https://api.pexels.com/v1/search?query={urllib.parse.quote(query)}&per_page={limit}"
    req = urllib.request.Request(url, headers={"Authorization": key})
    _log_step("Pexels search")
    with open_request(req, timeout=15) as resp:
        data = json.load(resp)
    results = []
    for photo in data.get("photos", []):
        results.append({
            "id": str(photo.get("id")),
            "provider": "pexels",
            "type": "photo",
            "title": photo.get("url", ""),
            "thumbnailUrl": photo.get("src", {}).get("medium", ""),
            "downloadUrl": photo.get("src", {}).get("original", ""),
            "width": photo.get("width", 0),
            "height": photo.get("height", 0),
            "durationSec": 0,
            "author": photo.get("photographer", ""),
        })
    return results[:limit]

def _search_pixabay(query: str, limit: int, key: str):
    params = {"key": key, "q": query, "per_page": limit, "image_type": "photo"}
    url = "https://pixabay.com/api/?" + urllib.parse.urlencode(params)
    _log_step("Pixabay search")
    try:
        with open_request(url, timeout=15) as resp:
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
            "thumbnailUrl": hit.get("previewURL", ""),
            "downloadUrl": hit.get("largeImageURL", ""),
            "width": hit.get("imageWidth", 0),
            "height": hit.get("imageHeight", 0),
            "durationSec": 0,
            "author": hit.get("user", ""),
        })
    return results[:limit]

def _search_ytdlp(query: str, limit: int):
    """Search YouTube through yt-dlp's authenticated public-egress proxy."""
    if not HAS_YT_DLP:
        raise RuntimeError("Pustaka yt-dlp belum terpasang pada runtime.")
    search_term = f"ytsearch{max(1, int(limit))}:{query}"
    options = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": False,
        "skip_download": True,
        "socket_timeout": 30,
        "proxy": get_ytdlp_proxy_url(),
        "enable_file_urls": False,
    }
    _log_step("yt-dlp search via authenticated egress proxy")
    try:
        with yt_dlp.YoutubeDL(options) as downloader:
            info = downloader.extract_info(search_term, download=False)
    except Exception as exc:
        raise RuntimeError("yt-dlp search failed: " + redact_egress_secret(exc)[:240]) from None

    results = []
    for entry in (info or {}).get("entries") or []:
        if not entry:
            continue
        video_id = str(entry.get("id") or "")
        results.append({
            "id": video_id,
            "provider": "yt-dlp",
            "type": "video",
            "title": str(entry.get("title") or ""),
            "thumbnailUrl": str(entry.get("thumbnail") or ""),
            "downloadUrl": str(entry.get("webpage_url") or (
                "https://www.youtube.com/watch?v=" + video_id if video_id else ""
            )),
            "width": int(entry.get("width") or 0),
            "height": int(entry.get("height") or 0),
            "durationSec": entry.get("duration") or 0,
            "author": str(entry.get("uploader") or ""),
        })
    return results[:max(1, int(limit))]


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
        sources = ["ytdlp", "wikimedia", "pexels", "pixabay"]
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
            elif src == "ytdlp" and media_type == "video":
                results.extend(_search_ytdlp(q, limit))
        except Exception as exc:
            _log_step(f"Pencarian {src} gagal: {exc}")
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

def _parse_time_seconds(value: str) -> float:
    parts = [float(part) for part in str(value).strip().split(":")]
    if not parts or len(parts) > 3 or any(part < 0 for part in parts):
        raise ValueError("Format waktu tidak valid.")
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    return parts[0] * 3600 + parts[1] * 60 + parts[2]


def download(args):
    parser = argparse.ArgumentParser(prog="media_fetcher.py download")
    parser.add_argument("--url", required=True)
    parser.add_argument("--filename")
    parser.add_argument("--project")
    parser.add_argument("--audio-only", action="store_true")
    parser.add_argument("--start")
    parser.add_argument("--end")
    opts = parser.parse_args(args)

    if not HAS_YT_DLP:
        return {"ok": False, "error": "Pustaka yt-dlp belum terpasang pada runtime."}

    parsed_url = urllib.parse.urlsplit(opts.url)
    if parsed_url.scheme != "https" or not parsed_url.hostname or parsed_url.username or parsed_url.password:
        return {"ok": False, "error": "URL media harus HTTPS dan tidak boleh memuat kredensial"}
    try:
        opts.url = validate_public_url(opts.url, allowed_schemes=("https",))
        proxy_url = get_ytdlp_proxy_url()
    except Exception as exc:
        return {"ok": False, "error": "URL/proxy media ditolak: " + redact_egress_secret(exc)[:160]}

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

    lib_media_dir = Path(get_root_dir()) / "library" / "media"
    lib_media_dir.mkdir(parents=True, exist_ok=True)
    before_files = set(lib_media_dir.iterdir())

    ffmpeg_path = _get_ffmpeg_bin()
    ydl_options = {
        "outtmpl": str(lib_media_dir / out_template),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 30,
        "proxy": proxy_url,
        "enable_file_urls": False,
        "ffmpeg_location": ffmpeg_path,
        "writethumbnail": False,
        "writesubtitles": False,
        "writeautomaticsub": False,
        "writedescription": False,
        "writeinfojson": False,
    }

    if opts.audio_only:
        ydl_options["format"] = "bestaudio/best"
        ydl_options["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }]

    if opts.start or opts.end:
        if not opts.start or not opts.end:
            return {"ok": False, "error": "Rentang unduh harus memiliki start dan end."}
        try:
            start_seconds = _parse_time_seconds(opts.start)
            end_seconds = _parse_time_seconds(opts.end)
            if end_seconds <= start_seconds:
                raise ValueError("Waktu akhir harus lebih besar dari waktu awal.")
            from yt_dlp.utils import download_range_func
            ydl_options["download_ranges"] = download_range_func(
                None, [(start_seconds, end_seconds)]
            )
            ydl_options["force_keyframes_at_cuts"] = True
        except Exception as exc:
            return {"ok": False, "error": "Rentang unduh tidak valid: " + str(exc)[:160]}

    safe_url = urllib.parse.urlunsplit(
        (parsed_url.scheme, parsed_url.netloc, parsed_url.path, "", "")
    )
    _log_step("Running authenticated yt-dlp download for " + safe_url)
    try:
        with yt_dlp.YoutubeDL(ydl_options) as downloader:
            downloader.download([opts.url])
    except Exception as exc:
        raise RuntimeError(
            "yt-dlp download failed: " + redact_egress_secret(exc)[:240]
        ) from None

    after_files = set(lib_media_dir.iterdir())
    media_exts = {".mp4", ".mkv", ".mov", ".webm", ".m4v", ".mp3", ".wav", ".aac", ".m4a", ".ogg", ".flac"}
    new_files = [
        item for item in (after_files - before_files)
        if item.is_file() and item.suffix.lower() in media_exts and not item.name.endswith(".part")
    ]
    downloaded_file = max(new_files, key=lambda item: item.stat().st_mtime) if new_files else None
    if downloaded_file is None:
        return {"ok": False, "error": "yt-dlp selesai tanpa menghasilkan file media"}

    project_saved_path = None
    if opts.project and downloaded_file:
        ws_dir = Path(resolve_workspace_dir(opts.project))
        if ws_dir.is_dir():
            assets_dir = ws_dir / "assets"
            audio_dir = ws_dir / "audio"
            assets_dir.mkdir(parents=True, exist_ok=True)
            audio_dir.mkdir(parents=True, exist_ok=True)
            dest = audio_dir / downloaded_file.name if (
                opts.audio_only or downloaded_file.suffix.lower() in [".mp3", ".wav", ".aac"]
            ) else assets_dir / downloaded_file.name
            shutil.copy2(downloaded_file, dest)
            project_saved_path = str(dest)
            _log_step("Copied media into project '" + opts.project + "' -> " + dest.name)

    _log_step("Download completed")
    target_check = project_saved_path if project_saved_path else str(downloaded_file)
    qa_res = run_qa(target_check)
    if not qa_res.get("passed", False):
        if project_saved_path and os.path.isfile(project_saved_path):
            os.remove(project_saved_path)
        return {
            "ok": False,
            "status": "error",
            "error": "Media gagal melewati QA",
            "file": str(downloaded_file),
            "qa": qa_res,
        }

    return {
        "ok": True,
        "status": "ok",
        "file": str(downloaded_file),
        "projectFile": project_saved_path,
        "project": opts.project,
        "qa": qa_res,
    }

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
        try:
            result = download(sys.argv[2:])
        except Exception as exc:
            result = {"ok": False, "error": redact_egress_secret(exc)[:300]}
        json.dump(result, sys.stdout, indent=2, ensure_ascii=False)
        sys.stdout.write("\\n")
        sys.stdout.flush()
        sys.exit(0 if result.get("ok") else 1)
    elif cmd == "qa":
        qa(sys.argv[2:])
    elif cmd == "resolve-assets":
        resolve_assets_cmd(sys.argv[2:])
    else:
        sys.stderr.write(f"Unknown command: {cmd}\n")
        sys.exit(2)

if __name__ == "__main__":
    main()
