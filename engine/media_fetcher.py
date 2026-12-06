#!/usr/bin/env python3
"""
ContentStudio Autonomous Media Engine (engine/media_fetcher.py)

Features:
  * `update-ytdlp` – explicitly download yt-dlp into ContentStudio's private cache,
    verify the release SHA-256 checksum, and replace the binary atomically.
  * `search` – multi-source stock video/photo search (YouTube, Wikimedia, Pexels, Pixabay).
  * `download` – download only supported HTTPS media hosts, validate workspace paths,
    and verify the resulting media with FFprobe before reporting success.

Progress and diagnostics print to *stderr* with a `[STEP] …` prefix; machine-readable
results are emitted as JSON on *stdout*.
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
import urllib.request
import urllib.parse
import time
import re
import ipaddress
import socket
import hashlib
import hmac
from pathlib import Path

def _get_ffmpeg_bin() -> str:
    which = shutil.which("ffmpeg")
    return which or "ffmpeg"

def _get_ffprobe_bin() -> str:
    which = shutil.which("ffprobe")
    return which or "ffprobe"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _log_step(message: str) -> None:
    sys.stderr.write(f"[STEP] {message}\n")
    sys.stderr.flush()

def _ensure_cache_bin() -> Path:
    content_root = Path(os.getenv("CONTENTSTUDIO_ROOT", "")).expanduser()
    base = content_root if str(content_root) not in ("", ".") else Path(os.getenv("HOME", "~")).expanduser()
    root = base.resolve()
    cache_dir = root / ".cache" / "bin"
    cache_dir.mkdir(parents=True, exist_ok=True)
    resolved = cache_dir.resolve()
    if os.path.commonpath([str(root), str(resolved)]) != str(root):
        raise RuntimeError("Direktori cache yt-dlp berada di luar root ContentStudio.")
    return resolved

def _download_file(url: str, dest: Path, timeout: int = 30) -> None:
    _log_step(f"Downloading {url} → {dest}")
    with urllib.request.urlopen(url, timeout=timeout) as resp, open(dest, "wb") as out:
        shutil.copyfileobj(resp, out)
    _log_step(f"Saved {dest.name} ({dest.stat().st_size} bytes)")

# ---------------------------------------------------------------------------
# yt‑dlp setup
# ---------------------------------------------------------------------------

def update_ytdlp() -> None:
    cache_bin = _ensure_cache_bin()
    ytdlp_path = cache_bin / "yt-dlp"
    temp_path = cache_bin / f"yt-dlp.part.{os.getpid()}"
    url = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp"
    try:
        if temp_path.exists():
            temp_path.unlink()
        checksum_url = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/SHA2-256SUMS"
        request = urllib.request.Request(checksum_url, headers={"User-Agent": "ContentStudio/1.0"})
        with urllib.request.urlopen(request, timeout=30) as response:
            checksum_text = response.read(1024 * 1024).decode("utf-8", errors="strict")
        expected = None
        for line in checksum_text.splitlines():
            fields = line.strip().split()
            if len(fields) >= 2 and fields[-1].lstrip("*") == "yt-dlp":
                expected = fields[0].lower()
                break
        if not expected or not re.fullmatch(r"[a-f0-9]{64}", expected):
            raise RuntimeError("Checksum SHA2-256 untuk yt-dlp tidak ditemukan.")
        _download_file(url, temp_path, timeout=60)
        actual = hashlib.sha256(temp_path.read_bytes()).hexdigest().lower()
        if not hmac.compare_digest(actual, expected):
            raise RuntimeError("Checksum yt-dlp tidak cocok; file ditolak.")
        temp_path.chmod(0o755)
        check = subprocess.run(
            [str(temp_path), "--version"],
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )
        version = (check.stdout or "").strip()
        if not version:
            raise RuntimeError("yt-dlp tidak mengembalikan nomor versi.")
        os.replace(temp_path, ytdlp_path)
    except Exception:
        try:
            temp_path.unlink(missing_ok=True)
        except Exception:
            pass
        raise

    _log_step(f"yt-dlp {version} berhasil dipasang secara atomik")
    _log_step("FFmpeg/FFprobe disediakan oleh runtime ContentStudio")
    json.dump({"status": "ok", "version": version}, sys.stdout, ensure_ascii=False)
    sys.stdout.write("\n")
    sys.stdout.flush()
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
    with urllib.request.urlopen(url, timeout=15) as resp:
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
    with urllib.request.urlopen(req, timeout=15) as resp:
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
    with urllib.request.urlopen(url, timeout=15) as resp:
        data = json.load(resp)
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

def _search_pexels_videos(query: str, limit: int, key: str):
    url = f"https://api.pexels.com/videos/search?query={urllib.parse.quote(query)}&per_page={limit}"
    req = urllib.request.Request(url, headers={"Authorization": key})
    _log_step("Pexels video search")
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.load(resp)
    results = []
    for video in data.get("videos", []):
        files = [item for item in video.get("video_files", []) if item.get("link") and item.get("file_type") == "video/mp4"]
        if not files:
            continue
        best = max(files, key=lambda item: int(item.get("width", 0)) * int(item.get("height", 0)))
        results.append({
            "id": str(video.get("id")),
            "provider": "pexels",
            "type": "video",
            "title": f"Pexels video {video.get('id')}",
            "thumbnailUrl": video.get("image", ""),
            "downloadUrl": best.get("link", ""),
            "width": best.get("width", 0),
            "height": best.get("height", 0),
            "durationSec": video.get("duration", 0),
            "author": (video.get("user") or {}).get("name", ""),
        })
    return results[:limit]


def _search_pixabay_videos(query: str, limit: int, key: str):
    params = {"key": key, "q": query, "per_page": limit, "safesearch": "true"}
    url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(params)
    _log_step("Pixabay video search")
    with urllib.request.urlopen(url, timeout=20) as resp:
        data = json.load(resp)
    results = []
    for video in data.get("hits", []):
        files = video.get("videos") or {}
        choices = [files.get(name) for name in ("large", "medium", "small")]
        choices = [item for item in choices if isinstance(item, dict) and item.get("url")]
        if not choices:
            continue
        best = max(choices, key=lambda item: int(item.get("width", 0)) * int(item.get("height", 0)))
        results.append({
            "id": str(video.get("id")),
            "provider": "pixabay",
            "type": "video",
            "title": video.get("tags", ""),
            "thumbnailUrl": "",
            "downloadUrl": best.get("url", ""),
            "width": best.get("width", 0),
            "height": best.get("height", 0),
            "durationSec": video.get("duration", 0),
            "author": video.get("user", ""),
        })
    return results[:limit]

def _search_ytdlp(query: str, limit: int):
    cache_bin = _ensure_cache_bin()
    ytdlp = cache_bin / "yt-dlp"
    if not ytdlp.exists():
        raise RuntimeError("yt-dlp belum terpasang. Jalankan Update yt-dlp secara manual terlebih dahulu.")
    cmd = [
        str(ytdlp),
        f"ytsearch{limit}:{query}",
        "--dump-json",
        "--skip-download",
        "--no-warnings",
        "--no-playlist",
        "--ignore-errors",
    ]
    _log_step("Menjalankan pencarian video YouTube melalui yt-dlp")
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45, check=False)
    if proc.returncode != 0 and not proc.stdout.strip():
        raise RuntimeError((proc.stderr or "yt-dlp search gagal").strip()[-1000:])
    results = []
    for line in proc.stdout.splitlines():
        try:
            entry = json.loads(line)
            video_id = str(entry.get("id") or "")
            if not video_id:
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
            })
        except Exception:
            continue
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or "Sebagian pencarian yt-dlp gagal").strip()[-1000:])
    return results

def search(args):
    parser = argparse.ArgumentParser(prog="media_fetcher.py search")
    parser.add_argument("--query", required=True)
    parser.add_argument("--source", default="auto", choices=["auto", "ytdlp", "wikimedia", "pexels", "pixabay"])
    parser.add_argument("--type", default="photo", choices=["video", "photo", "audio"])
    parser.add_argument("--orientation", default="all", choices=["portrait", "landscape", "all"])
    parser.add_argument("--limit", type=int, default=8)
    opts = parser.parse_args(args)

    query = opts.query.strip()
    if not query or len(query) > 200:
        raise ValueError("Query harus berisi 1-200 karakter.")
    limit = max(1, min(20, int(opts.limit or 8)))

    content_root = Path(os.getenv("CONTENTSTUDIO_ROOT", "")).expanduser()
    key_path = content_root / ".cache" / "media_keys.json" if str(content_root) not in ("", ".") else Path(os.getenv("HOME", "~")) / ".cache" / "media_keys.json"
    if not key_path.exists():
        key_path = Path(os.getenv("HOME", "~")) / ".cache" / "media_keys.json"
    pexels_key = pixabay_key = None
    warnings = []
    errors = []
    if key_path.exists():
        try:
            with key_path.open("r", encoding="utf-8") as key_file:
                keys = json.load(key_file)
            pexels_key = keys.get("pexelsKey")
            pixabay_key = keys.get("pixabayKey")
        except Exception as exc:
            warnings.append(f"Konfigurasi media key tidak dapat dibaca: {exc}")

    if opts.source == "auto":
        sources = ["ytdlp", "pexels", "pixabay"] if opts.type == "video" else (["wikimedia", "pexels", "pixabay"] if opts.type == "photo" else [])
    else:
        sources = [opts.source]

    results = []
    if opts.type == "audio":
        errors.append("Pencarian audio belum didukung oleh provider media yang terpasang.")
    for src in sources:
        try:
            if src == "wikimedia" and opts.type == "photo":
                results.extend(_search_wikimedia(query, limit))
            elif src == "pexels":
                if pexels_key:
                    results.extend(_search_pexels_videos(query, limit, pexels_key) if opts.type == "video" else _search_pexels(query, limit, pexels_key))
                else:
                    warnings.append("Pexels belum dikonfigurasi; tambahkan API key gratis untuk mengaktifkannya.")
            elif src == "pixabay":
                if pixabay_key:
                    results.extend(_search_pixabay_videos(query, limit, pixabay_key) if opts.type == "video" else _search_pixabay(query, limit, pixabay_key))
                else:
                    warnings.append("Pixabay belum dikonfigurasi; tambahkan API key gratis untuk mengaktifkannya.")
            elif src == "ytdlp" and opts.type == "video":
                results.extend(_search_ytdlp(query, limit))
            elif src == "ytdlp":
                errors.append("yt-dlp hanya digunakan untuk pencarian video.")
        except Exception as exc:
            errors.append(f"{src}: {str(exc)[:300]}")

    if opts.orientation != "all":
        def matches_orientation(item):
            width, height = int(item.get("width") or 0), int(item.get("height") or 0)
            if width <= 0 or height <= 0:
                return True
            return height > width if opts.orientation == "portrait" else width > height
        results = [item for item in results if matches_orientation(item)]

    # Deduplicate results and respect the requested cap.
    seen = set()
    unique_results = []
    for item in results:
        identity = (item.get("provider"), item.get("id"), item.get("downloadUrl"))
        if identity in seen:
            continue
        seen.add(identity)
        unique_results.append(item)
    unique_results = unique_results[:limit]

    status = "error" if errors and not unique_results else ("partial" if errors else "ok")
    json.dump({
        "status": status,
        "results": unique_results,
        "errors": errors,
        "warnings": warnings,
    }, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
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
        sources = ["ytdlp", "pexels", "pixabay"] if media_type == "video" else (["wikimedia", "pexels", "pixabay"] if media_type == "photo" else [])
    else:
        sources = [source]

    results = []
    for src in sources:
        try:
            if src == "wikimedia" and media_type == "photo":
                results.extend(_search_wikimedia(q, limit))
            elif src == "pexels" and pexels_key:
                results.extend(_search_pexels_videos(q, limit, pexels_key) if media_type == "video" else _search_pexels(q, limit, pexels_key))
            elif src == "pixabay" and pixabay_key:
                results.extend(_search_pixabay_videos(q, limit, pixabay_key) if media_type == "video" else _search_pixabay(q, limit, pixabay_key))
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

def _validate_public_media_url(raw_url: str) -> str:
    value = str(raw_url or "").strip()
    if len(value) > 2048:
        raise ValueError("URL media terlalu panjang.")
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        raise ValueError("URL media harus menggunakan HTTPS dan memiliki hostname.")
    if parsed.username or parsed.password or (parsed.port not in (None, 443)):
        raise ValueError("URL dengan kredensial atau port khusus tidak diizinkan.")
    host = parsed.hostname.lower().rstrip(".")
    allowed_suffixes = (
        "youtube.com", "youtu.be", "vimeo.com",
        "wikimedia.org", "pexels.com", "pixabay.com",
    )
    if not any(host == suffix or host.endswith("." + suffix) for suffix in allowed_suffixes):
        raise ValueError("Host media belum didukung. Gunakan YouTube, Vimeo, Wikimedia, Pexels, atau Pixabay.")
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    except OSError as exc:
        raise ValueError(f"Hostname media tidak dapat diverifikasi: {exc}")
    if not addresses:
        raise ValueError("Hostname media tidak memiliki alamat IP.")
    for address in addresses:
        ip = ipaddress.ip_address(address.split("%", 1)[0])
        if not ip.is_global:
            raise ValueError("URL media mengarah ke jaringan privat atau alamat khusus.")
    return value


def _ensure_safe_subdir(root: Path, name: str) -> Path:
    base = root.resolve()
    if not name or Path(name).name != name or name in (".", ".."):
        raise ValueError("Nama direktori tidak valid.")
    candidate = (base / name).resolve()
    if os.path.commonpath([str(base), str(candidate)]) != str(base):
        raise ValueError("Direktori tujuan berada di luar root.")
    candidate.mkdir(parents=True, exist_ok=True)
    resolved = candidate.resolve()
    if os.path.commonpath([str(base), str(resolved)]) != str(base) or not resolved.is_dir():
        raise ValueError("Direktori tujuan berada di luar root atau bukan direktori.")
    return resolved


def _valid_timestamp(value: str) -> bool:
    return bool(re.fullmatch(r"(?:\d{1,3}:)?\d{1,2}:\d{2}(?:\.\d{1,3})?|\d+(?:\.\d{1,3})?", value or ""))


def download(args):
    parser = argparse.ArgumentParser(prog="media_fetcher.py download")
    parser.add_argument("--url", required=True)
    parser.add_argument("--filename")
    parser.add_argument("--project")
    parser.add_argument("--audio-only", action="store_true")
    parser.add_argument("--start")
    parser.add_argument("--end")
    opts = parser.parse_args(args)

    url = _validate_public_media_url(opts.url)
    if bool(opts.start) != bool(opts.end):
        raise ValueError("Start dan end harus diisi bersamaan.")
    if opts.start and (not _valid_timestamp(opts.start) or not _valid_timestamp(opts.end)):
        raise ValueError("Format start/end tidak valid.")

    project_name = None
    workspace_dir = None
    if opts.project:
        project_name = str(opts.project).strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", project_name) or project_name in (".", "..", "_attachments"):
            raise ValueError("Nama workspace untuk unduhan tidak valid.")
        workspaces_root = Path("workspaces").resolve()
        workspace_dir = (workspaces_root / project_name).resolve()
        if (os.path.commonpath([str(workspaces_root), str(workspace_dir)]) != str(workspaces_root)
                or workspace_dir.parent != workspaces_root
                or workspace_dir.name != project_name
                or not workspace_dir.is_dir()):
            raise ValueError("Workspace tujuan tidak ditemukan atau berada di luar root.")

    cache_bin = _ensure_cache_bin()
    ytdlp = cache_bin / "yt-dlp"
    if not ytdlp.exists():
        raise RuntimeError("yt-dlp belum terpasang. Jalankan Update yt-dlp terlebih dahulu.")

    library_root = Path("library").resolve()
    library_root.mkdir(parents=True, exist_ok=True)
    media_root = _ensure_safe_subdir(library_root, "media")
    request_dir = _ensure_safe_subdir(media_root, f"download_{int(time.time() * 1000)}_{os.getpid()}")

    out_template = "%(title)s.%(ext)s"
    if opts.filename:
        raw_name = str(opts.filename).strip()
        if raw_name != Path(raw_name).name or any(ch in raw_name for ch in ("/", "\\")) or ".." in raw_name:
            raise ValueError("Nama file unduhan tidak boleh berisi path.")
        safe_stem = re.sub(r"[^A-Za-z0-9_-]+", "_", Path(raw_name).stem).strip("_")[:80]
        if not safe_stem:
            raise ValueError("Nama file unduhan tidak valid.")
        out_template = f"{safe_stem}.%(ext)s"

    cmd = [
        str(ytdlp), url,
        "-o", str(request_dir / out_template),
        "--no-playlist",
        "--no-write-thumbnail",
        "--no-write-subs",
        "--no-write-info-json",
        "--restrict-filenames",
        "--no-progress",
        "--ffmpeg-location", str(Path(_get_ffmpeg_bin()).parent),
    ]
    if opts.audio_only:
        cmd.extend(["-x", "--audio-format", "mp3"])
    if opts.start and opts.end:
        cmd.extend(["--download-sections", f"*{opts.start}-{opts.end}"])

    _log_step("Mengunduh media melalui yt-dlp")
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=540, check=False)
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or "Unduhan media gagal").strip()[-1600:])

    allowed_exts = {".mp4", ".mov", ".mkv", ".webm", ".mp3", ".m4a", ".wav", ".jpg", ".jpeg", ".png", ".webp"}
    downloaded_candidates = [
        item for item in request_dir.iterdir()
        if item.is_file() and item.suffix.lower() in allowed_exts and item.stat().st_size > 0
    ]
    if not downloaded_candidates:
        raise RuntimeError("yt-dlp selesai tetapi tidak menghasilkan file media yang dapat digunakan.")
    downloaded_file = max(downloaded_candidates, key=lambda item: (item.stat().st_mtime, item.stat().st_size))

    project_saved_path = None
    qa_target = downloaded_file
    if workspace_dir is not None:
        subdir = "audio" if (opts.audio_only or downloaded_file.suffix.lower() in {".mp3", ".wav", ".m4a"}) else "assets"
        dest_dir = _ensure_safe_subdir(workspace_dir, subdir)
        dest = dest_dir / downloaded_file.name
        if dest.exists():
            stem, suffix = downloaded_file.stem, downloaded_file.suffix
            counter = 1
            while (dest_dir / f"{stem}_{counter}{suffix}").exists():
                counter += 1
            dest = dest_dir / f"{stem}_{counter}{suffix}"
        shutil.copy2(downloaded_file, dest)
        project_saved_path = dest.relative_to(workspace_dir).as_posix()
        qa_target = dest
        _log_step(f"Media disimpan ke workspace {project_name}/{project_saved_path}")

    qa_res = run_qa(str(qa_target))
    if not qa_res.get("ok"):
        try:
            qa_target.unlink(missing_ok=True)
            downloaded_file.unlink(missing_ok=True)
        except Exception:
            pass
        raise RuntimeError("File hasil unduhan tidak dapat dibaca FFprobe; file ditolak.")

    warnings = qa_res.get("issues", []) if not qa_res.get("passed") else []
    status = "warning" if warnings else "ok"
    res_out = {
        "status": status,
        "file": downloaded_file.relative_to(Path.cwd()).as_posix(),
        "projectFile": project_saved_path,
        "project": project_name,
        "qa": qa_res,
        "warnings": warnings,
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
