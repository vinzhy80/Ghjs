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
import subprocess
import urllib.request
import urllib.parse
import urllib.error
import ipaddress
import socket
import http.client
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

def _resolve_public_http_target(url: str):
    """Validate an HTTP(S) destination and return one pinned public IP.

    DNS is resolved immediately before connection; the connection handler uses
    that exact IP while retaining the original Host header and TLS hostname.
    Redirects are validated and resolved independently.
    """
    parsed = urllib.parse.urlsplit(str(url or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("URL harus berupa HTTP(S) dengan hostname yang valid")
    if parsed.username or parsed.password:
        raise ValueError("URL dengan kredensial tertanam tidak diizinkan")
    try:
        explicit_port = parsed.port
        port = explicit_port if explicit_port is not None else (443 if parsed.scheme == "https" else 80)
    except ValueError as exc:
        raise ValueError("Port URL tidak valid") from exc
    if not 1 <= port <= 65535:
        raise ValueError("Port URL tidak valid")

    host = parsed.hostname.rstrip(".").lower()
    if "%" in host or host == "localhost" or host.endswith((
        ".localhost", ".local", ".internal", ".test", ".invalid", ".home.arpa"
    )):
        raise ValueError("Host lokal/internal tidak diizinkan")

    try:
        addresses = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise ValueError(f"Host URL tidak dapat di-resolve: {host}") from exc
        addresses = []
        for info in infos:
            try:
                addresses.append(ipaddress.ip_address(info[4][0].split("%", 1)[0]))
            except (ValueError, IndexError, TypeError):
                continue

    if not addresses or any(not address.is_global for address in addresses):
        raise ValueError("URL menuju alamat IP non-publik tidak diizinkan")
    return parsed, str(addresses[0])


def _validate_public_http_url(url: str):
    """Reject local/private destinations and malformed/non-HTTP URLs."""
    return _resolve_public_http_target(url)[0]


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host, *, pinned_ip: str, **kwargs):
        self._pinned_ip = pinned_ip
        super().__init__(host, **kwargs)

    def connect(self):
        self.sock = socket.create_connection(
            (self._pinned_ip, self.port),
            self.timeout,
            self.source_address,
        )
        if self._tunnel_host:
            self._tunnel()


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host, *, pinned_ip: str, **kwargs):
        self._pinned_ip = pinned_ip
        super().__init__(host, **kwargs)

    def connect(self):
        sock = socket.create_connection(
            (self._pinned_ip, self.port),
            self.timeout,
            self.source_address,
        )
        if self._tunnel_host:
            self.sock = sock
            self._tunnel()
            sock = self.sock
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


class _PinnedHTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, req):
        _parsed, pinned_ip = _resolve_public_http_target(req.full_url)
        return self.do_open(
            lambda host, **kwargs: _PinnedHTTPConnection(host, pinned_ip=pinned_ip, **kwargs),
            req,
        )


class _PinnedHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        _parsed, pinned_ip = _resolve_public_http_target(req.full_url)
        return self.do_open(
            lambda host, **kwargs: _PinnedHTTPSConnection(
                host,
                pinned_ip=pinned_ip,
                context=self._context,
                **kwargs,
            ),
            req,
        )


class _PublicRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _resolve_public_http_target(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _safe_urlopen(request, timeout: float):
    """Open only public HTTP(S) targets; disable proxies and pin each resolved IP."""
    request_url = request.full_url if isinstance(request, urllib.request.Request) else str(request)
    parsed = urllib.parse.urlsplit(request_url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("URL harus berupa HTTP(S) yang valid")
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _PublicRedirectHandler(),
        _PinnedHTTPHandler(),
        _PinnedHTTPSHandler(),
    )
    return opener.open(request, timeout=timeout)


def resolve_url(url: str, timeout: float = 8.0) -> str:
    """Resolve known public short links without following unvalidated redirects."""
    if not url or not isinstance(url, str):
        return url
    url = url.strip()
    parsed = _validate_public_http_url(url)
    host = (parsed.hostname or "").rstrip(".").lower()
    redirect_hosts = (
        "fb.watch", "facebook.com", "vt.tiktok.com", "vm.tiktok.com",
        "bit.ly", "t.co", "youtu.be",
    )
    if not any(host == domain or host.endswith("." + domain) for domain in redirect_hosts):
        return url

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    try:
        req = urllib.request.Request(url, headers=headers, method="HEAD")
        with _safe_urlopen(req, timeout=timeout) as response:
            final_url = response.geturl()
            if final_url and final_url != url:
                _validate_public_http_url(final_url)
                return final_url
    except ValueError:
        raise
    except Exception:
        try:
            req = urllib.request.Request(url, headers={**headers, "Range": "bytes=0-1024"})
            with _safe_urlopen(req, timeout=timeout) as response:
                final_url = response.geturl()
                if final_url and final_url != url:
                    _validate_public_http_url(final_url)
                    return final_url
        except ValueError:
            raise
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
    """
    Ekstraksi metadata channel/playlist/video YouTube TANPA mengunduh video
    (0 byte), memakai proses `yt-dlp` dengan timeout tegas (maks 20 detik).
    Dipakai Tier 0 oleh otak chat sebelum LLM menebak isi channel/video.
    """
    result: Dict[str, Any] = {
        "status": "error", "kind": youtube_url_kind(url), "url": url,
        "title": "", "author": "", "items": [], "count": 0, "error": "",
    }
    clean_url = (url or "").strip()
    if not clean_url:
        result["error"] = "URL kosong"
        return result
    if not clean_url.startswith(("http://", "https://")):
        result["error"] = "URL bukan http(s) yang valid"
        return result

    try:
        clean_url = resolve_url(clean_url, timeout=min(8.0, timeout / 2))
    except ValueError as exc:
        result["error"] = str(exc)
        return result
    except Exception:
        pass
    result["url"] = clean_url
    result["kind"] = youtube_url_kind(clean_url)

    fetch_count = max(int(limit or 8) * 3, 20)
    binary = shutil.which("yt-dlp") or ""
    if not binary:
        result["error"] = "Binary yt-dlp tidak tersedia di environment"
        return result

    cmd = [binary, "--flat-playlist", "--dump-single-json",
           "--playlist-end", str(fetch_count), "--no-warnings",
           "--socket-timeout", str(int(max(5, timeout / 2))), clean_url]
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True, timeout=max(5.0, min(20.0, timeout)))
    except subprocess.TimeoutExpired:
        result["error"] = f"yt-dlp timeout {int(max(5.0, min(20.0, timeout)))} detik"
        return result
    except Exception as exc:
        result["error"] = f"Gagal menjalankan yt-dlp: {exc}"[:200]
        return result
    if proc.returncode != 0 or not (proc.stdout or "").strip():
        result["error"] = ((proc.stderr or proc.stdout or "").strip()[-240:] or
                           f"yt-dlp keluar dengan kode {proc.returncode}")
        return result
    try:
        raw_data = json.loads(proc.stdout)
    except Exception as exc:
        result["error"] = f"JSON yt-dlp tidak valid: {exc}"[:200]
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
        with _safe_urlopen(req, timeout=max(5.0, min(20.0, timeout))) as resp:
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
    url = args.url
    out_file = resolve_path(args.out)
    limit = int(args.limit or 8)
    sort_mode = (args.sort or "latest").lower()
    max_dur = float(args.max_dur or 0.0)

    print(f"[*] Mengekstrak metadata channel/playlist: {url}")
    print(f"  - Limit: {limit} item | Sort: {sort_mode} | Max Dur: {max_dur or 'unlimited'}s")

    fetch_count = max(limit * 3, 20)
    raw_data = None

    if HAS_YT_DLP:
        ydl_opts = {
            "extract_flat": True,
            "playlist_items": f"1-{fetch_count}",
            "quiet": True,
            "no_warnings": True,
        }
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                raw_data = ydl.extract_info(url, download=False)
        except Exception:
            raw_data = None

    if raw_data is None:
        cmd = [
            "yt-dlp",
            "--flat-playlist",
            "--dump-single-json",
            "--playlist-end", str(fetch_count),
            "--no-warnings",
            url
        ]
        try:
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
            raw_data = json.loads(res.stdout)
        except subprocess.CalledProcessError as e:
            print(f"[!] yt-dlp gagal mengambil metadata: {e.stderr}", file=sys.stderr)
            return 1
        except Exception as e:
            print(f"[!] Gagal mengurai JSON metadata: {e}", file=sys.stderr)
            return 1

    entries = raw_data.get("entries", [])
    if not entries and raw_data.get("id"):
        # Single video URL
        entries = [raw_data]

    parsed_items = []
    for entry in entries:
        if not entry:
            continue
        v_id = entry.get("id") or ""
        v_title = entry.get("title") or "Untitled"
        v_dur = entry.get("duration")
        v_views = entry.get("view_count")
        v_url = entry.get("url") or entry.get("webpage_url") or f"https://www.youtube.com/watch?v={v_id}"
        v_ts = entry.get("timestamp") or 0

        # Filter durasi (berguna untuk filter Shorts/Reels)
        if max_dur > 0 and v_dur is not None and v_dur > max_dur:
            continue

        parsed_items.append({
            "id": v_id,
            "title": v_title,
            "duration": v_dur,
            "duration_str": format_duration(v_dur),
            "view_count": v_views,
            "view_count_str": format_views(v_views),
            "url": v_url,
            "timestamp": v_ts
        })

    # Sorting
    if sort_mode == "popular":
        parsed_items.sort(key=lambda x: (x["view_count"] or 0), reverse=True)
    else:
        # Default latest: pertahankan urutan atau sort timestamp jika ada
        if any(x["timestamp"] for x in parsed_items):
            parsed_items.sort(key=lambda x: (x["timestamp"] or 0), reverse=True)

    result_items = parsed_items[:limit]

    # Simpan hasil ke JSON
    os.makedirs(os.path.dirname(out_file), exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(result_items, f, indent=2, ensure_ascii=False)

    print(f"\n[*] Metadata tersimpan di: {out_file}")
    print(f"\n{'#':<4} {'DURASI':<9} {'VIEWS':<9} {'JUDUL':<45} {'URL'}")
    print("-" * 95)
    for idx, item in enumerate(result_items, 1):
        t_trunc = item["title"][:42] + "..." if len(item["title"]) > 45 else item["title"]
        print(f"#{idx:<3} {item['duration_str']:<9} {item['view_count_str']:<9} {t_trunc:<45} {item['url']}")
    print("-" * 95)
    print(f"Total: {len(result_items)} video terdaftar (0 byte video diunduh).\n")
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
    Unduh satu aset ke direktori kerja terisolasi, validasi file baru, lalu
    pindahkan hasil final secara atomik. Tidak pernah mengembalikan file lama.
    """
    import uuid

    url = resolve_url(url)
    parsed_url = urllib.parse.urlsplit(url or "")
    if (
        parsed_url.scheme not in ("http", "https")
        or not parsed_url.hostname
        or parsed_url.username
        or parsed_url.password
    ):
        raise ValueError("URL media harus berupa HTTP(S) yang valid")

    out_dir = resolve_path(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    if not check_storage(out_dir, required_gb=1.0):
        raise RuntimeError(f"Storage di {out_dir} tidak cukup (butuh >= 1.0 GB)")

    try:
        max_height = max(144, min(int(max_height or 480), 2160))
    except (TypeError, ValueError):
        max_height = 480

    safe_prefix = re.sub(r"[^A-Za-z0-9._-]+", "_", str(name_prefix or "")).strip("._-")
    safe_prefix = safe_prefix[:80]
    out_tmpl = f"{safe_prefix}.%(ext)s" if safe_prefix else "%(title)s.%(ext)s"

    job_id = uuid.uuid4().hex
    job_dir = os.path.join(out_dir, f".cs-download-{job_id}")
    os.makedirs(job_dir, exist_ok=False)
    out_pattern = os.path.join(job_dir, out_tmpl)

    ffmpeg_loc = get_ffmpeg_bin()
    if os.path.isfile(ffmpeg_loc):
        ffmpeg_loc = os.path.dirname(ffmpeg_loc)

    s_raw, e_raw, s_sec, e_sec = (None, None, None, None)
    if section:
        s_raw, e_raw, s_sec, e_sec = parse_section_arg(section)
        print(f"  - Memotong section spesifik: {s_raw} s/d {e_raw} ({e_sec - s_sec:.1f} detik)")

    max_download_bytes = 512 * 1024 * 1024

    def _downloaded_files() -> List[str]:
        found: List[str] = []
        for entry in os.scandir(job_dir):
            if not entry.is_file(follow_symlinks=False):
                continue
            name = entry.name.lower()
            if name.startswith(".") or name.endswith((".part", ".ytdl", ".tmp")):
                continue
            try:
                if entry.stat(follow_symlinks=False).st_size > 0:
                    found.append(entry.path)
            except OSError:
                continue
        return found

    def _clear_job_files() -> None:
        for entry in os.scandir(job_dir):
            try:
                if entry.is_dir(follow_symlinks=False):
                    shutil.rmtree(entry.path, ignore_errors=True)
                else:
                    os.unlink(entry.path)
            except OSError:
                pass

    try:
        download_success = False
        err_message = ""

        if HAS_YT_DLP:
            print("[*] Menggunakan pustaka in-process yt_dlp...")
            ydl_opts: Dict[str, Any] = {
                "outtmpl": out_pattern,
                "no_warnings": True,
                "noplaylist": True,
                "ffmpeg_location": ffmpeg_loc,
                "socket_timeout": 20,
                "retries": 3,
                "fragment_retries": 3,
                "file_access_retries": 2,
                "max_filesize": max_download_bytes,
            }

            if section and s_sec is not None and e_sec is not None:
                try:
                    from yt_dlp.utils import download_range_func
                    ydl_opts["download_ranges"] = download_range_func(None, [(s_sec, e_sec)])
                    ydl_opts["force_keyframes_at_cuts"] = True
                except Exception as exc:
                    raise RuntimeError(f"Gagal menyiapkan pemotongan media: {exc}") from exc

            if audio_only:
                ydl_opts["format"] = "bestaudio/best"
                ydl_opts["postprocessors"] = [{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }]
            else:
                ydl_opts["format"] = (
                    f"bestvideo[height<={max_height}]+bestaudio/"
                    f"best[height<={max_height}]/best"
                )
                ydl_opts["merge_output_format"] = "mp4"

            if on_progress:
                def _progress_hook(data):
                    if data.get("status") == "downloading":
                        total = data.get("total_bytes") or data.get("total_bytes_estimate") or 0
                        downloaded = data.get("downloaded_bytes") or 0
                        pct = int((downloaded / total) * 100) if total > 0 else 50
                        on_progress({
                            "stage": "downloading",
                            "pct": pct,
                            "msg": f"Downloading: {pct}%",
                        })
                    elif data.get("status") == "finished":
                        on_progress({
                            "stage": "processing",
                            "pct": 95,
                            "msg": "Pemrosesan media...",
                        })
                ydl_opts["progress_hooks"] = [_progress_hook]

            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])
                if not _downloaded_files():
                    raise RuntimeError("yt-dlp selesai tanpa menghasilkan file media")
                download_success = True
            except Exception as exc:
                err_message = str(exc)
                print(f"[!] in-process yt_dlp gagal ({exc}), mencoba fallback CLI...")
                _clear_job_files()

        if not download_success:
            print("[*] Menggunakan binary CLI yt-dlp fallback...")
            cmd = [
                "yt-dlp", "--no-warnings", "--no-playlist",
                "--socket-timeout", "20",
                "--retries", "3",
                "--fragment-retries", "3",
                "--max-filesize", "512M",
                "-o", out_pattern,
                "--ffmpeg-location", ffmpeg_loc,
            ]

            if section and s_raw and e_raw:
                cmd.extend([
                    "--download-sections", f"*{s_raw}-{e_raw}",
                    "--force-keyframes-at-cuts",
                ])

            if audio_only:
                cmd.extend(["-x", "--audio-format", "mp3", "--audio-quality", "192K"])
            else:
                format_spec = (
                    f"bestvideo[height<={max_height}]+bestaudio/"
                    f"best[height<={max_height}]/best"
                )
                cmd.extend(["-f", format_spec, "--merge-output-format", "mp4"])

            cmd.append(url)
            try:
                subprocess.run(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    check=True,
                    timeout=1800,
                )
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError("Unduhan melewati batas waktu 30 menit") from exc
            except subprocess.CalledProcessError as exc:
                detail = (exc.stderr or err_message or "yt-dlp gagal").strip()
                raise RuntimeError(f"Gagal mengunduh media via CLI: {detail[-500:]}") from exc
            except OSError as exc:
                raise RuntimeError(f"Binary yt-dlp tidak dapat dijalankan: {exc}") from exc

        candidates = _downloaded_files()
        if not candidates:
            raise FileNotFoundError("Unduhan selesai tetapi tidak menghasilkan file baru yang valid")

        if audio_only:
            preferred = [p for p in candidates if os.path.splitext(p)[1].lower() == ".mp3"]
        else:
            preferred = [p for p in candidates if os.path.splitext(p)[1].lower() == ".mp4"]
        downloaded_file = max(preferred or candidates, key=os.path.getmtime)

        stem, ext = os.path.splitext(os.path.basename(downloaded_file))
        final_name = f"{stem}_{job_id[:8]}{ext}"
        final_path = os.path.join(out_dir, final_name)
        os.replace(downloaded_file, final_path)
        size_bytes = os.path.getsize(final_path)
        if size_bytes > max_download_bytes:
            try:
                os.unlink(final_path)
            except OSError:
                pass
            raise RuntimeError("File unduhan melampaui batas maksimum 512 MiB setelah pemrosesan")

        if on_progress:
            on_progress({
                "stage": "completed",
                "pct": 100,
                "msg": f"Unduhan sukses: {final_path}",
            })

        return {
            "status": "ok",
            "file_path": final_path,
            "size_bytes": size_bytes,
        }
    finally:
        shutil.rmtree(job_dir, ignore_errors=True)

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
    with _safe_urlopen(req, timeout=15) as resp:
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
    with _safe_urlopen(req, timeout=15) as resp:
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
            with _safe_urlopen(req, timeout=30) as resp, open(target_path, "wb") as f:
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

    search_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": False,
        "skip_download": True,
        "ffmpeg_location": get_ffmpeg_bin()
    }

    with yt_dlp.YoutubeDL(search_opts) as ydl:
        try:
            info = ydl.extract_info(search_term, download=False)
        except Exception as e:
            return {"status": "error", "message": f"Pencarian media gagal: {e}"}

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
