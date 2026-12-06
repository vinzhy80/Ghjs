#!/usr/bin/env python3
"""
ContentStudio Media & Stock Fetcher (engine/fetch.py)
Sprint C: Channel playlist metadata extraction (zero-copy), reference media download,
          and stock footage fetching (Pexels / Pixabay) with anti-limit & storage checks.
Usage:
  python3 engine/fetch.py channel <url> --limit 8 --out <list.json> [--sort popular|latest] [--max-dur 180]
  python3 engine/fetch.py media <url> --out <dir> [--audio-only] [--max-height 480] [--name <prefix>]
  python3 engine/fetch.py stock "<query>" --out <dir> [--orientation portrait|landscape] [--limit 3] [--max-height 1080] [--provider auto|pexels|pixabay]
"""

import sys
import os

# Mencegah direktori engine/ membayangi (shadowing) modul library standar Python seperti 'inspect'
_script_dir = os.path.dirname(os.path.abspath(__file__))
if sys.path and sys.path[0] == _script_dir:
    sys.path.pop(0)
_root_dir = os.path.dirname(_script_dir)
if _root_dir not in sys.path:
    sys.path.append(_root_dir)

import re
import json
import shutil
import argparse
import urllib.request
import urllib.parse
import urllib.error
from engine.net import open_request, validate_public_url
from engine.egress import get_ytdlp_proxy_url, redact_egress_secret
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple, Callable

from engine.runtime import (
    get_root_dir,
    get_ffmpeg_bin,
    resolve_path,
    load_runtime_env
)

try:
    import yt_dlp
    HAS_YT_DLP = True
except ImportError:
    HAS_YT_DLP = False

def resolve_url(url: str, timeout: float = 8.0) -> str:
    """
    Mengurai (resolve) URL redirect (seperti fb.watch, facebook.com/share/..., vt.tiktok.com, vm.tiktok.com, bit.ly, youtu.be)
    menjadi URL target final sebelum diproses oleh yt-dlp.
    """
    if not url or not isinstance(url, str):
        return url
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        return url

    redirect_domains = ("fb.watch", "facebook.com/share", "vt.tiktok.com", "vm.tiktok.com", "bit.ly", "t.co", "youtu.be")
    if not any(d in url for d in redirect_domains):
        return url

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    try:
        req = urllib.request.Request(url, headers=headers, method="HEAD")
        with open_request(req, timeout=timeout) as resp:
            final_url = resp.geturl()
            if final_url and final_url != url:
                print(f"[*] Redirect resolved: {url} -> {final_url}")
                return final_url
    except Exception:
        try:
            req = urllib.request.Request(url, headers={**headers, "Range": "bytes=0-1024"})
            with open_request(req, timeout=timeout) as resp:
                final_url = resp.geturl()
                if final_url and final_url != url:
                    print(f"[*] Redirect resolved (GET): {url} -> {final_url}")
                    return final_url
        except Exception:
            pass

    return url

def load_env() -> Dict[str, str]:
    """Baca environment variables dengan fallback ke file .env di ContentStudio."""
    return load_runtime_env()

def get_env_key(key_name: str) -> str:
    """Ambil key pertama jika multi-key dipisah koma, atau string kosong jika tidak ada."""
    env = load_env()
    val = env.get(key_name, "").strip()
    if not val:
        return ""
    parts = [p.strip() for p in val.split(",") if p.strip()]
    return parts[0] if parts else ""

def check_storage(target_dir: str, required_gb: float = 1.0) -> bool:
    """Pastikan sisa storage perangkat >= required_gb sebelum download."""
    try:
        os.makedirs(target_dir, exist_ok=True)
        usage = shutil.disk_usage(target_dir)
        free_gb = usage.free / (1024 ** 3)
        if free_gb < required_gb:
            print(f"[!] Sisa storage di {target_dir} hanya {free_gb:.2f} GB (wajib >= {required_gb:.1f} GB).", file=sys.stderr)
            return False
        return True
    except Exception as e:
        print(f"[!] Gagal memeriksa storage: {e}", file=sys.stderr)
        return False

def format_duration(seconds: Optional[float]) -> str:
    """Format detik menjadi HH:MM:SS atau MM:SS."""
    if seconds is None or seconds < 0:
        return "--:--"
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"

def format_views(views: Optional[int]) -> str:
    """Format angka view menjadi format singkat (misal 1.2M, 45.3K)."""
    if views is None:
        return "N/A"
    if views >= 1_000_000:
        return f"{views / 1_000_000:.1f}M"
    if views >= 1_000:
        return f"{views / 1_000:.1f}K"
    return str(views)

# ==============================================================================
# 1a. ANALISIS URL YOUTUBE IN-PROCESS (Tier 0 — tanpa unduh, timeout ketat)
# ==============================================================================
def youtube_url_kind(url: str) -> str:
    """Tebak jenis URL YouTube: channel | playlist | video | web."""
    u = (url or "").lower()
    if any(d in u for d in ("youtube.com", "youtu.be")):
        if "/playlist" in u or "list=" in u:
            return "playlist"
        if "/@" in u or "/channel/" in u or "/c/" in u or "/user/" in u:
            return "channel"
        return "video"
    return "web"


def analyze_youtube_url(url: str, limit: int = 8, sort_mode: str = "latest",
                        max_duration: float = 0.0, timeout: float = 20.0) -> Dict[str, Any]:
    """Extract flat YouTube metadata through the authenticated local egress proxy."""
    result: Dict[str, Any] = {
        "status": "error", "kind": youtube_url_kind(url), "url": url,
        "title": "", "author": "", "items": [], "count": 0, "error": "",
    }
    clean_url = (url or "").strip()
    if not clean_url:
        result["error"] = "URL kosong"
        return result

    try:
        clean_url = validate_public_url(resolve_url(clean_url, timeout=min(8.0, timeout / 2)))
        result["url"] = clean_url
        result["kind"] = youtube_url_kind(clean_url)
        if not HAS_YT_DLP:
            raise RuntimeError("Pustaka yt-dlp belum terpasang pada runtime.")

        fetch_count = max(int(limit or 8) * 3, 20)
        ydl_opts = {
            "extract_flat": "in_playlist",
            "playlistend": fetch_count,
            "quiet": True,
            "no_warnings": True,
            "socket_timeout": max(5, int(timeout / 2)),
            "proxy": proxy_url,
            "enable_file_urls": False,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            raw_data = ydl.extract_info(clean_url, download=False)
        if not isinstance(raw_data, dict):
            raise RuntimeError("yt-dlp tidak mengembalikan metadata yang valid.")
    except Exception as exc:
        result["error"] = redact_egress_secret(exc)[:240]
        return result

    result["title"] = str(raw_data.get("title") or raw_data.get("channel") or "")
    result["author"] = str(raw_data.get("uploader") or raw_data.get("channel") or
                          raw_data.get("uploader_id") or "")
    entries = raw_data.get("entries") or []
    if not entries and raw_data.get("id"):
        entries = [raw_data]

    items: List[Dict[str, Any]] = []
    for entry in entries:
        if not entry:
            continue
        v_dur = entry.get("duration")
        if max_duration and v_dur is not None and v_dur > max_duration:
            continue
        v_id = str(entry.get("id") or "")
        items.append({
            "id": v_id,
            "title": str(entry.get("title") or "Untitled"),
            "duration": v_dur,
            "duration_str": format_duration(v_dur),
            "view_count": entry.get("view_count"),
            "view_count_str": format_views(entry.get("view_count")),
            "url": entry.get("url") or entry.get("webpage_url") or
                   (f"https://www.youtube.com/watch?v={v_id}" if v_id else clean_url),
            "timestamp": entry.get("timestamp") or 0,
        })

    if (sort_mode or "latest").lower() == "popular":
        items.sort(key=lambda x: (x.get("view_count") or 0), reverse=True)
    elif any(x.get("timestamp") for x in items):
        items.sort(key=lambda x: (x.get("timestamp") or 0), reverse=True)

    result["items"] = items[:max(1, int(limit or 8))]
    result["count"] = len(result["items"])
    result["status"] = "ok"
    return result


def fetch_web_article(url: str, timeout: float = 20.0, max_chars: int = 12000) -> Dict[str, Any]:
    """Ambil teks bersih sebuah halaman artikel web dengan timeout ketat."""
    result: Dict[str, Any] = {"status": "error", "kind": "web", "url": url,
                              "title": "", "text": "", "error": ""}
    clean_url = (url or "").strip()
    if not clean_url.startswith(("http://", "https://")):
        result["error"] = "URL bukan http(s) yang valid"
        return result
    headers = {
        "User-Agent": ("Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36")
    }
    try:
        req = urllib.request.Request(clean_url, headers=headers)
        with open_request(req, timeout=max(5.0, min(20.0, timeout))) as resp:
            raw = resp.read(500_000).decode("utf-8", errors="replace")
            final_url = resp.geturl()
    except Exception as exc:
        result["error"] = f"Gagal mengambil halaman: {exc}"[:200]
        return result

    import html as _html
    title_match = re.search(r"<title[^>]*>(.*?)</title>", raw, re.IGNORECASE | re.DOTALL)
    title = _html.unescape(re.sub(r"\s+", " ", title_match.group(1)).strip()) if title_match else ""
    body = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", raw)
    body = re.sub(r"(?is)<br\s*/?>", "\n", body)
    body = re.sub(r"(?is)</(p|div|li|h[1-6]|tr)>\s*", "\n", body)
    body = re.sub(r"(?s)<[^>]+>", " ", body)
    body = _html.unescape(body)
    body = re.sub(r"[ \t\xa0]+", " ", body)
    body = re.sub(r"\n\s*\n+", "\n", body).strip()
    result.update({"status": "ok" if body else "error", "url": final_url,
                   "title": title, "text": body[:max(500, int(max_chars))]})
    if not body:
        result["error"] = "Halaman tidak menghasilkan teks yang bisa dibaca"
    return result


# ==============================================================================
# 1. CHANNEL SUBCOMMAND (METADATA FLAT-PLAYLIST ZERO-STORAGE)
# ==============================================================================
def cmd_channel(args):
    try:
        url = validate_public_url(resolve_url(args.url))
    except Exception as exc:
        print("[!] URL channel ditolak: " + redact_egress_secret(exc), file=sys.stderr)
        return 1
    out_file = resolve_path(args.out)
    limit = int(args.limit or 8)
    sort_mode = (args.sort or "latest").lower()
    max_dur = float(args.max_dur or 0.0)

    print(f"[*] Mengekstrak metadata channel/playlist: {url}")
    print(f"  - Limit: {limit} item | Sort: {sort_mode} | Max Dur: {max_dur or 'unlimited'}s")

    if not HAS_YT_DLP:
        print("[!] Pustaka yt-dlp belum terpasang pada runtime.", file=sys.stderr)
        return 1

    try:
        proxy_url = get_ytdlp_proxy_url()
    except Exception as exc:
        print("[!] Proxy egress media tidak tersedia: " + redact_egress_secret(exc), file=sys.stderr)
        return 1

    fetch_count = min(max(limit * 3, 20), 200)
    ydl_opts = {
        "extract_flat": "in_playlist",
        "playlistend": fetch_count,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 20,
        "proxy": proxy_url,
        "enable_file_urls": False,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            raw_data = ydl.extract_info(url, download=False)
        if not isinstance(raw_data, dict):
            raise RuntimeError("yt-dlp tidak mengembalikan metadata yang valid.")
    except Exception as exc:
        print("[!] yt-dlp gagal mengambil metadata: " + redact_egress_secret(exc), file=sys.stderr)
        return 1

    entries = raw_data.get("entries", [])
    if not entries and raw_data.get("id"):
        entries = [raw_data]

    parsed_items = []
    for entry in entries:
        if not entry:
            continue
        duration = entry.get("duration")
        if max_dur and duration is not None and duration > max_dur:
            continue
        parsed_items.append({
            "id": str(entry.get("id") or ""),
            "title": str(entry.get("title") or "Untitled"),
            "duration": duration,
            "duration_str": format_duration(duration),
            "view_count": entry.get("view_count"),
            "view_count_str": format_views(entry.get("view_count")),
            "url": entry.get("url") or entry.get("webpage_url") or "",
            "timestamp": entry.get("timestamp") or 0,
        })

    if sort_mode == "popular":
        parsed_items.sort(key=lambda item: item.get("view_count") or 0, reverse=True)
    elif any(item.get("timestamp") for item in parsed_items):
        parsed_items.sort(key=lambda item: item.get("timestamp") or 0, reverse=True)

    result = {
        "status": "ok",
        "url": url,
        "title": str(raw_data.get("title") or raw_data.get("channel") or ""),
        "author": str(raw_data.get("uploader") or raw_data.get("channel") or ""),
        "items": parsed_items[:max(1, limit)],
        "count": min(len(parsed_items), max(1, limit)),
    }
    os.makedirs(os.path.dirname(out_file) or ".", exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False)
    json.dump(result, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


def parse_time_spec(t_str: str) -> float:
    """Parse string waktu ke detik (mendukung '70', '01:10', '00:01:10')."""
    parts = t_str.strip().split(":")
    if len(parts) == 1:
        return float(parts[0])
    elif len(parts) == 2:
        return float(parts[0]) * 60 + float(parts[1])
    elif len(parts) == 3:
        return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
    else:
        raise ValueError(f"Format timestamp tidak dikenali: '{t_str}'")

def parse_section_arg(section_str: str) -> Tuple[str, str, float, float]:
    """Parse format section misal '00:01:10-00:01:20' atau '70-80'.
    Mengembalikan (start_raw, end_raw, start_sec, end_sec).
    """
    if not section_str or "-" not in section_str:
        raise ValueError("Format section harus '<start>-<end>' (contoh: '00:01:10-00:01:20' atau '70-80')")
    parts = section_str.strip().split("-", 1)
    s_raw, e_raw = parts[0].strip(), parts[1].strip()
    s_sec = parse_time_spec(s_raw)
    e_sec = parse_time_spec(e_raw)
    if s_sec < 0 or e_sec <= 0:
        raise ValueError("Timestamp start dan end harus bernilai positif")
    if s_sec >= e_sec:
        raise ValueError(f"Waktu mulai ({s_sec}s) harus lebih kecil dari waktu selesai ({e_sec}s)")
    return s_raw, e_raw, s_sec, e_sec

# ==============================================================================
# 2. MEDIA SUBCOMMAND (DOWNLOAD REFERENSI / VIRAL AUDIO)
# ==============================================================================
def download_media(
    url: str,
    out_dir: str,
    audio_only: bool = False,
    max_height: int = 480,
    name_prefix: Optional[str] = None,
    section: str = "",
    on_progress: Optional[Callable[[Dict[str, Any]], None]] = None
) -> Dict[str, Any]:
    """
    Mengunduh media video/audio melalui Python yt-dlp dan authenticated egress proxy.
    Mendukung pemotongan rentang waktu (--section) dan batas resolusi.
    """
    url = validate_public_url(resolve_url(url))
    out_dir = resolve_path(out_dir)
    os.makedirs(out_dir, exist_ok=True)

    if not check_storage(out_dir, required_gb=1.0):
        raise RuntimeError(f"Storage di {out_dir} tidak cukup (butuh >= 1.0 GB)")

    out_tmpl = f"{name_prefix}.%(ext)s" if name_prefix else "%(title)s.%(ext)s"
    out_pattern = os.path.join(out_dir, out_tmpl)

    s_raw, e_raw, s_sec, e_sec = (None, None, None, None)
    if section:
        s_raw, e_raw, s_sec, e_sec = parse_section_arg(section)
        print(f"  - Memotong section spesifik: {s_raw} s/d {e_raw} ({e_sec - s_sec:.1f} detik)")

    if not HAS_YT_DLP:
        raise RuntimeError("Pustaka yt-dlp belum terpasang pada runtime.")

    try:
        proxy_url = get_ytdlp_proxy_url()
    except Exception as exc:
        raise RuntimeError("Proxy egress media tidak tersedia: " + redact_egress_secret(exc)) from None

    print("[*] Menggunakan pustaka in-process yt_dlp...")
    ffmpeg_loc = get_ffmpeg_bin()
    if os.path.isfile(ffmpeg_loc):
        ffmpeg_loc = os.path.dirname(ffmpeg_loc)

    ydl_opts: Dict[str, Any] = {
        "outtmpl": out_pattern,
        "no_warnings": True,
        "quiet": True,
        "noplaylist": True,
        "ffmpeg_location": ffmpeg_loc,
        "proxy": proxy_url,
        "socket_timeout": 30,
        "enable_file_urls": False,
    }

    if section and s_sec is not None and e_sec is not None:
        try:
            from yt_dlp.utils import download_range_func
            ydl_opts["download_ranges"] = download_range_func(None, [(s_sec, e_sec)])
            ydl_opts["force_keyframes_at_cuts"] = True
        except Exception as exc:
            raise RuntimeError(
                "Rentang potong tidak dapat diterapkan; unduhan dibatalkan: " +
                redact_egress_secret(exc)[:200]
            ) from None

    if audio_only:
        print(f"[*] Mengunduh audio murni dari: {url}")
        ydl_opts["format"] = "bestaudio/best"
        ydl_opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }]
    else:
        print(f"[*] Mengunduh video referensi hemat storage (max-height: {max_height}p) dari: {url}")
        ydl_opts["format"] = f"bestvideo[height<={max_height}]+bestaudio/best[height<={max_height}]/best"
        ydl_opts["merge_output_format"] = "mp4"

    if on_progress:
        def _progress_hook(d):
            if d.get("status") == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                downloaded = d.get("downloaded_bytes") or 0
                pct = int((downloaded / total) * 100) if total > 0 else 50
                on_progress({"stage": "downloading", "pct": pct, "msg": f"Downloading: {pct}%"})
            elif d.get("status") == "finished":
                on_progress({"stage": "processing", "pct": 95, "msg": "Pemrosesan media..."})
        ydl_opts["progress_hooks"] = [_progress_hook]

    before_state = {}
    for name in os.listdir(out_dir):
        full_path = os.path.join(out_dir, name)
        if os.path.isfile(full_path):
            try:
                before_state[name] = os.stat(full_path).st_mtime_ns
            except OSError:
                pass

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            download_code = ydl.download([url])
        if download_code not in (None, 0):
            raise RuntimeError("yt-dlp mengembalikan exit code " + str(download_code))
    except Exception as exc:
        raise RuntimeError(
            "Unduhan media gagal: " + redact_egress_secret(exc)[:300]
        ) from None

    # Cari file yang baru diunduh di out_dir
    media_extensions = {".mp4", ".mkv", ".mov", ".webm", ".m4v", ".mp3", ".wav", ".aac", ".m4a", ".ogg", ".flac"}
    new_files = []
    for name in os.listdir(out_dir):
        full_path = os.path.join(out_dir, name)
        if not os.path.isfile(full_path) or name.startswith(".") or name.endswith(".part"):
            continue
        if os.path.splitext(name)[1].lower() not in media_extensions:
            continue
        try:
            modified = os.stat(full_path).st_mtime_ns
        except OSError:
            continue
        if name not in before_state or modified != before_state[name]:
            new_files.append(full_path)
    if not new_files:
        raise FileNotFoundError("yt-dlp tidak menghasilkan file media baru yang valid di out_dir")

    new_files.sort(key=lambda item: os.path.getmtime(item), reverse=True)
    downloaded_file = new_files[0]
    sz_bytes = os.path.getsize(downloaded_file)

    if on_progress:
        on_progress({"stage": "completed", "pct": 100, "msg": f"Unduhan sukses: {downloaded_file}"})

    return {
        "status": "ok",
        "file_path": downloaded_file,
        "size_bytes": sz_bytes
    }

def cmd_media(args):
    """Subcommand media CLI handler."""
    try:
        res = download_media(
            url=args.url,
            out_dir=args.out,
            audio_only=bool(args.audio_only),
            max_height=int(args.max_height or 480),
            name_prefix=args.name,
            section=getattr(args, "section", "") or ""
        )
        downloaded_file = res["file_path"]
        sz_mb = res["size_bytes"] / (1024 * 1024)
        print(f"\n  ✓ Unduhan sukses: {downloaded_file} ({sz_mb:.2f} MB)")
        print(f"FILE_PATH={downloaded_file}")
        return 0
    except Exception as e:
        print(f"[!] Gagal mengunduh media: {e}", file=sys.stderr)
        return 1

# ==============================================================================
# 3. STOCK SUBCOMMAND (PEXELS / PIXABAY STOK VISUAL)
# ==============================================================================
def fetch_pexels_stock(query: str, orientation: str, limit: int, max_height: int, api_key: str) -> List[Dict[str, Any]]:
    """Pencarian video via Pexels API."""
    orient_param = "portrait" if orientation == "portrait" else "landscape"
    params = urllib.parse.urlencode({
        "query": query,
        "orientation": orient_param,
        "per_page": min(limit * 3, 20)
    })
    url = f"https://api.pexels.com/videos/search?{params}"
    headers = {
        "Authorization": api_key,
        "User-Agent": "ContentStudio/2.0"
    }
    req = urllib.request.Request(url, headers=headers)
    with open_request(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    results = []
    for item in data.get("videos", []):
        v_dur = float(item.get("duration", 0.0))
        user_name = item.get("user", {}).get("name", "Pexels Creator")
        page_url = item.get("url", "")

        # Pilih video_file yang paling sesuai dengan max_height dan orientation
        best_file = None
        for vf in item.get("video_files", []):
            w = int(vf.get("width", 0))
            h = int(vf.get("height", 0))
            link = vf.get("link", "")
            if not link:
                continue

            # Periksa orientasi
            if orientation == "portrait" and h < w:
                continue
            if orientation == "landscape" and w < h:
                continue

            if h <= (max_height + 100):
                if best_file is None or h > best_file["height"]:
                    best_file = {"url": link, "width": w, "height": h}

        if best_file:
            results.append({
                "id": str(item.get("id")),
                "provider": "pexels",
                "download_url": best_file["url"],
                "source_url": page_url,
                "credit": f"Pexels / {user_name}",
                "duration": v_dur,
                "width": best_file["width"],
                "height": best_file["height"]
            })
            if len(results) >= limit:
                break
    return results

def fetch_pixabay_stock(query: str, orientation: str, limit: int, max_height: int, api_key: str) -> List[Dict[str, Any]]:
    """Pencarian video via Pixabay API."""
    params = urllib.parse.urlencode({
        "key": api_key,
        "q": query,
        "per_page": min(limit * 3, 20),
        "video_type": "film"
    })
    url = f"https://pixabay.com/api/videos/?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "ContentStudio/2.0"})
    with open_request(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    results = []
    for item in data.get("hits", []):
        v_dur = float(item.get("duration", 0.0))
        user_name = item.get("user", "Pixabay Creator")
        page_url = item.get("pageURL", "")

        videos_obj = item.get("videos", {})
        # Cari resolusi (medium, large, small)
        best_file = None
        for sz_key in ["medium", "large", "small", "tiny"]:
            vf = videos_obj.get(sz_key)
            if not vf:
                continue
            w = int(vf.get("width", 0))
            h = int(vf.get("height", 0))
            link = vf.get("url", "")
            if not link:
                continue

            if orientation == "portrait" and h < w:
                continue
            if orientation == "landscape" and w < h:
                continue

            if h <= (max_height + 100):
                if best_file is None or h > best_file["height"]:
                    best_file = {"url": link, "width": w, "height": h}

        if best_file:
            results.append({
                "id": str(item.get("id")),
                "provider": "pixabay",
                "download_url": best_file["url"],
                "source_url": page_url,
                "credit": f"Pixabay / {user_name}",
                "duration": v_dur,
                "width": best_file["width"],
                "height": best_file["height"]
            })
            if len(results) >= limit:
                break
    return results

def cmd_stock(args):
    query = args.query
    out_dir = resolve_path(args.out)
    orientation = (args.orientation or "portrait").lower()
    limit = int(args.limit or 3)
    max_height = int(args.max_height or 1080)
    provider = (args.provider or "auto").lower()

    if not check_storage(out_dir, required_gb=1.0):
        return 1

    pexels_key = get_env_key("PEXELS_API_KEY")
    pixabay_key = get_env_key("PIXABAY_API_KEY")

    if not pexels_key and not pixabay_key:
        print("[!] Kunci API stok visual belum disetel.", file=sys.stderr)
        print("    Silakan isi PEXELS_API_KEY atau PIXABAY_API_KEY di /data/user/0/com.agy/files/ContentStudio/.env", file=sys.stderr)
        return 1

    chosen_provider = provider
    if chosen_provider == "auto":
        chosen_provider = "pexels" if pexels_key else "pixabay"

    if chosen_provider == "pexels" and not pexels_key:
        print("[!] PEXELS_API_KEY belum disetel di .env.", file=sys.stderr)
        return 1
    if chosen_provider == "pixabay" and not pixabay_key:
        print("[!] PIXABAY_API_KEY belum disetel di .env.", file=sys.stderr)
        return 1

    print(f"[*] Mencari video stok ({chosen_provider}) untuk: '{query}' ({orientation}, max {max_height}p)...")
    try:
        if chosen_provider == "pexels":
            items = fetch_pexels_stock(query, orientation, limit, max_height, pexels_key)
        else:
            items = fetch_pixabay_stock(query, orientation, limit, max_height, pixabay_key)
    except Exception as e:
        print(f"[!] Gagal mencari video stok: {e}", file=sys.stderr)
        return 1

    if not items:
        print(f"[!] Tidak ada video stok yang cocok untuk kueri '{query}' dengan orientasi {orientation}.", file=sys.stderr)
        return 0

    manifest_videos = []
    for idx, item in enumerate(items, 1):
        target_name = f"stock_{idx:02d}.mp4"
        target_path = os.path.join(out_dir, target_name)
        print(f"  -> Mengunduh [{idx}/{len(items)}]: {item['credit']} ({item['width']}x{item['height']}, {item['duration']:.1f}s)...")
        try:
            req = urllib.request.Request(item["download_url"], headers={"User-Agent": "ContentStudio/2.0"})
            with open_request(req, timeout=30) as resp, open(target_path, "wb") as f:
                f.write(resp.read())
            sz_mb = os.path.getsize(target_path) / (1024 * 1024)
            print(f"     ✓ Tersimpan: {target_name} ({sz_mb:.2f} MB)")
            manifest_videos.append({
                "file": target_name,
                "path": target_path,
                "source_url": item["source_url"],
                "credit": item["credit"],
                "duration": item["duration"],
                "width": item["width"],
                "height": item["height"]
            })
        except Exception as e:
            print(f"[!] Gagal mengunduh {target_name}: {e}", file=sys.stderr)

    manifest_file = os.path.join(out_dir, "stock_manifest.json")
    manifest_data = {
        "query": query,
        "provider": chosen_provider,
        "orientation": orientation,
        "count": len(manifest_videos),
        "videos": manifest_videos
    }
    with open(manifest_file, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2, ensure_ascii=False)

    print(f"\n[*] Manifest stok berhasil disimpan di: {manifest_file}")
    return 0

# ==============================================================================
# ==============================================================================
# IN-PROCESS AUTO-HUNTER (CLI AGENT TOOL)
# ==============================================================================

def hunt_media(
    query: str,
    media_type: str = "clip",
    duration: float = 6.0,
    out_dir: Optional[str] = None,
    tag: Optional[str] = None
) -> Dict[str, Any]:
    """
    Berburu bahan media secara in-process via yt-dlp:
    - clip: cari ytsearch5:<query>, non-live 15s-20m, potong durasi detik pada heatmap tertinggi / ~35% durasi.
    - meme: cek cache library.json; jika tidak ada, unduh ytsearch5:<query> meme clip (<=30s) ke assets/memes/<slug>.mp4.
    - sfx: cek cache library.json; jika tidak ada, unduh ytsearch5:<query> sound effect (<=15s) ke assets/sfx/<slug>.mp3.
    """
    media_type = media_type.lower().strip()
    if media_type not in {"clip", "meme", "sfx"}:
        media_type = "clip"

    # 1. Cek cache library.json untuk meme dan sfx
    if media_type in {"meme", "sfx"}:
        try:
            from engine.assets import load_library
            lib = load_library()
            q_clean = query.lower()
            q_tokens = [w for w in re.split(r"[^a-zA-Z0-9]+", q_clean) if len(w) > 2]
            for a in lib.get("assets", []):
                if a.get("type") == media_type:
                    a_name = a.get("name", "").lower()
                    a_tags = [t.lower() for t in a.get("tags", [])]
                    if any(tok in a_name or tok in a_tags for tok in q_tokens):
                        full_p = os.path.join(get_root_dir(), a.get("path", ""))
                        if os.path.exists(full_p):
                            return {
                                "status": "ok",
                                "cached": True,
                                "path": full_p,
                                "type": media_type,
                                "title": a.get("name", query),
                                "message": f"Ditemukan di cache bank aset: {os.path.basename(full_p)}"
                            }
        except Exception:
            pass

    # 2. Tentukan direktori penyimpanan
    if not out_dir:
        if media_type == "meme":
            out_dir = os.path.join(get_root_dir(), "assets", "memes")
        elif media_type == "sfx":
            out_dir = os.path.join(get_root_dir(), "assets", "sfx")
        else:
            out_dir = os.path.join(get_root_dir(), "inbox")

    out_dir = resolve_path(out_dir)
    os.makedirs(out_dir, exist_ok=True)

    if not HAS_YT_DLP:
        raise RuntimeError("Pustaka yt-dlp tidak tersedia di environment.")

    # 3. Kueri pencarian YouTube
    if media_type == "clip":
        search_term = f"ytsearch5:{query}"
    elif media_type == "meme":
        search_term = f"ytsearch5:{query} meme clip"
    else:
        search_term = f"ytsearch5:{query} sound effect"

    print(f"[*] Berburu media [{media_type.upper()}]: '{search_term}'...")

    try:
        proxy_url = get_ytdlp_proxy_url()
    except Exception as exc:
        return {"status": "error", "message": "Proxy egress media tidak tersedia: " + redact_egress_secret(exc)[:200]}

    try:
        proxy_url = get_ytdlp_proxy_url()
    except Exception as exc:
        return {"status": "error", "message": "Proxy egress media tidak tersedia: " + redact_egress_secret(exc)[:200]}

    search_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": False,
        "skip_download": True,
        "ffmpeg_location": get_ffmpeg_bin(),
        "proxy": proxy_url,
        "socket_timeout": 30,
        "enable_file_urls": False,
    }

    with yt_dlp.YoutubeDL(search_opts) as ydl:
        try:
            info = ydl.extract_info(search_term, download=False)
        except Exception as e:
            return {"status": "error", "message": "Pencarian media gagal: " + redact_egress_secret(e)[:240]}

    entries = info.get("entries") or []
    if not entries:
        return {"status": "error", "message": f"Tidak ada media yang ditemukan untuk '{query}'."}

    # 4. Filter entry yang cocok
    target_entry = None
    for ent in entries:
        if not ent:
            continue
        if ent.get("is_live"):
            continue
        d = float(ent.get("duration") or 0.0)
        if media_type == "clip":
            if 15.0 <= d <= 1200.0:
                target_entry = ent
                break
        elif media_type == "meme":
            if 0.5 <= d <= 15.0:
                target_entry = ent
                break
        elif media_type == "sfx":
            if 0.5 <= d <= 6.0:
                target_entry = ent
                break

    if not target_entry:
        non_live = [e for e in entries if e and not e.get("is_live") and float(e.get("duration") or 0.0) > 0.0]
        if non_live:
            target_entry = min(non_live, key=lambda e: float(e.get("duration") or 999999.0))
        else:
            return {"status": "error", "message": f"Tidak ada video non-live yang sesuai untuk '{query}'."}

    video_url = target_entry.get("webpage_url") or target_entry.get("url") or f"https://www.youtube.com/watch?v={target_entry.get('id')}"
    title = target_entry.get("title") or query
    tot_dur = float(target_entry.get("duration") or 60.0)

    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", title.lower())[:30].strip("_")
    if not slug:
        slug = f"hunt_{media_type}_{int(time.time())}"

    # 5. Hitung rentang detik
    section_str = ""
    if media_type == "clip":
        start_sec = 0.0
        heatmaps = target_entry.get("heatmap") or []
        if heatmaps and isinstance(heatmaps, list):
            try:
                best_hm = max(heatmaps, key=lambda x: x.get("value", 0))
                start_sec = float(best_hm.get("start_time", 0.0))
            except Exception:
                start_sec = max(0.0, tot_dur * 0.35)
        else:
            start_sec = max(0.0, tot_dur * 0.35)

        end_sec = min(start_sec + duration, tot_dur)
        section_str = f"{start_sec:.1f}-{end_sec:.1f}"

    is_audio = (media_type == "sfx")
    max_h = 1080 if media_type in {"clip", "meme"} else 480

    dl_res = download_media(
        url=video_url,
        out_dir=out_dir,
        audio_only=is_audio,
        max_height=max_h,
        name_prefix=slug,
        section=section_str
    )

    downloaded_file = dl_res.get("file_path") or ""

    if media_type in {"meme", "sfx"}:
        try:
            from engine.assets import scan_assets_library
            scan_assets_library()
        except Exception:
            pass

    return {
        "status": "ok",
        "cached": False,
        "type": media_type,
        "title": title,
        "path": downloaded_file,
        "duration": duration if media_type == "clip" else tot_dur,
        "section": section_str
    }

# ==============================================================================
# MAIN ROUTER
# ==============================================================================
def main():
    parser = argparse.ArgumentParser(description="ContentStudio Media & Stock Fetcher (engine/fetch.py)")
    subparsers = parser.add_subparsers(dest="subcommand", required=True)

    # channel
    p_chan = subparsers.add_parser("channel", help="Ekstraksi metadata channel/playlist tanpa download")
    p_chan.add_argument("url", help="URL channel, playlist, atau kueri pencarian YouTube")
    p_chan.add_argument("--limit", type=int, default=8, help="Maksimal video yang didaftarkan (default 8)")
    p_chan.add_argument("--out", required=True, help="Path output file list.json")
    p_chan.add_argument("--sort", choices=["latest", "popular"], default="latest", help="Pengurutan (default latest)")
    p_chan.add_argument("--max-dur", type=float, default=0.0, help="Filter durasi maksimal video dalam detik")
    p_chan.set_defaults(func=cmd_channel)

    # media
    p_med = subparsers.add_parser("media", help="Download 1 video referensi atau audio viral")
    p_med.add_argument("url", help="URL video/audio")
    p_med.add_argument("--out", required=True, help="Direktori penyimpanan hasil unduhan")
    p_med.add_argument("--audio-only", action="store_true", help="Hanya unduh audio (mp3)")
    p_med.add_argument("--max-height", type=int, default=480, help="Maksimal tinggi video pixel (default 480p)")
    p_med.add_argument("--name", default="", help="Nama prefix file hasil unduhan")
    p_med.add_argument("--section", default="", help="Potong rentang detik tertentu saja (contoh: '00:01:10-00:01:20' atau '70-80')")
    p_med.set_defaults(func=cmd_media)

    # stock
    p_stk = subparsers.add_parser("stock", help="Download video stok bebas royalti (Pexels / Pixabay)")
    p_stk.add_argument("query", help="Kueri pencarian stok (misal: 'forest rain', 'cinematic coffee')")
    p_stk.add_argument("--out", required=True, help="Direktori penyimpanan video stok")
    p_stk.add_argument("--orientation", choices=["portrait", "landscape"], default="portrait", help="Orientasi (default portrait)")
    p_stk.add_argument("--limit", type=int, default=3, help="Jumlah video yang diunduh (default 3)")
    p_stk.add_argument("--max-height", type=int, default=1080, help="Maksimal tinggi video pixel (default 1080p)")
    p_stk.add_argument("--provider", choices=["auto", "pexels", "pixabay"], default="auto", help="Pilihan penyedia (default auto)")
    p_stk.set_defaults(func=cmd_stock)

    args = parser.parse_args()
    return args.func(args)

if __name__ == "__main__":
    sys.exit(main() or 0)
