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
import urllib.request
import urllib.parse
import time
import re
import tempfile
from pathlib import Path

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

def _ensure_cache_bin() -> Path:
    cache_dir = Path(os.getenv("HOME", "~")) / ".cache" / "bin"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir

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
    if ytdlp_path.exists():
        _log_step("Removing old yt‑dlp binary")
        ytdlp_path.unlink()
    url = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp"
    _download_file(url, ytdlp_path)
    ytdlp_path.chmod(0o755)
    _log_step("yt‑dlp updated and executable")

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
                "width": 0,
                "height": 0,
                "durationSec": entry.get("duration", 0),
                "author": entry.get("uploader", ""),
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

def validate_download_url(url: str) -> str:
    value = str(url or "").strip()
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise ValueError("URL media harus menggunakan HTTP atau HTTPS yang valid")
    return value


def redact_url_for_log(url: str) -> str:
    """Remove URL credentials, query values and fragments before writing logs."""
    parsed = urllib.parse.urlsplit(str(url or ""))
    host = parsed.hostname or ""
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    try:
        if parsed.port:
            host = f"{host}:{parsed.port}"
    except ValueError:
        pass
    return urllib.parse.urlunsplit((
        parsed.scheme,
        host,
        parsed.path,
        "REDACTED" if parsed.query else "",
        "",
    ))


def safe_download_filename(value: str) -> str:
    raw = str(value or "").strip()
    if not raw:
        raise ValueError("Nama file unduhan tidak boleh kosong")
    if Path(raw).name != raw or raw in (".", "..") or "/" in raw or "\\" in raw:
        raise ValueError("Nama file tidak boleh berisi path atau direktori")
    safe = re.sub(r"[^A-Za-z0-9._ -]", "_", raw).strip(" .")
    if not safe or safe in (".", ".."):
        raise ValueError("Nama file unduhan tidak valid")
    return safe


def safe_workspace_dir(project: str) -> Path:
    name = str(project or "").strip()
    if not name or Path(name).name != name or name in (".", "..") or "/" in name or "\\" in name:
        raise ValueError("Nama workspace unduhan tidak valid")
    root = Path("workspaces").resolve()
    candidate = (root / name).resolve()
    if candidate.parent != root or not candidate.is_dir():
        raise ValueError("Workspace tujuan tidak ditemukan atau tidak aman")
    return candidate


def download(args):
    parser = argparse.ArgumentParser(prog="media_fetcher.py download")
    parser.add_argument("--url", required=True)
    parser.add_argument("--filename")
    parser.add_argument("--project")
    parser.add_argument("--audio-only", action="store_true")
    parser.add_argument("--start")
    parser.add_argument("--end")
    opts = parser.parse_args(args)

    opts.url = validate_download_url(opts.url)
    if opts.filename:
        opts.filename = safe_download_filename(opts.filename)
    project_dir = safe_workspace_dir(opts.project) if opts.project else None

    cache_bin = _ensure_cache_bin()
    ytdlp = cache_bin / "yt-dlp"
    if not ytdlp.exists():
        _log_step("yt‑dlp not found – updating first")
        update_ytdlp()

    # Each download gets a private staging directory. A shared library/media
    # staging folder lets concurrent jobs mistake one another's output as their own.
    library_root = Path("library")
    if library_root.is_symlink():
        raise RuntimeError("Direktori library tidak boleh berupa symlink")
    library_root.mkdir(parents=True, exist_ok=True)
    downloads_root = library_root / ".downloads"
    if downloads_root.is_symlink():
        raise RuntimeError("Direktori staging library tidak boleh berupa symlink")
    downloads_root.mkdir(parents=True, exist_ok=True)
    if downloads_root.resolve().parent != library_root.resolve():
        raise RuntimeError("Direktori staging unduhan keluar dari library")
    stage_dir = Path(tempfile.mkdtemp(prefix="job-", dir=str(downloads_root)))

    # Determine output template inside this job's isolated staging directory.
    out_template = "%(title)s_%(id)s.%(ext)s" if not opts.filename else opts.filename
    cmd = [str(ytdlp), "--no-playlist", "--no-overwrites", opts.url, "-o", str(stage_dir / out_template)]
    if opts.audio_only:
        cmd.extend(["-x", "--audio-format", "mp3"])
    if opts.start and opts.end:
        cmd.append(f"--download-sections=*{opts.start}-{opts.end}")
    # Ensure ffmpeg location when needed
    ffmpeg_dir = str(cache_bin)
    cmd.append(f"--ffmpeg-location={ffmpeg_dir}")
    display_cmd = [redact_url_for_log(arg) if arg == opts.url else arg for arg in cmd]
    _log_step(f"Running yt‑dlp download: {' '.join(display_cmd)}")
    try:
        subprocess.run(cmd, check=True)
    except Exception:
        shutil.rmtree(stage_dir, ignore_errors=True)
        raise

    new_files = [
        p for p in stage_dir.iterdir()
        if p.is_file() and p.stat().st_size > 0 and not p.name.endswith((".part", ".ytdl"))
    ]
    new_files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    downloaded_file = new_files[0] if new_files else None
    if downloaded_file is None:
        shutil.rmtree(stage_dir, ignore_errors=True)
        raise RuntimeError("yt-dlp tidak menghasilkan file baru; hasil lama tidak pernah dilaporkan sebagai unduhan sukses")

    # Move from staging into a category the Android Library screen actually lists.
    try:
        suffix = downloaded_file.suffix.lower()
        if suffix in {".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg", ".opus"}:
            library_category = "audio"
        elif suffix in {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif", ".svg"}:
            library_category = "image"
        elif suffix in {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi", ".ts"}:
            library_category = "video"
        else:
            library_category = "other"
        category_dir = library_root / library_category
        if category_dir.is_symlink():
            raise RuntimeError(f"Direktori library/{library_category} tidak boleh berupa symlink")
        category_dir.mkdir(parents=True, exist_ok=True)
        if category_dir.resolve().parent != Path("library").resolve():
            raise RuntimeError("Tujuan kategori library keluar dari direktori library")
        categorized_file = category_dir / downloaded_file.name
        if categorized_file.exists():
            stem, ext = downloaded_file.stem, downloaded_file.suffix
            version = 2
            while (category_dir / f"{stem}_{version}{ext}").exists():
                version += 1
            categorized_file = category_dir / f"{stem}_{version}{ext}"
        shutil.move(str(downloaded_file), str(categorized_file))
        downloaded_file = categorized_file
        shutil.rmtree(stage_dir, ignore_errors=True)
    except Exception:
        shutil.rmtree(stage_dir, ignore_errors=True)
        raise

    # If a project was supplied, copy to the validated workspace folder
    project_saved_path = None
    if project_dir is not None and downloaded_file:
        ws_dir = project_dir
        if ws_dir.is_dir():
            assets_dir = ws_dir / "assets"
            audio_dir = ws_dir / "audio"
            for target_dir in (assets_dir, audio_dir):
                if target_dir.is_symlink():
                    raise RuntimeError(f"Direktori tujuan {target_dir.name} tidak boleh berupa symlink")
                target_dir.mkdir(parents=True, exist_ok=True)
                if target_dir.resolve().parent != ws_dir:
                    raise RuntimeError(f"Direktori tujuan {target_dir.name} keluar dari workspace")
            dest_dir = audio_dir if (opts.audio_only or downloaded_file.suffix.lower() in [".mp3", ".wav", ".aac"]) else assets_dir
            dest = dest_dir / downloaded_file.name
            if dest.exists():
                stem, suffix = downloaded_file.stem, downloaded_file.suffix
                version = 2
                while (dest_dir / f"{stem}_{version}{suffix}").exists():
                    version += 1
                dest = dest_dir / f"{stem}_{version}{suffix}"
            shutil.copy2(downloaded_file, dest)
            project_saved_path = str(dest)
            _log_step(f"Copied media into project '{opts.project}' -> {dest.name}")

    _log_step("Download completed")

    # Run Auto-QA
    qa_res = None
    if downloaded_file:
        target_check = project_saved_path if project_saved_path else str(downloaded_file)
        qa_res = run_qa(target_check)

    res_out = {
        "status": "ok",
        "file": str(downloaded_file) if downloaded_file else None,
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
