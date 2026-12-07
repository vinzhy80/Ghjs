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
import hashlib
from pathlib import Path

def _get_ffmpeg_bin() -> str:
    cache_bin = _ensure_cache_bin() / "ffmpeg"
    if cache_bin.exists():
        return str(cache_bin)
    which = shutil.which("ffmpeg")
    if which:
        return which
    prefix = os.environ.get("PREFIX")
    candidates = ([os.path.join(prefix, "bin", "ffmpeg")] if prefix else []) + ["/system/bin/ffmpeg"]
    for candidate in candidates:
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return "ffmpeg"

def _get_ffprobe_bin() -> str:
    cache_bin = _ensure_cache_bin() / "ffprobe"
    if cache_bin.exists():
        return str(cache_bin)
    which = shutil.which("ffprobe")
    if which:
        return which
    prefix = os.environ.get("PREFIX")
    candidates = ([os.path.join(prefix, "bin", "ffprobe")] if prefix else []) + ["/system/bin/ffprobe"]
    for candidate in candidates:
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return "ffprobe"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _log_step(message: str) -> None:
    sys.stderr.write(f"[STEP] {message}\n")
    sys.stderr.flush()

def _media_cache_dir() -> Path:
    home = Path(os.getenv("HOME") or Path.home()).resolve()
    studio_dir = home / "ContentStudio"
    if studio_dir.is_symlink():
        raise RuntimeError("Root ContentStudio tidak boleh berupa symlink")
    cache_dir = studio_dir / ".cache"
    if cache_dir.is_symlink():
        raise RuntimeError("Direktori cache media tidak boleh berupa symlink")
    return cache_dir


def _media_keys_path() -> Path:
    return _media_cache_dir() / "media_keys.json"


def _ensure_cache_bin() -> Path:
    cache_dir = _media_cache_dir()
    cache_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(cache_dir, 0o700)
    bin_dir = cache_dir / "bin"
    if bin_dir.is_symlink():
        raise RuntimeError("Direktori binary cache tidak boleh berupa symlink")
    bin_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(bin_dir, 0o700)
    return bin_dir

def _read_url_limited(url: str, max_bytes: int, timeout: int = 30) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "ContentStudio/1.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        declared = response.headers.get("Content-Length")
        if declared and int(declared) > max_bytes:
            raise RuntimeError("Ukuran artefak unduhan melebihi batas")
        chunks = []
        total = 0
        while True:
            chunk = response.read(64 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise RuntimeError("Ukuran artefak unduhan melebihi batas")
            chunks.append(chunk)
    return b"".join(chunks)


def _download_file(url: str, dest: Path, timeout: int = 30, max_bytes: int = 64 * 1024 * 1024) -> None:
    _log_step(f"Downloading verified runtime asset: {dest.name}")
    data = _read_url_limited(url, max_bytes=max_bytes, timeout=timeout)
    flags = os.O_WRONLY | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(dest, flags)
    with os.fdopen(fd, "wb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())
    _log_step(f"Downloaded {dest.name} ({dest.stat().st_size} bytes)")


# ---------------------------------------------------------------------------
# yt-dlp setup
# ---------------------------------------------------------------------------

def update_ytdlp() -> None:
    cache_bin = _ensure_cache_bin()
    ytdlp_path = cache_bin / "yt-dlp"
    if ytdlp_path.is_symlink():
        raise RuntimeError("Binary yt-dlp tidak boleh berupa symlink")

    base_url = "https://github.com/yt-dlp/yt-dlp/releases/latest/download"
    manifest = _read_url_limited(base_url + "/SHA2-256SUMS", max_bytes=256 * 1024)
    expected_hash = None
    for line in manifest.decode("utf-8", errors="strict").splitlines():
        match = re.match(r"^([0-9a-fA-F]{64})\s+\*?yt-dlp$", line.strip())
        if match:
            expected_hash = match.group(1).lower()
            break
    if not expected_hash:
        raise RuntimeError("Checksum resmi yt-dlp tidak ditemukan; binary lama dipertahankan")

    temp_path = None
    try:
        fd, temp_name = tempfile.mkstemp(prefix=".yt-dlp-", suffix=".part", dir=str(cache_bin))
        temp_path = Path(temp_name)
        os.fchmod(fd, 0o600)
        os.close(fd)
        _download_file(base_url + "/yt-dlp", temp_path, max_bytes=64 * 1024 * 1024)
        actual_hash = hashlib.sha256(temp_path.read_bytes()).hexdigest()
        if actual_hash != expected_hash:
            raise RuntimeError("Checksum yt-dlp tidak cocok; binary lama dipertahankan")
        temp_path.chmod(0o755)
        probe = subprocess.run(
            [sys.executable, str(temp_path), "--version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=20,
            check=False,
        )
        if probe.returncode != 0 or not probe.stdout.strip():
            raise RuntimeError("Binary yt-dlp hasil unduhan gagal menjalankan pemeriksaan versi")
        os.replace(temp_path, ytdlp_path)
        temp_path = None
        _log_step("yt-dlp berhasil diverifikasi checksum dan versi sebelum penggantian")
    finally:
        if temp_path and temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass

    # FFmpeg shim – look for ffmpeg in PATH.
    ffmpeg_shim_dir = cache_bin

    def _create_shim(name: str):
        if shutil.which(name):
            _log_step(f"System {name} found in PATH – no shim needed")
            return
        lib_path = shutil.which(name)
        if lib_path:
            script = f"#!/usr/bin/env bash\nexec \"{lib_path}\" \"$@\""
            shim_path = ffmpeg_shim_dir / name
            temp_shim = shim_path.with_name("." + name + ".tmp")
            temp_shim.write_text(script, encoding="utf-8")
            temp_shim.chmod(0o700)
            os.replace(temp_shim, shim_path)
        else:
            _log_step(f"Warning: {name} not found in PATH – yt-dlp may fail")

    _create_shim("ffmpeg")
    _create_shim("ffprobe")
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

    # Resolve BYOK keys from the same private path used by the Bridge.
    pexels_key, pixabay_key = _load_stock_keys()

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
    """Baca BYOK stok visual dari ContentStudio/.cache/media_keys.json tanpa mencetak key."""
    key_path = _media_keys_path()
    pexels_key = pixabay_key = None
    if key_path.is_symlink():
        raise RuntimeError("File API key media tidak boleh berupa symlink")
    if key_path.exists():
        if not key_path.is_file():
            raise RuntimeError("File API key media bukan file reguler")
        try:
            with key_path.open("r", encoding="utf-8") as handle:
                keys = json.load(handle)
            if not isinstance(keys, dict):
                raise ValueError("Format API key media tidak valid")
            pexels_key = keys.get("pexelsKey")
            pixabay_key = keys.get("pixabayKey")
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            raise RuntimeError("Konfigurasi API key media tidak dapat dibaca") from exc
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

def _validate_output_filename(value: str) -> str:
    name = str(value or "").strip()
    if (
        not name
        or len(name) > 180
        or name in (".", "..")
        or Path(name).name != name
        or "/" in name
        or "\\" in name
        or "\x00" in name
        or any(ord(ch) < 32 or ord(ch) == 127 for ch in name)
        or "%" in name
    ):
        raise ValueError("Nama file tidak valid; gunakan nama file saja tanpa path atau template")
    return name


def _resolve_workspace_dir(project_name: str) -> Path:
    name = str(project_name or "").strip()
    if (
        not name
        or name in (".", "..")
        or Path(name).name != name
        or "/" in name
        or "\\" in name
        or "\x00" in name
        or any(ord(ch) < 32 or ord(ch) == 127 for ch in name)
    ):
        raise ValueError("Nama workspace tidak valid")
    root = Path("workspaces").resolve()
    candidate = root / name
    if candidate.is_symlink():
        raise ValueError("Workspace symlink tidak diizinkan")
    try:
        workspace = candidate.resolve(strict=True)
    except FileNotFoundError as exc:
        raise ValueError("Workspace tidak ditemukan") from exc
    if os.path.commonpath([str(root), str(workspace)]) != str(root) or workspace == root:
        raise ValueError("Workspace berada di luar direktori yang diizinkan")
    if not workspace.is_dir():
        raise RuntimeError("Workspace tidak ditemukan")
    return workspace


def download(args):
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
    if not ytdlp.exists():
        _log_step("yt‑dlp not found – updating first")
        update_ytdlp()

    # Use an isolated job directory. Never infer this job's output from old library files.
    lib_media_dir = Path("library/media")
    lib_media_dir.mkdir(parents=True, exist_ok=True)
    job_dir = Path(tempfile.mkdtemp(prefix=".download-", dir=str(lib_media_dir)))
    downloaded_file = None
    project_saved_path = None

    try:
        if opts.filename:
            out_template = _validate_output_filename(opts.filename)
        else:
            out_template = "%(title)s.%(ext)s"

        cmd = [str(ytdlp), opts.url, "-o", str(job_dir / out_template), "--no-progress"]
        if opts.audio_only:
            cmd.extend(["-x", "--audio-format", "mp3"])
        if opts.start and opts.end:
            cmd.append(f"--download-sections=*{opts.start}-{opts.end}")
        cmd.append(f"--ffmpeg-location={cache_bin}")
        _log_step("Menjalankan yt-dlp untuk pekerjaan media terisolasi")
        subprocess.run(cmd, check=True)

        media_exts = {
            ".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v",
            ".mp3", ".m4a", ".wav", ".aac", ".flac", ".ogg",
        }
        candidates = [
            item for item in job_dir.rglob("*")
            if item.is_file() and item.suffix.lower() in media_exts
            and not item.name.endswith((".part", ".ytdl"))
        ]
        if not candidates:
            raise RuntimeError("yt-dlp selesai tanpa menghasilkan file media yang dapat diverifikasi")
        candidates.sort(key=lambda item: item.stat().st_mtime, reverse=True)
        source_file = candidates[0]
        if source_file.stat().st_size <= 0:
            raise RuntimeError("File media hasil unduhan kosong")

        final_name = source_file.name
        final_path = lib_media_dir / final_name
        suffix_index = 1
        while final_path.exists():
            final_path = lib_media_dir / f"{source_file.stem} ({suffix_index}){source_file.suffix}"
            suffix_index += 1
        shutil.move(str(source_file), str(final_path))
        downloaded_file = final_path

        if opts.project:
            project_name = str(opts.project).strip()
            ws_dir = _resolve_workspace_dir(project_name)
            assets_dir = ws_dir / "assets"
            audio_dir = ws_dir / "audio"
            assets_dir.mkdir(parents=True, exist_ok=True)
            audio_dir.mkdir(parents=True, exist_ok=True)
            dest_dir = audio_dir if (opts.audio_only or downloaded_file.suffix.lower() in {".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg"}) else assets_dir
            dest = dest_dir / downloaded_file.name
            if dest.exists():
                raise FileExistsError(f"File tujuan sudah ada: {dest.name}")
            shutil.copy2(downloaded_file, dest)
            project_saved_path = str(dest)
            _log_step(f"Media disimpan ke workspace '{project_name}'")

        qa_target = project_saved_path if project_saved_path else str(downloaded_file)
        qa_res = run_qa(qa_target)
        res_out = {
            "status": "ok",
            "file": str(downloaded_file),
            "projectFile": project_saved_path,
            "project": opts.project,
            "qa": qa_res,
        }
        json.dump(res_out, sys.stdout, indent=2, ensure_ascii=False)
        sys.stdout.write("\n")
        sys.stdout.flush()
    finally:
        shutil.rmtree(job_dir, ignore_errors=True)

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
