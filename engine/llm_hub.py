#!/usr/bin/env python3
"""
ContentStudio Unified Multi-Engine Agent Hub (V3.7)

Satu pintu untuk 12 provider gratis:
- Smart Auto Router berbasis tugas (task_router)
- Zero-loss context handoff (context_manager)
- Live quota tracking (usage_tracker)
- Multimodal native: Gemini inlineData & OpenAI-compatible image_url
- CLI agent Antigravity/Cline menerima blok [SESSION HANDOFF]
- Auto-fallback saat 429/402/503/timeout, dengan [META] ke stderr
"""

import os
import sys

# Cegah engine/ membayangi modul stdlib 'operator' saat dijalankan langsung.
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if sys.path and sys.path[0] == _SCRIPT_DIR:
    sys.path.pop(0)
_ROOT_DIR = os.path.dirname(_SCRIPT_DIR)
if _ROOT_DIR not in sys.path:
    sys.path.append(_ROOT_DIR)


import base64
import http.client
import json
import mimetypes
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, List, Optional, Tuple


from engine import context_manager as cm
from engine import provider_config as pc
from engine import task_router as tr
from engine import usage_tracker as ut

IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".heic")
VIDEO_EXTENSIONS = (".mp4", ".mov", ".mkv", ".webm", ".avi")
MAX_LOOP = 12
MAX_IMAGE_BYTES = 6 * 1024 * 1024
RESIZE_TARGET_BYTES = 1_500_000

# Batas tegas Mode Auto: maksimal kandidat & detik per kandidat agar tidak
# pernah mencari model tanpa henti.
AUTO_MAX_CANDIDATES = 4
AUTO_PROBE_TIMEOUT_SECONDS = 20

# Reset stream in-band: penanda ini mengalir melalui stdout (urutan terjamin
# terhadap delta) sehingga bridge mengosongkan teks parsial sesi sebelum
# jawaban fallback dikirim.
STREAM_RESET_MARKER = "\x1e[RESET]\x1e"

# Tier 0: deteksi URL nyata sebelum LLM menebak isi channel/video/artikel.
URL_PATTERN = re.compile(r"https?://[^\s<>\"')\]]+", re.IGNORECASE)
YOUTUBE_HOST_HINTS = ("youtube.com", "youtu.be")
PREFETCH_URL_LIMIT = 4
PREFETCH_STAGE_TIMEOUT_SECONDS = 20
PREFETCH_SUMMARY_TIMEOUT_SECONDS = 30
PREFETCH_RAW_COMPRESS_THRESHOLD = 6000


class HubError(Exception):
    def __init__(self, status: int, message: str, provider: str = "", retry_after: int = 0):
        super().__init__(message)
        self.status = int(status or 0)
        self.provider = provider
        self.retry_after = int(retry_after or 0)


def _emit_think(message: str) -> None:
    try:
        print(f"[THINK] {message}", file=sys.stderr, flush=True)
    except Exception:
        pass


def _emit_step(message: str) -> None:
    try:
        print(f"[STEP] {message}", file=sys.stderr, flush=True)
    except Exception:
        pass


def _ensure_agent_ytdlp_ready(
    token_reader: Optional[Callable[[], Optional[str]]] = None,
    connection_factory: Optional[Callable[..., Any]] = None,
) -> str:
    """Install yt-dlp through the authenticated local Bridge before an agent search.

    The Bridge owns updater execution and verifies the downloaded executable after
    its installer process exits. The one-shot fd-3 credential remains in the shared
    operator module cache and is never copied into environment variables or child argv.
    """
    home = os.path.expanduser(os.environ.get("HOME") or "~")
    ytdlp_path = os.path.join(home, ".cache", "bin", "yt-dlp")
    if os.path.isfile(ytdlp_path) and os.access(ytdlp_path, os.X_OK):
        return ytdlp_path

    if token_reader is None:
        main_module = sys.modules.get("__main__")
        candidate = getattr(main_module, "_read_bridge_cli_token", None)
        token_reader = candidate if callable(candidate) else None
    if token_reader is None:
        raise RuntimeError("Kanal autentikasi Bridge tidak tersedia untuk menyiapkan yt-dlp.")
    token = token_reader()
    if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
        raise RuntimeError("Kanal autentikasi Bridge tidak tersedia untuk menyiapkan yt-dlp.")

    raw_port = os.environ.get("BRIDGE_PORT") or os.environ.get("PORT") or "18950"
    try:
        port = int(raw_port)
    except (TypeError, ValueError) as exc:
        raise RuntimeError("Port Bridge lokal tidak valid.") from exc
    if not 1 <= port <= 65535:
        raise RuntimeError("Port Bridge lokal tidak valid.")

    factory = connection_factory or http.client.HTTPConnection
    connection = factory("127.0.0.1", port, timeout=100)
    try:
        connection.request(
            "POST",
            "/media/update-ytdlp",
            body=b"",
            headers={
                "Authorization": "Bearer " + token,
                "Content-Length": "0",
            },
        )
        response = connection.getresponse()
        payload = response.read(64 * 1024 + 1)
        if len(payload) > 64 * 1024 or response.status != 200:
            raise RuntimeError("Bridge gagal menyiapkan yt-dlp; pembaruan dibatalkan.")
    except (OSError, http.client.HTTPException) as exc:
        raise RuntimeError("Bridge lokal tidak dapat menyiapkan yt-dlp.") from exc
    finally:
        try:
            connection.close()
        except Exception:
            pass

    try:
        result = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("Respons pembaruan yt-dlp dari Bridge tidak valid.") from exc
    if not isinstance(result, dict) or result.get("status") != "ok":
        raise RuntimeError("Bridge tidak mengonfirmasi pembaruan yt-dlp.")
    version = str(result.get("version") or "")
    if not re.fullmatch(r"\d{4}\.\d{2}\.\d{2}(?:\.\d+)?", version):
        raise RuntimeError("Bridge tidak mengonfirmasi versi yt-dlp yang valid.")
    if not os.path.isfile(ytdlp_path) or not os.access(ytdlp_path, os.X_OK):
        raise RuntimeError("Binary yt-dlp tidak tersedia setelah pembaruan Bridge.")
    return ytdlp_path


def _emit_meta(meta: Dict[str, Any]) -> None:
    try:
        print("[META] " + json.dumps(meta, ensure_ascii=False), file=sys.stderr, flush=True)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Multimodal helpers
# ---------------------------------------------------------------------------

def _ffmpeg_bin() -> Optional[str]:
    env_bin = os.environ.get("FFMPEG_BIN")
    if env_bin and os.path.exists(env_bin):
        return env_bin
    found = shutil.which("ffmpeg")
    if found:
        return found
    candidates = [
        os.path.join(os.path.expanduser("~"), ".cache", "bin", "ffmpeg"),
        "/data/user/0/com.agy/files/usr/bin/ffmpeg",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return None


def _resize_image(path: str) -> str:
    """Kompres gambar sebelum batas payload diterapkan; output memakai nama unik."""
    if os.path.getsize(path) <= RESIZE_TARGET_BYTES:
        return path
    try:
        from PIL import Image
        img = Image.open(path)
        if max(img.size) > 1600:
            img.thumbnail((1600, 1600))
        out_dir = os.path.join(tempfile.gettempdir(), "contentstudio_vision")
        os.makedirs(out_dir, exist_ok=True)
        fd, out = tempfile.mkstemp(prefix="image_", suffix=".jpg", dir=out_dir)
        os.close(fd)
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        quality = 82
        while quality >= 35:
            img.save(out, "JPEG", quality=quality, optimize=True)
            if os.path.getsize(out) <= RESIZE_TARGET_BYTES:
                return out
            quality -= 8
        return out
    except Exception as exc:
        raise HubError(415, f"Gambar tidak dapat dikompresi untuk analisis: {exc}") from exc


def make_contact_sheet(video_path: str) -> Optional[str]:
    """Buat contact sheet 3x3 dengan output unik agar attachment paralel tidak saling menimpa."""
    ffmpeg = _ffmpeg_bin()
    if not ffmpeg or not os.path.isfile(video_path):
        return None
    out_dir = os.path.join(tempfile.gettempdir(), "contentstudio_vision")
    try:
        os.makedirs(out_dir, exist_ok=True)
        fd, out = tempfile.mkstemp(prefix="video_sheet_", suffix=".jpg", dir=out_dir)
        os.close(fd)
        os.unlink(out)
        vf = "fps=1/2,scale=480:-1:force_original_aspect_ratio=decrease,tile=3x3"
        cmd = [ffmpeg, "-y", "-i", video_path, "-vf", vf, "-frames:v", "1", "-q:v", "3", out]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if proc.returncode == 0 and os.path.isfile(out) and os.path.getsize(out) > 1024:
            return out
        try:
            os.unlink(out)
        except OSError:
            pass
    except Exception:
        return None
    return None


def encode_attachment(path: str) -> Dict[str, Any]:
    """Encode attachment or fail explicitly; never silently drop user-provided content."""
    if not path or not os.path.isfile(path):
        raise HubError(400, "Lampiran tidak ditemukan atau bukan file biasa")
    ext = os.path.splitext(path)[1].lower()
    original_size = os.path.getsize(path)
    if original_size <= 0:
        raise HubError(400, f"Lampiran {os.path.basename(path)} kosong")
    if original_size > 25 * 1024 * 1024:
        raise HubError(413, f"Lampiran {os.path.basename(path)} melebihi batas upload 25 MiB")

    source = path
    frames: List[str] = []
    if ext in VIDEO_EXTENSIONS:
        sheet = make_contact_sheet(path)
        if not sheet:
            raise HubError(415, f"Video {os.path.basename(path)} tidak dapat dianalisis: FFmpeg tidak tersedia atau gagal membuat contact sheet")
        source = _resize_image(sheet)
        frames = [sheet]
        mime = "image/jpeg"
    elif ext in IMAGE_EXTENSIONS:
        source = _resize_image(path)
        mime = mimetypes.guess_type(path)[0] or "image/jpeg"
        if not mime.startswith("image/"):
            raise HubError(415, f"Format gambar {ext or '(tanpa ekstensi)'} tidak didukung")
    else:
        raise HubError(415, f"Format lampiran {ext or '(tanpa ekstensi)'} belum didukung untuk analisis AI")

    if os.path.getsize(source) > MAX_IMAGE_BYTES:
        raise HubError(413, f"Lampiran {os.path.basename(path)} tetap terlalu besar setelah kompresi (maksimum 6 MiB)")
    try:
        with open(source, "rb") as f:
            raw = f.read(MAX_IMAGE_BYTES + 1)
    except OSError as exc:
        raise HubError(400, f"Lampiran {os.path.basename(path)} tidak dapat dibaca: {exc}") from exc
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise HubError(413, f"Lampiran {os.path.basename(path)} gagal memenuhi batas payload 6 MiB")
    b64 = base64.b64encode(raw).decode("ascii")
    return {
        "path": path,
        "source": source,
        "kind": "video" if ext in VIDEO_EXTENSIONS else "image",
        "mime": mime,
        "base64": b64,
        "data_url": f"data:{mime};base64,{b64}",
        "frames": frames,
    }


def prepare_attachments(paths: Optional[List[str]]) -> List[Dict[str, Any]]:
    prepared = []
    for path in paths or []:
        prepared.append(encode_attachment(path))
    return prepared


def build_vision_content(provider: str, text: str, attachments: Optional[List[str]]) -> Dict[str, Any]:
    """Payload visual siap pakai: Gemini inlineData atau OpenAI image_url."""
    prepared = prepare_attachments(attachments)
    images = [p for p in prepared if p.get("base64")]
    if attachments and len(images) != len(attachments):
        raise HubError(400, "Tidak semua lampiran berhasil disiapkan; permintaan AI dibatalkan agar isi lampiran tidak diabaikan")
    if (provider or "").lower() == "gemini":
        parts: List[Dict[str, Any]] = [{"text": text}]
        for item in images:
            parts.append({"inlineData": {"mimeType": item["mime"], "data": item["base64"]}})
        return {"parts": parts, "images": len(images), "prepared": prepared}
    content: List[Dict[str, Any]] = [{"type": "text", "text": text}]
    for item in images:
        content.append({"type": "image_url", "image_url": {"url": item["data_url"]}})
    return {"content": content, "images": len(images), "prepared": prepared}


# ---------------------------------------------------------------------------
# Reasoning extractor
# ---------------------------------------------------------------------------

def extract_reasoning(text: str, reasoning_content: str = "") -> Tuple[str, str]:
    """Pisahkan  (DeepSeek/R1) dari jawaban final."""
    raw = str(text or "")
    thoughts: List[str] = []

    def _capture(match: re.Match) -> str:
        thoughts.append(match.group(1).strip())
        return ""

    clean = re.sub(r"<think(?:ing)?>([\s\S]*?)</think(?:ing)?>", _capture, raw, flags=re.IGNORECASE)
    clean = re.sub(r"<think(?:ing)?>[\s\S]*$", "", clean, flags=re.IGNORECASE)
    clean = re.sub(r"</think(?:ing)?>", "", clean, flags=re.IGNORECASE).strip()
    if reasoning_content and str(reasoning_content).strip():
        thoughts.insert(0, str(reasoning_content).strip())
    return clean.strip(), "\n".join(t for t in thoughts if t)


# ---------------------------------------------------------------------------
# HTTP adapters
# ---------------------------------------------------------------------------

def _headers_for(provider: str, key: str, model: str) -> Dict[str, str]:
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if key and key != "cli":
        if provider == "gemini":
            headers["x-goog-api-key"] = key
        else:
            headers["Authorization"] = f"Bearer {key}"
    if provider == "openrouter":
        headers["HTTP-Referer"] = "https://contentstudio.local"
        headers["X-Title"] = "ContentStudio V3.7"
    return headers


def _endpoint(provider: str, model: str, cfg: Dict[str, Any], stream: bool = False) -> Tuple[str, Dict[str, str]]:
    key = pc.resolve_key(provider, cfg)
    base = pc.resolve_base_url(provider, cfg).rstrip("/")
    headers = _headers_for(provider, key, model)
    if provider == "gemini":
        action = "streamGenerateContent?alt=sse" if stream else "generateContent"
        return f"{base}/models/{model}:{action}", headers
    if not base:
        raise HubError(0, "Base URL provider kosong", provider)
    return f"{base}/chat/completions", headers


def _headers_to_dict(headers: Any) -> Dict[str, str]:
    try:
        return {str(k): str(v) for k, v in headers.items()}
    except Exception:
        return {}


def _raise_for_http(provider: str, exc: "urllib.error.HTTPError") -> None:
    status = int(getattr(exc, "code", 0) or 0)
    retry_after = 0
    try:
        retry_after = int(exc.headers.get("retry-after") or 0)
    except Exception:
        retry_after = 0
    try:
        body = exc.read().decode("utf-8", errors="replace")[:400]
    except Exception:
        body = ""
    raise HubError(status, body or f"HTTP {status}", provider, retry_after)


def _post_json(provider: str, url: str, headers: Dict[str, str],
               payload: Dict[str, Any], timeout: float = 180.0) -> Dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ut.update_from_headers(provider, _headers_to_dict(resp.headers))
            body = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        try:
            ut.update_from_headers(provider, _headers_to_dict(exc.headers))
        except Exception:
            pass
        _raise_for_http(provider, exc)
    except Exception as exc:
        raise HubError(0, f"Koneksi gagal: {exc}", provider)
    try:
        return json.loads(body)
    except Exception:
        raise HubError(0, f"Respons bukan JSON valid: {body[:200]}", provider)


def _raise_if_stream_error(provider: str, event: Dict[str, Any]) -> None:
    """Convert provider error chunks into a real failure, never an empty success."""
    error = event.get("error")
    choices = event.get("choices") or []
    finish_reason = ""
    if isinstance(choices, list) and choices and isinstance(choices[0], dict):
        finish_reason = str(choices[0].get("finish_reason") or "").strip().lower()

    if isinstance(error, dict):
        message = str(error.get("message") or error.get("detail") or "Provider melaporkan error saat streaming.")
        raw_status = error.get("status") or error.get("http_status") or error.get("code")
        try:
            status = int(raw_status)
        except (TypeError, ValueError):
            code = str(raw_status or "").lower()
            status = 429 if "rate" in code or "quota" in code else (
                400 if "invalid" in code or "context" in code else 502
            )
        if status < 400 or status > 599:
            status = 502
        raise HubError(status, message[:500], provider)
    if error:
        raise HubError(502, str(error)[:500], provider)
    if finish_reason == "error":
        raise HubError(502, "Provider mengakhiri stream dengan finish_reason=error tanpa detail.", provider)


def _post_sse(provider: str, url: str, headers: Dict[str, str],
              payload: Dict[str, Any], timeout: float = 300.0,
              terminal_check: Optional[Callable[[Dict[str, Any]], bool]] = None):
    """Baca SSE, teruskan heartbeat provider, dan tolak EOF tanpa terminal event."""
    data = json.dumps(payload).encode("utf-8")
    send_headers = dict(headers)
    send_headers["Accept"] = "text/event-stream"
    req = urllib.request.Request(url, data=data, headers=send_headers, method="POST")
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as exc:
        try:
            ut.update_from_headers(provider, _headers_to_dict(exc.headers))
        except Exception:
            pass
        _raise_for_http(provider, exc)
    except Exception as exc:
        raise HubError(0, f"Koneksi gagal: {exc}", provider)
    with resp:
        try:
            ut.update_from_headers(provider, _headers_to_dict(resp.headers))
        except Exception:
            pass
        ctype = str(resp.headers.get("content-type") or "").lower()
        if "text/event-stream" not in ctype:
            # Some compatible endpoints return a single JSON document even
            # when the caller requested streaming. Preserve that valid path.
            body = resp.read().decode("utf-8", errors="replace")
            try:
                obj = json.loads(body)
            except Exception:
                raise HubError(0, f"Respons streaming tidak valid: {body[:200]}", provider)
            if isinstance(obj, dict):
                _raise_if_stream_error(provider, obj)
                yield obj
            return

        terminal_received = False
        last_heartbeat_at = 0.0
        for raw in resp:
            line = raw.decode("utf-8", errors="replace").strip()
            if not line:
                continue
            if line.startswith(":"):
                # OpenRouter sends SSE comments while a model/provider is still
                # processing. Relay a throttled progress event so Bridge's idle
                # watchdog does not terminate a healthy in-flight generation.
                now = time.monotonic()
                if now - last_heartbeat_at >= 10.0:
                    last_heartbeat_at = now
                    _emit_step(f"{provider} masih memproses respons dari server.")
                continue
            if not line.startswith("data:"):
                continue
            chunk = line[5:].strip()
            if chunk == "[DONE]":
                terminal_received = True
                break
            try:
                obj = json.loads(chunk)
            except Exception:
                continue
            if not isinstance(obj, dict):
                continue

            _raise_if_stream_error(provider, obj)
            is_terminal = bool(terminal_check(obj)) if terminal_check else False
            if is_terminal:
                terminal_received = True
            yield obj
            if is_terminal:
                break

        if not terminal_received:
            raise HubError(
                0,
                "Stream provider terputus sebelum penanda selesai; jawaban tidak lengkap dan dapat dicoba ulang.",
                provider,
            )


class _StreamCleaner:
    """Saring blok penalaran agar tidak bocor ke stdout saat streaming."""

    OPEN = re.compile(r"<think(?:ing)?>", re.IGNORECASE)
    CLOSE = re.compile(r"</think(?:ing)?>", re.IGNORECASE)

    def __init__(self) -> None:
        self.buffer = ""
        self.in_think = False
        self.thoughts: List[str] = []

    def feed(self, text: str) -> str:
        self.buffer += str(text or "")
        out: List[str] = []
        while self.buffer:
            if self.in_think:
                match = self.CLOSE.search(self.buffer)
                if not match:
                    break
                self.thoughts.append(self.buffer[:match.start()])
                self.buffer = self.buffer[match.end():]
                self.in_think = False
                continue
            match = self.OPEN.search(self.buffer)
            if match:
                out.append(self.buffer[:match.start()])
                self.buffer = self.buffer[match.end():]
                self.in_think = True
                continue
            keep = 0
            for size in range(min(len(self.buffer), 10), 0, -1):
                tail = self.buffer[-size:]
                if "<think".startswith(tail) or "<thinking".startswith(tail):
                    keep = size
                    break
            cut = len(self.buffer) - keep
            if cut > 0:
                out.append(self.buffer[:cut])
            self.buffer = self.buffer[cut:] if keep else ""
            break
        return "".join(out)

    def finish(self) -> str:
        if self.in_think:
            self.thoughts.append(self.buffer)
            self.buffer = ""
            return ""
        tail = self.buffer
        self.buffer = ""
        return tail

    def reasoning(self) -> str:
        return "\n".join(t.strip() for t in self.thoughts if t.strip())


def _stream_openai(url: str, headers: Dict[str, str], payload: Dict[str, Any],
                   provider: str, on_delta: Optional[Callable[[str], None]] = None) -> Dict[str, Any]:
    cleaner = _StreamCleaner()
    content_parts: List[str] = []
    reasoning_parts: List[str] = []
    tool_map: Dict[int, Dict[str, Any]] = {}
    tokens = 0
    model = ""

    def emit(chunk: str) -> None:
        if not chunk:
            return
        content_parts.append(chunk)
        if on_delta:
            try:
                on_delta(chunk)
            except Exception:
                pass

    for event in _post_sse(provider, url, headers, payload):
        model = str(event.get("model") or model)
        usage = event.get("usage") or {}
        if usage:
            tokens = int(usage.get("total_tokens") or tokens)
        for choice in event.get("choices") or []:
            delta = choice.get("delta") or choice.get("message") or {}
            reasoning = delta.get("reasoning_content") or delta.get("reasoning")
            if reasoning:
                reasoning_parts.append(str(reasoning))
            text = delta.get("content")
            if isinstance(text, list):
                text = " ".join(str(p.get("text") or "") for p in text if isinstance(p, dict))
            if text:
                emit(cleaner.feed(str(text)))
            for call in delta.get("tool_calls") or []:
                idx = int(call.get("index") or 0)
                slot = tool_map.setdefault(idx, {"id": "", "name": "", "arguments": ""})
                if call.get("id"):
                    slot["id"] = str(call["id"])
                fn = call.get("function") or {}
                if fn.get("name"):
                    slot["name"] = str(fn["name"])
                if fn.get("arguments"):
                    slot["arguments"] += str(fn["arguments"])
    emit(cleaner.finish())
    tool_calls = []
    for idx in sorted(tool_map):
        slot = tool_map[idx]
        try:
            args = json.loads(slot.get("arguments") or "{}")
        except Exception:
            args = {}
        if slot.get("name"):
            tool_calls.append({"id": slot.get("id") or f"call_{idx + 1}",
                               "name": slot["name"], "arguments": args if isinstance(args, dict) else {}})
    return {
        "content": "".join(content_parts).strip(),
        "reasoning": "\n".join(reasoning_parts) + (("\n" + cleaner.reasoning()) if cleaner.reasoning() else ""),
        "tool_calls": tool_calls,
        "tokens": tokens,
        "model": model,
    }


def _gemini_stream_terminal_event(event: Dict[str, Any]) -> bool:
    """Gemini marks a completed candidate with finishReason; CONTINUATION is not terminal."""
    feedback = event.get("promptFeedback") or {}
    if feedback.get("blockReason"):
        return True
    candidates = event.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        return False
    reasons = []
    for candidate in candidates:
        if not isinstance(candidate, dict):
            return False
        reason = str(candidate.get("finishReason") or "").strip().upper()
        if not reason or reason == "CONTINUATION":
            return False
        reasons.append(reason)
    return bool(reasons)


def _stream_gemini(url: str, headers: Dict[str, str], payload: Dict[str, Any],
                   on_delta: Optional[Callable[[str], None]] = None) -> Dict[str, Any]:
    cleaner = _StreamCleaner()
    content_parts: List[str] = []
    tool_calls: List[Dict[str, Any]] = []
    tokens = 0
    model = ""

    def emit(chunk: str) -> None:
        if not chunk:
            return
        content_parts.append(chunk)
        if on_delta:
            try:
                on_delta(chunk)
            except Exception:
                pass

    for event in _post_sse(
        "gemini", url, headers, payload,
        terminal_check=_gemini_stream_terminal_event,
    ):
        block_reason = str((event.get("promptFeedback") or {}).get("blockReason") or "").strip()
        if block_reason:
            raise HubError(400, f"Gemini memblokir permintaan: {block_reason}", "gemini")
        usage = event.get("usageMetadata") or {}
        if usage:
            tokens = int(usage.get("totalTokenCount") or tokens)
        for cand in event.get("candidates") or []:
            model = str(cand.get("modelVersion") or model)
            for part in ((cand.get("content") or {}).get("parts") or []):
                if isinstance(part.get("text"), str):
                    emit(cleaner.feed(part["text"]))
                fc = part.get("functionCall")
                if isinstance(fc, dict):
                    tool_calls.append({
                        "id": f"gemini_{len(tool_calls) + 1}",
                        "name": fc.get("name", ""),
                        "arguments": fc.get("args") if isinstance(fc.get("args"), dict) else {},
                    })
    emit(cleaner.finish())
    return {
        "content": "".join(content_parts).strip(),
        "reasoning": cleaner.reasoning(),
        "tool_calls": tool_calls,
        "tokens": tokens,
        "model": model,
    }


def _parse_gemini_response(data: Dict[str, Any]) -> Dict[str, Any]:
    candidates = data.get("candidates") or []
    cand = candidates[0] if candidates else {}
    parts = ((cand.get("content") or {}).get("parts") or [])
    texts, tool_calls = [], []
    for part in parts:
        if isinstance(part.get("text"), str):
            texts.append(part["text"])
        fc = part.get("functionCall")
        if isinstance(fc, dict):
            tool_calls.append({
                "id": f"gemini_{len(tool_calls) + 1}",
                "name": fc.get("name", ""),
                "arguments": fc.get("args") if isinstance(fc.get("args"), dict) else {},
            })
    usage = data.get("usageMetadata") or {}
    return {
        "content": "\n".join(texts).strip(),
        "tool_calls": tool_calls,
        "tokens": int(usage.get("totalTokenCount") or 0),
        "model": str(cand.get("modelVersion") or ""),
    }


def _parse_openai_response(data: Dict[str, Any]) -> Dict[str, Any]:
    choices = data.get("choices") or []
    msg = (choices[0].get("message") if choices else {}) or {}
    content = msg.get("content") or ""
    if isinstance(content, list):
        content = " ".join(str(p.get("text") or "") for p in content if isinstance(p, dict))
    reasoning = msg.get("reasoning_content") or msg.get("reasoning") or ""
    tool_calls = []
    for tc in msg.get("tool_calls") or []:
        fn = tc.get("function") or {}
        raw_args = fn.get("arguments")
        args: Dict[str, Any] = {}
        if isinstance(raw_args, dict):
            args = raw_args
        elif isinstance(raw_args, str):
            try:
                args = json.loads(raw_args)
            except Exception:
                args = {}
        tool_calls.append({"id": tc.get("id") or f"call_{len(tool_calls) + 1}",
                           "name": fn.get("name", ""), "arguments": args})
    usage = data.get("usage") or {}
    return {
        "content": str(content),
        "reasoning": str(reasoning),
        "tool_calls": tool_calls,
        "tokens": int(usage.get("total_tokens") or 0),
        "model": str(data.get("model") or ""),
    }


def _base_system_prompt(mode: str = "director") -> str:
    mode_line = {
        "director": "Mode SUTRADARA: pimpin produksi dari naskah sampai render.",
        "scriptwriter": "Mode PENULIS NASKAH: fokus naskah, hook, pacing.",
        "researcher": "Mode PENELITI: fokus riset, referensi, dan kurasi bahan.",
        "fast": "Mode CEPAT: jawab dan eksekusi seefisien mungkin.",
    }.get(mode, "Mode SUTRADARA.")
    return (
        "Kamu adalah ContentStudio Autonomous AI Agent V3.7, sutradara & produser video.\n"
        f"{mode_line}\n"
        "ATURAN KERAS:\n"
        "1. Dukung short & long-form serta rasio 16:9, 9:16, 1:1, 4:5.\n"
        "2. Jangan menyuruh user klik manual; gunakan tool untuk mengeksekusi.\n"
        "3. Progres hanya ke stderr lewat marker [STEP]/[THINK]; jawaban utama bersih.\n"
        "4. Bahasa Indonesia ringkas, langsung ke inti, tanpa filler.\n"
        "5. Jangan membaca ulang seluruh proyek dari nol bila konteks handoff sudah tersedia.\n"
    )


TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {"type": "function", "function": {
        "name": "analyze_youtube_url",
        "description": ("Ambil metadata NYATA channel/playlist/video YouTube (judul, views, "
                        "durasi) tanpa mengunduh video. Wajib dipakai sebelum menganalisis "
                        "channel/video; jangan menebak isinya."),
        "parameters": {"type": "object", "properties": {
            "url": {"type": "string", "description": "URL channel (@handle), playlist, atau video YouTube."},
            "limit": {"type": "integer", "description": "Jumlah video terbaru yang dibaca (default 8)."}},
            "required": ["url"]}}},
    {"type": "function", "function": {
        "name": "search_stock_media",
        "description": "Cari footage/foto/audio stok bebas royalti nyata (Wikimedia/Pexels/Pixabay/yt-dlp).",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "Kata kunci media, contoh: 'forest rain cinematic'."},
            "media_type": {"type": "string", "description": "'video', 'photo', atau 'audio' (default video)."},
            "limit": {"type": "integer", "description": "Jumlah hasil maksimal (default 6)."}},
            "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "inspect_media_file",
        "description": ("Probe file media lokal via ffprobe (resolusi, durasi, rasio, codec) "
                        "sebelum dipakai QA atau render."),
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "Path file media (relatif root proyek atau absolut)."}},
            "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "workspace_read_write_artifact",
        "description": ("Baca/tulis artefak kerja proyek aktif (riset.md, naskah.md, "
                        "storyboard.json). Tanpa 'content' berarti baca, dengan 'content' berarti tulis."),
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "Satu nama file di root workspace (contoh: riset.md, naskah.md, storyboard.json); path absolut dan subdirektori ditolak."},
            "content": {"type": "string", "description": "Isi teks lengkap. Kosongkan untuk membaca."}},
            "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "run_studio_cli",
        "description": "Menjalankan Master CLI ContentStudio untuk project, channel, template, script, scene, voice generate/master, audio/BGM, media assign, render, publish, DNA, dan memory.",
        "parameters": {"type": "object", "properties": {
            "args": {"type": "array", "items": {"type": "string"},
                     "description": "Argumen CLI, contoh: ['project','create','--name','demo']"}},
            "required": ["args"]}}},
]


def _gemini_tools(schemas: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    decls = []
    for schema in schemas:
        fn = schema.get("function") or {}
        decls.append({"name": fn.get("name"), "description": fn.get("description"),
                      "parameters": fn.get("parameters")})
    return [{"functionDeclarations": decls}]


ARTIFACT_MAX_BYTES = 2 * 1024 * 1024
ARTIFACT_MAX_READ_CHARS = 12_000
ARTIFACT_MAX_NAME_LENGTH = 128
ARTIFACT_RESERVED_WORKSPACES = {"_attachments"}
ARTIFACT_RESERVED_FILENAMES = {"project.json"}


def _artifact_workspace_name(workspace: str) -> str:
    """Resolve one workspace directory name; never accept a caller-supplied path."""
    name = str(workspace or "").strip()
    if not name:
        try:
            from engine.operator import load_session
            name = str(load_session().get("active_workspace") or "default").strip()
        except Exception:
            name = "default"

    if (
        not name
        or name in ({".", ".."} | ARTIFACT_RESERVED_WORKSPACES)
        or len(name) > ARTIFACT_MAX_NAME_LENGTH
        or os.path.isabs(name)
        or "/" in name
        or "\\" in name
        or "\x00" in name
    ):
        raise ValueError("Workspace artefak tidak valid")
    return name


def _artifact_filename(value: Any) -> str:
    """Artifacts are single files in the workspace root, not arbitrary paths."""
    name = str(value or "").strip()
    if (
        not name
        or name in (".", "..")
        or name.casefold() in ARTIFACT_RESERVED_FILENAMES
        or len(name) > ARTIFACT_MAX_NAME_LENGTH
        or os.path.isabs(name)
        or "/" in name
        or "\\" in name
        or "\x00" in name
    ):
        raise ValueError("Path artefak harus berupa satu nama file di root workspace")
    return name


def _open_artifact_workspace(workspace: str) -> Tuple[int, str]:
    """Open a pinned workspace directory without following a workspace symlink."""
    from engine.runtime import get_workspaces_dir

    nofollow = getattr(os, "O_NOFOLLOW", 0)
    directory = getattr(os, "O_DIRECTORY", 0)
    if not nofollow or not directory or not getattr(os, "supports_dir_fd", None):
        raise OSError("Filesystem tidak mendukung akses workspace yang aman")

    name = _artifact_workspace_name(workspace)
    base = os.path.abspath(os.fspath(get_workspaces_dir()))
    flags = os.O_RDONLY | directory | nofollow | getattr(os, "O_CLOEXEC", 0)
    root_fd = os.open(base, flags)
    try:
        workspace_fd = os.open(name, flags, dir_fd=root_fd)
    finally:
        os.close(root_fd)

    if not stat.S_ISDIR(os.fstat(workspace_fd).st_mode):
        os.close(workspace_fd)
        raise OSError("Workspace bukan direktori yang valid")
    return workspace_fd, name


def _read_workspace_artifact(workspace_fd: int, filename: str) -> str:
    flags = (
        os.O_RDONLY
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NONBLOCK", 0)
    )
    fd = os.open(filename, flags, dir_fd=workspace_fd)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError("Artefak bukan file biasa")
        with os.fdopen(fd, "r", encoding="utf-8") as stream:
            fd = -1
            content = stream.read(ARTIFACT_MAX_READ_CHARS + 1)
    finally:
        if fd >= 0:
            os.close(fd)

    if len(content) > ARTIFACT_MAX_READ_CHARS:
        return content[:ARTIFACT_MAX_READ_CHARS] + "\n... [TERPOTONG]"
    return content


def _write_workspace_artifact(workspace_fd: int, filename: str, content: str) -> None:
    data = str(content).encode("utf-8")
    if len(data) > ARTIFACT_MAX_BYTES:
        raise ValueError("Artefak melebihi batas 2 MiB")

    try:
        existing = os.stat(filename, dir_fd=workspace_fd, follow_symlinks=False)
    except FileNotFoundError:
        existing = None
    if existing is not None and not stat.S_ISREG(existing.st_mode):
        raise OSError("Target artefak bukan file biasa; symlink dan direktori ditolak")

    temp_name = f".artifact-{secrets.token_hex(16)}.tmp"
    flags = (
        os.O_WRONLY
        | os.O_CREAT
        | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_CLOEXEC", 0)
    )
    temp_fd = os.open(temp_name, flags, 0o600, dir_fd=workspace_fd)
    try:
        with os.fdopen(temp_fd, "wb") as stream:
            temp_fd = -1
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())

        # renameat replaces the directory entry itself; it never follows a
        # destination symlink. The pinned directory FD prevents path re-resolution.
        os.replace(
            temp_name,
            filename,
            src_dir_fd=workspace_fd,
            dst_dir_fd=workspace_fd,
        )
        temp_name = ""
        os.fsync(workspace_fd)
    finally:
        if temp_fd >= 0:
            os.close(temp_fd)
        if temp_name:
            try:
                os.unlink(temp_name, dir_fd=workspace_fd)
            except FileNotFoundError:
                pass


def _execute_tool(name: str, args: Dict[str, Any], workspace: str = "") -> str:
    """Eksekusi tool nyata (fetch/media/inspect/artefak/CLI) dengan [STEP] live."""
    try:
        if name == "analyze_youtube_url":
            from engine.fetch import analyze_youtube_url
            url = str(args.get("url") or "").strip()
            _emit_step("Mengambil data channel/video YouTube...")
            data = analyze_youtube_url(url, int(args.get("limit") or 8),
                                       timeout=PREFETCH_STAGE_TIMEOUT_SECONDS)
            if data.get("status") != "ok":
                _emit_step(f"Gagal mengambil data YouTube: {str(data.get('error'))[:160]}")
                return (f"[ERR] Fetch YouTube gagal untuk {url}: {data.get('error')}. "
                        "Jangan mengarang isi channel/video.")
            lines = [f"URL: {data.get('url')}", f"Jenis: {data.get('kind')}",
                     f"Judul: {data.get('title') or '-'}",
                     f"Pemilik: {data.get('author') or '-'}",
                     f"Total item terbaca: {data.get('count')}"]
            for idx, item in enumerate(data.get("items") or [], 1):
                lines.append(f"{idx}. {item.get('title')} | {item.get('duration_str')} | "
                             f"{item.get('view_count_str')} | {item.get('url')}")
            _emit_step(f"YouTube terbaca: {data.get('count')} item")
            return "\n".join(lines)

        if name == "search_stock_media":
            from engine.media_fetcher import search_media
            query = str(args.get("query") or "").strip()
            media_type = str(args.get("media_type") or "video")
            if media_type == "video":
                _emit_step("Memastikan yt-dlp siap melalui Bridge lokal...")
                _ensure_agent_ytdlp_ready()
            _emit_step(f"Mencari stok media: {query[:60]}")
            items = search_media(query, media_type, int(args.get("limit") or 6))
            if not items:
                return f"[ERR] Tidak ada media stok yang cocok untuk '{query}'."
            lines = [f"Ditemukan {len(items)} media stok untuk '{query}':"]
            for idx, item in enumerate(items, 1):
                lines.append(f"{idx}. {item.get('title') or item.get('name') or '-'} | "
                             f"{item.get('credit') or item.get('source') or '-'} | "
                             f"{item.get('url') or item.get('path') or '-'}")
            _emit_step(f"Stok media ditemukan: {len(items)} hasil")
            return "\n".join(lines)

        if name == "inspect_media_file":
            from engine.inspect import inspect_media
            path = str(args.get("path") or "").strip()
            _emit_step(f"Memeriksa media: {os.path.basename(path) or path}")
            data = inspect_media(path)
            if data.get("status") != "ok":
                return f"[ERR] Probe media gagal: {data.get('error')}"
            return json.dumps(data, ensure_ascii=False)[:4000]

        if name == "workspace_read_write_artifact":
            filename = _artifact_filename(args.get("path"))
            content = args.get("content")
            workspace_fd, workspace_name = _open_artifact_workspace(workspace)
            try:
                if content is None:
                    text = _read_workspace_artifact(workspace_fd, filename)
                    _emit_step(f"Membaca artefak: {filename}")
                    return text

                content_text = str(content)
                _write_workspace_artifact(workspace_fd, filename, content_text)
                _emit_step(f"Menyimpan artefak: {filename}")
                return (
                    f"[OK] Artefak tersimpan di workspace {workspace_name}: "
                    f"{filename} ({len(content_text)} karakter)"
                )
            finally:
                os.close(workspace_fd)

        from engine.operator import execute_local_tool, load_session
        _emit_step(f"Menjalankan tool: {name}")
        return execute_local_tool(name, args, load_session())
    except Exception as exc:
        _emit_step(f"Tool {name} gagal: {str(exc)[:160]}")
        return f"[ERR] Tool {name} gagal: {exc}"


# ---------------------------------------------------------------------------
# Tier 0: prefetch URL nyata sebelum LLM menebak
# ---------------------------------------------------------------------------

def _detect_urls(text: str) -> List[str]:
    urls: List[str] = []
    seen = set()
    for match in URL_PATTERN.finditer(text or ""):
        url = match.group(0).rstrip(".,;:!?")
        if url and url not in seen:
            seen.add(url)
            urls.append(url)
    return urls[:PREFETCH_URL_LIMIT]


def _format_youtube_data(data: Dict[str, Any]) -> str:
    lines = [f"URL: {data.get('url')}", f"Jenis: {data.get('kind')}",
             f"Judul: {data.get('title') or '-'}",
             f"Pemilik: {data.get('author') or '-'}",
             f"Total item terbaca: {data.get('count')}"]
    for idx, item in enumerate(data.get("items") or [], 1):
        lines.append(f"{idx}. {item.get('title')} | durasi {item.get('duration_str')} | "
                     f"{item.get('view_count_str')} views | {item.get('url')}")
    return "\n".join(lines)


def _summarize_research_brief(raw: str, cfg: Dict[str, Any]) -> Tuple[str, str]:
    """Peras data mentah panjang via provider GRATIS (Tier 1/2) jadi brief bersih."""
    instruction = (
        "Kamu perangkum riset. Ringkas DATA MENTAH berikut menjadi brief riset padat "
        "berbahasa Indonesia (maks 350 kata) berisi: nama channel/sumber, pola judul, "
        "tema dominan, perkiraan performa (views), dan 5 insight siap pakai. "
        "HANYA gunakan fakta di data; jangan mengarang.\n\nDATA MENTAH:\n"
    )
    for pid in ("groq", "cerebras", "gemini", "openrouter"):
        try:
            if not pc.is_configured(pid, cfg):
                continue
            models = pc.provider_models(pid, cfg)
            mid = str((models[0] if models else {}).get("id") or "")
            if not mid:
                continue
            _emit_step(f"Menyusun brief riset via {pid} ({mid})...")
            res = direct_chat(
                pid, mid, {"system": "Perangkum riset faktual, ringkas, tanpa mengarang."},
                instruction + raw[:24000], tools=False, max_tokens=900, cfg=cfg,
                request_timeout=PREFETCH_SUMMARY_TIMEOUT_SECONDS,
            )
            brief = str(res.get("content") or "").strip()
            if brief:
                return brief, f"{pid}/{mid}"
        except Exception as exc:
            _emit_think(f"Gagal menyusun brief via {pid}: {str(exc)[:120]}")
    return "", ""


def _prefetch_url_context(user_prompt: str, cfg: Dict[str, Any]) -> Tuple[str, List[str]]:
    """Tier 0: ambil data NYATA dari URL YouTube/artikel + brief riset + steps."""
    urls = _detect_urls(user_prompt)
    if not urls:
        return "", []

    steps: List[str] = []
    blocks: List[str] = []
    raw_parts: List[str] = []
    source_notes: List[str] = []

    for url in urls:
        lowered = url.lower()
        if any(hint in lowered for hint in YOUTUBE_HOST_HINTS):
            _emit_step("Mengambil data channel/video YouTube...")
            try:
                from engine.fetch import analyze_youtube_url
                data = analyze_youtube_url(url, limit=8,
                                           timeout=PREFETCH_STAGE_TIMEOUT_SECONDS)
            except Exception as exc:
                data = {"status": "error", "error": str(exc)[:200]}
            if data.get("status") == "ok":
                detail = _format_youtube_data(data)
                blocks.append(f"[DATA YOUTUBE NYATA]\n{detail}")
                raw_parts.append(detail)
                source_notes.append(
                    f"- YouTube {url}: {data.get('count')} video terbaca "
                    f"(judul channel: {data.get('title') or '-'})")
                steps.append(f"analyze_youtube_url: {data.get('count')} item - {url}")
                _emit_step(f"YouTube terbaca: {data.get('count')} item")
            else:
                err = str(data.get("error") or "gagal tanpa alasan")[:220]
                blocks.append(
                    f"[FETCH YOUTUBE GAGAL] URL: {url}\nAlasan: {err}\n"
                    "DILARANG mengarang isi channel/video ini; sampaikan kegagalan fetch "
                    "dan minta URL/konfirmasi lain bila perlu."
                )
                steps.append(f"analyze_youtube_url: gagal - {err[:120]}")
                _emit_step(f"Gagal mengambil data YouTube: {err[:140]}")
        else:
            _emit_step("Mengambil isi artikel web...")
            try:
                from engine.fetch import fetch_web_article
                data = fetch_web_article(url, timeout=PREFETCH_STAGE_TIMEOUT_SECONDS)
            except Exception as exc:
                data = {"status": "error", "error": str(exc)[:200]}
            if data.get("status") == "ok":
                detail = (f"URL: {data.get('url')}\nJudul: {data.get('title') or '-'}\n"
                          f"Isi:\n{str(data.get('text') or '')[:8000]}")
                blocks.append(f"[DATA ARTIKEL NYATA]\n{detail}")
                raw_parts.append(detail)
                source_notes.append(
                    f"- Artikel {url}: {len(str(data.get('text') or ''))} karakter "
                    f"(judul: {data.get('title') or '-'})")
                steps.append(f"fetch_web_article: {url}")
                _emit_step("Artikel terbaca")
            else:
                err = str(data.get("error") or "gagal tanpa alasan")[:220]
                blocks.append(
                    f"[FETCH ARTIKEL GAGAL] URL: {url}\nAlasan: {err}\n"
                    "DILARANG mengarang isi artikel; sampaikan kegagalan fetch."
                )
                steps.append(f"fetch_web_article: gagal - {err[:120]}")
                _emit_step(f"Gagal mengambil artikel: {err[:140]}")

    if not blocks:
        return "", steps

    _emit_step("Menyusun brief riset...")
    raw = "\n\n".join(raw_parts)
    brief = ""
    if len(raw) > PREFETCH_RAW_COMPRESS_THRESHOLD:
        brief, used_by = _summarize_research_brief(raw, cfg)
        if brief:
            steps.append(f"summarize_research_brief: {used_by}")
            _emit_step(f"Brief riset siap dari {used_by}")
        else:
            raw = raw[:PREFETCH_RAW_COMPRESS_THRESHOLD] + "\n... [DATA MENTAH TERPOTONG]"
            _emit_step("Brief otomatis gagal, pakai data mentah terpotong")

    failures = [b for b in blocks if "GAGAL]" in b]
    if brief:
        # Data panjang sudah diperas: model berat hanya menerima brief + daftar
        # sumber ringkas, bukan data mentah penuh.
        parts = list(failures)
        if source_notes:
            parts.append("[DAFTAR SUMBER TERBACA]\n" + "\n".join(source_notes))
        parts.append("[BRIEF RISET TERPERAS]\n" + brief)
        context = "[KONTEKS RISET NYATA DARI TOOL (Tier 0)]\n" + "\n\n".join(parts)
    else:
        context = "[KONTEKS RISET NYATA DARI TOOL (Tier 0)]\n" + "\n\n".join(blocks)
    context += ("\n\nGunakan data di atas sebagai fakta utama. Jangan menebak angka, "
                "judul, atau isi yang tidak ada di data; bila fetch gagal, katakan gagal.")
    return context, steps


def _model_supports_reasoning_effort(
    provider: str, model: str, cfg: Optional[Dict[str, Any]] = None
) -> bool:
    """Return True only when the selected model's config proves reasoning support."""
    try:
        model_info = pc.get_model(provider, model, cfg or {})
    except Exception:
        return False
    if not isinstance(model_info, dict):
        return False
    capabilities = model_info.get("capabilities")
    return bool(isinstance(capabilities, dict) and capabilities.get("reasoning") is True)


def direct_chat(provider: str, model: str, handoff: Dict[str, Any], user_prompt: str,
                attachments: Optional[List[str]] = None, effort: str = "medium",
                max_tokens: int = 4096, tools: bool = True,
                on_delta: Optional[Callable[[str], None]] = None,
                cfg: Optional[Dict[str, Any]] = None,
                workspace: str = "",
                request_timeout: float = 180.0) -> Dict[str, Any]:
    """Satu panggilan Direct API lengkap dengan loop tool-calling (maks 12)."""
    cfg = cfg or pc.load_config()
    provider = (provider or "").lower()
    base_messages = list(handoff.get("messages") or [])
    system = str(handoff.get("system") or "")

    if provider == "gemini":
        vision = build_vision_content("gemini", user_prompt, attachments)
        contents = list(handoff.get("contents") or [])
        contents.append({"role": "user", "parts": vision["parts"]})
        payload: Dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system}]} if system else None,
            "contents": contents,
            "generationConfig": {"temperature": 0.7, "maxOutputTokens": max_tokens},
        }
        if tools:
            payload["tools"] = _gemini_tools(TOOL_SCHEMAS)
    else:
        vision = build_vision_content("openai", user_prompt, attachments)
        messages = [{"role": "system", "content": system}] if system else []
        messages.extend(base_messages)
        messages.append({"role": "user", "content": vision["content"] if vision["images"] else user_prompt})
        payload = {"model": model, "messages": messages, "temperature": 0.7, "max_tokens": max_tokens}
        if tools:
            payload["tools"] = TOOL_SCHEMAS
            payload["tool_choice"] = "auto"

    if effort in ("low", "medium", "high"):
        if provider == "gemini":
            # Model Gemini 3.x/4.x aktif: aktifkan thinking untuk semua model
            # kecuali keluarga flash-lite (utility cepat).
            if "lite" not in model:
                payload.setdefault("generationConfig", {})["thinkingConfig"] = {
                    "thinkingBudget": {"low": 1024, "medium": 4096, "high": 8192}[effort]
                }
        elif _model_supports_reasoning_effort(provider, model, cfg):
            # Reasoning is an optional model capability, not a universal
            # OpenAI-compatible parameter. Do not send unsupported fields.
            payload["reasoning_effort"] = effort

    steps: List[str] = []
    total_tokens = 0
    final_text = ""
    streamed_all: List[str] = []
    loop_messages = payload.get("messages")
    loop_contents = payload.get("contents")
    use_stream = on_delta is not None

    for iteration in range(MAX_LOOP):
        if use_stream:
            url, headers = _endpoint(provider, model, cfg, stream=True)
            if provider == "gemini":
                parsed = _stream_gemini(url, headers, payload, on_delta=on_delta)
            else:
                payload["stream"] = True
                parsed = _stream_openai(url, headers, payload, provider, on_delta=on_delta)
        else:
            url, headers = _endpoint(provider, model, cfg)
            data = _post_json(provider, url, headers, payload,
                               timeout=request_timeout)
            if provider == "gemini":
                parsed = _parse_gemini_response(data)
            else:
                parsed = _parse_openai_response(data)
        total_tokens += int(parsed.get("tokens") or 0)
        if use_stream and parsed.get("content"):
            streamed_all.append(str(parsed["content"]))
        clean, thought = extract_reasoning(parsed.get("content") or "", parsed.get("reasoning") or "")
        if thought:
            for line in thought.splitlines()[:6]:
                if line.strip():
                    _emit_think(line.strip()[:220])
        if clean:
            final_text = clean
        calls = parsed.get("tool_calls") or []
        if not calls:
            break
        # Catat tool_call assistant + hasil tool.
        if provider == "gemini":
            loop_contents.append({"role": "model", "parts": [
                {"functionCall": {"name": c["name"], "args": c["arguments"]}} for c in calls
            ]})
            for call in calls:
                output = _execute_tool(call["name"], call["arguments"] or {}, workspace=workspace)
                steps.append(f"{call['name']}: {str(output)[:160]}")
                loop_contents.append({"role": "user", "parts": [
                    {"functionResponse": {"name": call["name"], "response": {"result": str(output)[:4000]}}}
                ]})
            payload["contents"] = loop_contents
        else:
            assistant_msg: Dict[str, Any] = {"role": "assistant", "content": clean or None,
                                             "tool_calls": [
                                                 {"id": c["id"], "type": "function",
                                                  "function": {"name": c["name"],
                                                               "arguments": json.dumps(c["arguments"])}}
                                                 for c in calls]}
            loop_messages.append(assistant_msg)
            for call in calls:
                output = _execute_tool(call["name"], call["arguments"] or {}, workspace=workspace)
                steps.append(f"{call['name']}: {str(output)[:160]}")
                loop_messages.append({"role": "tool", "tool_call_id": call["id"],
                                      "name": call["name"], "content": str(output)[:6000]})
            payload["messages"] = loop_messages
        if iteration == MAX_LOOP - 1:
            final_text = final_text or "Batas langkah tool tercapai. Lanjutkan dengan instruksi berikutnya."

    if use_stream and streamed_all:
        final_text = "\n".join(part.strip() for part in streamed_all if part.strip()).strip()
    if on_delta and not use_stream and final_text:
        on_delta(final_text)
    return {
        "content": final_text,
        "tokens": total_tokens,
        "tool_steps": steps,
        "multimodal": bool(vision.get("images")),
        "model": model,
        "provider": provider,
    }


# ---------------------------------------------------------------------------
# CLI agent adapters
# ---------------------------------------------------------------------------

def _cli_binary(provider: str) -> Optional[str]:
    if provider == "antigravity":
        return os.environ.get("ANTIGRAVITY_BIN") or shutil.which("antigravity")
    if provider == "cline":
        return os.environ.get("CLINE_BIN") or shutil.which("cline")
    return None


CLI_HEARTBEAT_SECONDS = 10


def run_cli_agent(provider: str, model: str, handoff_block: str, prompt: str,
                  effort: str = "medium", timeout: int = 900,
                  on_delta: Optional[Callable[[str], None]] = None) -> Dict[str, Any]:
    """Jalankan Antigravity/Cline headless dengan blok handoff dari context_manager.

    Output dibaca STREAMING (bukan capture_output): setiap potongan stdout
    diteruskan ke bridge lewat `on_delta`, dan heartbeat `[THINK]` dikirim setiap
    10 detik selama proses masih hidup. Dengan begitu watchdog bridge tidak
    mematikan agen yang sah hanya karena agen butuh waktu lama tanpa output.
    """
    provider = (provider or "").lower()
    if provider == "antigravity":
        raise HubError(
            403,
            "Antigravity CLI tidak dapat dipanggil dari Content Studio. Gunakan CLI resminya secara langsung.",
            provider,
        )
    if provider not in pc.CLI_PROVIDERS:
        raise HubError(403, f"Integrasi CLI {provider} tidak diaktifkan.", provider)
    binary = _cli_binary(provider)
    if not binary:
        raise HubError(0, f"CLI {provider} tidak ditemukan", provider)
    full_prompt = handoff_block + "\n\n" + prompt if handoff_block else prompt
    if provider == "antigravity":
        args = [binary, "--dangerously-skip-permissions"]
        if model and model not in ("default", "smart-auto"):
            args += ["--model", model]
        if effort in ("low", "medium", "high"):
            args += ["--effort", effort]
        args += ["-p", full_prompt]
    else:
        args = [binary, "--json", "--auto-approve", "true"]
        if model and model not in ("default", "smart-auto"):
            args += ["--model", model]
        args += ["-p", full_prompt]
    _emit_step(f"Menjalankan {provider} headless")
    try:
        proc = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            cwd=_ROOT_DIR,
            env={**os.environ, "PYTHONUNBUFFERED": "1"},
        )
    except FileNotFoundError:
        raise HubError(0, f"Binary {provider} tidak ditemukan", provider)
    except Exception as exc:
        raise HubError(0, f"Gagal menjalankan {provider}: {exc}", provider)

    # Baca kedua pipe secara paralel supaya tidak saling mengunci (deadlock).
    out_chunks: List[str] = []
    err_chunks: List[str] = []

    def _reader(stream: Any, sink: List[str], forward: bool) -> None:
        try:
            for line in iter(stream.readline, ""):
                sink.append(line)
                if forward and on_delta:
                    try:
                        on_delta(line)
                    except Exception:
                        pass
        except Exception:
            pass
        finally:
            try:
                stream.close()
            except Exception:
                pass

    import threading
    readers = [
        threading.Thread(target=_reader, args=(proc.stdout, out_chunks, True), daemon=True),
        threading.Thread(target=_reader, args=(proc.stderr, err_chunks, False), daemon=True),
    ]
    for reader in readers:
        reader.start()

    started = time.time()
    last_heartbeat = started
    _emit_think(f"{provider} mulai bekerja (streaming aktif)")
    while proc.poll() is None:
        elapsed = time.time() - started
        if elapsed > max(1, int(timeout)):
            try:
                proc.kill()
            except Exception:
                pass
            raise HubError(0, f"{provider} timeout {int(timeout)} detik", provider)
        if time.time() - last_heartbeat >= CLI_HEARTBEAT_SECONDS:
            last_heartbeat = time.time()
            _emit_think(f"{provider} masih bekerja ({int(elapsed)} detik, proses hidup)")
        time.sleep(0.3)

    for reader in readers:
        reader.join(timeout=5)
    raw = "".join(out_chunks)
    stderr_text = "".join(err_chunks)
    if proc.returncode != 0:
        raise HubError(proc.returncode, (stderr_text or raw)[-400:], provider)
    if provider == "cline":
        lines = [ln for ln in raw.splitlines() if ln.strip()]
        texts = []
        for line in lines:
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    texts.append(str(obj.get("text") or obj.get("content") or ""))
            except Exception:
                continue
        if texts:
            raw = "\n".join(t for t in texts if t)
    clean, thought = extract_reasoning(raw, stderr_text)
    if thought:
        _emit_think(thought[:220])
    return {"content": clean.strip(), "tokens": 0, "tool_steps": [], "provider": provider,
            "model": model, "multimodal": False}


# ---------------------------------------------------------------------------
# Working memory sync & turn orchestration
# ---------------------------------------------------------------------------

_CONTEXT_PERSISTENCE_WARNING = (
    "Memori sesi gagal disimpan. Jawaban tetap tersedia, tetapi riwayat atau "
    "konteks percakapan mungkin tidak lengkap."
)


def _append_context_persistence_warning(warnings: List[str]) -> None:
    if _CONTEXT_PERSISTENCE_WARNING not in warnings:
        warnings.append(_CONTEXT_PERSISTENCE_WARNING)


def _persist_context_safely(warnings: List[str], writer: Callable[[], Any]) -> bool:
    try:
        writer()
        return True
    except cm.ContextPersistenceError:
        _append_context_persistence_warning(warnings)
        return False


def _sync_working_memory(workspace: str, session_id: Optional[str]) -> bool:
    project = workspace or ""
    patch: Dict[str, Any] = {"active_project": project}
    if project:
        try:
            from engine.runtime import get_workspaces_dir
            ws_dir = os.path.join(get_workspaces_dir(), project)
        except Exception:
            ws_dir = os.path.join(_ROOT_DIR, "workspaces", project)
        project_file = os.path.join(ws_dir, "project.json")
        if os.path.exists(project_file):
            try:
                with open(project_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    patch["aspect_ratio"] = data.get("aspect_ratio") or data.get("ratio") or ""
                    patch["format_scale"] = data.get("format_scale") or ("long" if data.get("long_form") else "")
            except Exception:
                pass
        try:
            from engine.reference_dna import load_reference_dna
            dna = load_reference_dna(project)
            patch["format_scale"] = dna.get("format_scale") or patch.get("format_scale") or ""
            patch["aspect_ratio"] = dna.get("aspect_ratio") or patch.get("aspect_ratio") or ""
        except Exception:
            pass
        mem_file = os.path.join(ws_dir, "memory.json")
        decisions: List[str] = []
        if os.path.exists(mem_file):
            try:
                with open(mem_file, "r", encoding="utf-8") as f:
                    mem = json.load(f)
                if isinstance(mem, list):
                    decisions = [str(m.get("note") or "") for m in mem if isinstance(m, dict)
                                 and str(m.get("category") or "") in ("decision", "rejected", "style")]
            except Exception:
                pass
        # Suntikkan Panduan Workspace (3 blok) agar ikut jadi konteks aktif
        guide_file = os.path.join(ws_dir, "guide.json")
        if os.path.exists(guide_file):
            try:
                with open(guide_file, "r", encoding="utf-8") as f:
                    g = json.load(f)
                if isinstance(g, dict):
                    labels = {
                        "niche": "Niche",
                        "audience": "Target audiens",
                        "format": "Format & rasio",
                        "narration": "Gaya narasi",
                        "banned": "Larangan",
                        "referenceNotes": "Catatan referensi",
                        "referenceAssets": "Aset patokan",
                        "agentPresets": "Preset agen & pipeline",
                    }
                    for key, label in labels.items():
                        val = str(g.get(key) or "").strip()
                        if val:
                            decisions.append(f"Panduan {label}: {val}")
            except Exception:
                pass
        if decisions:
            patch["locked_decisions"] = decisions[-16:]
        report = os.path.join(ws_dir, "assets", "resolve_report.json")
        if os.path.exists(report):
            try:
                with open(report, "r", encoding="utf-8") as f:
                    rep = json.load(f)
                steps = [f"aset scene {r.get('index')} valid ({r.get('worker')})"
                         for r in (rep.get("results") or []) if r.get("status") in ("resolved", "cached")]
                if steps:
                    patch["completed_steps"] = steps
            except Exception:
                pass
    try:
        cm.refresh_working_memory(session_id, project, patch)
        return True
    except cm.ContextPersistenceError:
        return False


def _resolve_route(provider: str, model: Optional[str], effort: str,
                    user_prompt: str, attachments: Optional[List[str]],
                    workspace: str, cfg: Dict[str, Any]) -> Dict[str, Any]:
    provider = (provider or "auto").lower()
    if provider == "antigravity":
        raise HubError(
            403,
            "Integrasi Antigravity CLI dari aplikasi pihak ketiga dinonaktifkan. "
            "Gunakan aplikasi atau CLI resmi Antigravity secara langsung.",
            provider,
        )

    usage_summary = ut.summary()
    profile = tr.classify_task(
        user_prompt, attachments,
        {"active_project": workspace, "aspect_ratio": cfg.get("active_model")},
    )

    def _free_fallback() -> Dict[str, Any]:
        fallback = tr.select_best_route(profile, pc.catalog(cfg), usage_summary)
        if not fallback.get("provider"):
            raise HubError(
                0,
                str(fallback.get("no_provider_reason") or
                    "Tidak ada provider AI gratis yang siap digunakan."),
                provider,
            )
        _emit_think(
            f"Provider {provider} tidak siap; beralih ke "
            f"{fallback.get('provider')}/{fallback.get('model')} melalui Auto Router."
        )
        return fallback

    if provider == "auto":
        route = tr.select_best_route(profile, pc.catalog(cfg), usage_summary)
        if not route.get("provider"):
            raise HubError(
                0,
                str(route.get("no_provider_reason") or
                    "Belum ada provider AI gratis yang siap digunakan."),
                "auto",
            )
        _emit_think(
            f"Mode Auto mendeteksi tugas {route.get('label')} -> memilih "
            f"{route.get('provider')}/{route.get('model')} (model gratis terverifikasi)."
        )
        return route

    if provider not in pc.PROVIDER_IDS:
        raise HubError(0, f"Provider {provider} tidak didukung.", provider)

    configured = pc.is_configured(provider, cfg)
    if not configured:
        if not cfg.get("auto_fallback", True):
            raise HubError(
                0,
                f"Provider {provider} belum dikonfigurasi. Aktifkan fallback otomatis atau konfigurasi provider tersebut.",
                provider,
            )
        return _free_fallback()

    chosen_model = model or (
        cfg.get("active_model")
        if cfg.get("active_provider") == provider and cfg.get("active_model") != "smart-auto"
        else None
    )
    model_info = pc.get_model(provider, chosen_model, cfg)
    if not model_info:
        if not cfg.get("auto_fallback", True):
            raise HubError(0, f"Model yang dipilih untuk provider {provider} tidak tersedia.", provider)
        return _free_fallback()

    return {
        "provider": provider,
        "model": model_info.get("id"),
        "kind": (pc.PROVIDER_META.get(provider) or {}).get("kind", "direct"),
        "configured": configured,
        "task_type": profile["task_type"],
        "label": profile["label"],
        "profile": profile,
        "fallback_chain": [],
    }


def _fallback_chain_for(route: Dict[str, Any], cfg: Dict[str, Any],
                        profile: Dict[str, Any]) -> List[Dict[str, Any]]:
    if not cfg.get("auto_fallback", True):
        return []
    catalog = pc.catalog(cfg)
    selected = tr.select_best_route(profile, catalog, ut.summary())
    chain = []
    for item in selected.get("fallback_chain") or []:
        if item.get("provider") == route.get("provider") and item.get("model") == route.get("model"):
            continue
        chain.append(item)
    return chain


def _probe_candidate(provider: str, cfg: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Cek ketersediaan kandidat secara nyata & terbatas (<= 20 detik) sebelum dipanggil:
    - CLI  : binary ada & benar-benar terautentikasi
    - direct: API key valid & model sudah terverifikasi live
    """
    try:
        if provider in pc.CLI_PROVIDERS:
            status = pc.cli_provider_status(provider)
            if status.get("authenticated"):
                return True, ""
            return False, str(status.get("detail") or f"CLI {provider} belum login")
        if not pc.is_configured(provider, cfg):
            return False, f"{provider} belum punya API Key valid"
        return True, ""
    except Exception as exc:
        return False, f"Gagal memeriksa {provider}: {str(exc)[:120]}"


def _is_retryable(exc: Exception) -> bool:
    if isinstance(exc, HubError):
        return exc.status in (0, 402, 408, 409, 429, 500, 502, 503, 504) or exc.status >= 500
    return isinstance(exc, (TimeoutError, ConnectionError, OSError))


def run_agent_turn(
    user_prompt: str,
    workspace: str = "",
    session_id: Optional[str] = None,
    attachments: Optional[List[str]] = None,
    provider: str = "auto",
    model: Optional[str] = None,
    effort: Optional[str] = None,
    mode: str = "director",
    on_delta: Optional[Callable[[str], None]] = None,
    event_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    """Eksekusi satu giliran agen lewat hub: route → handoff → fallback → record."""
    cfg = pc.load_config()
    effort = (effort or cfg.get("reasoning_effort") or "medium").lower()
    attachments = [a for a in (attachments or []) if a]
    started = time.time()
    context_persistence_warnings: List[str] = []
    if not _sync_working_memory(workspace, session_id):
        _append_context_persistence_warning(context_persistence_warnings)

    # Tier 0: jika pesan memuat URL YouTube/artikel, ambil data NYATA lebih dulu
    # (timer ketat) lalu susun brief riset sebelum model mana pun menebak.
    prefetch_context, prefetch_steps = _prefetch_url_context(user_prompt, cfg)
    if prefetch_context:
        user_prompt = prefetch_context + "\n\n" + user_prompt

    route = _resolve_route(provider, model, effort, user_prompt, attachments, workspace, cfg)
    if not route.get("configured", True) and not cfg.get("auto_fallback", True):
        raise HubError(0, f"Provider {route.get('provider')} belum dikonfigurasi", route.get("provider", ""))

    profile = route.get("profile") or tr.classify_task(user_prompt, attachments)
    chain = _fallback_chain_for(route, cfg, profile)
    candidates = [{"provider": route.get("provider"), "model": route.get("model"),
                   "kind": route.get("kind", "direct")}] + chain
    auto_mode = (provider or "auto").lower() == "auto"
    if auto_mode:
        # Batas percobaan tegas + probe nyata per kandidat (maks 20 detik).
        candidates = candidates[:AUTO_MAX_CANDIDATES]

    switched_from = ""
    last_error = ""
    failures: List[str] = []
    result: Optional[Dict[str, Any]] = None
    used: Dict[str, Any] = {}

    # Setiap kandidat melacak sendiri apakah sudah ada delta parsial terkirim.
    stream_state = {"partial": False}

    def _tracked_delta(chunk: str) -> None:
        if not on_delta:
            return
        if chunk:
            stream_state["partial"] = True
        on_delta(chunk)

    def _reset_partial_stream() -> None:
        """Kirim reset in-band agar bridge/UI membuang teks kandidat yang gagal."""
        if not on_delta or not stream_state.get("partial"):
            return
        try:
            on_delta(STREAM_RESET_MARKER)
        except Exception:
            pass
        stream_state["partial"] = False
        _emit_step("Teks parsial dibatalkan sebelum fallback")

    for idx, cand in enumerate(candidates):
        pid = str(cand.get("provider") or "")
        mid = str(cand.get("model") or "")
        if not pid:
            continue
        if attachments and pid in pc.CLI_PROVIDERS:
            last_error = f"Provider CLI {pid} tidak menerima lampiran multimodal"
            failures.append(f"{pid}: {last_error}")
            _emit_think(f"Lewati {pid} - lampiran harus diproses oleh provider multimodal")
            continue
        ready, probe_error = _probe_candidate(pid, cfg)
        if not ready:
            failures.append(f"{pid}: {probe_error}")
            last_error = f"{pid}: {probe_error}"
            _emit_think(f"Lewati {pid} - {probe_error}")
            continue
        stream_state["partial"] = False
        reserved = False
        try:
            handoff = cm.build_handoff_payload(
                session_id, pid, mid, workspace, extra_system=_base_system_prompt(mode)
            )
            try:
                reservation = ut.reserve_request(pid, mid)
                if not isinstance(reservation, tuple) or len(reservation) != 2:
                    raise RuntimeError("Hasil reservasi kuota tidak valid")
                reserved, quota = reservation
            except Exception as quota_error:
                reserved = False
                quota = {"status": "unavailable", "error": str(quota_error)[:120]}
            if not reserved:
                quota_status = quota.get("status") if isinstance(quota, dict) else "unknown"
                last_error = f"{pid} kuota tidak tersedia ({quota_status or 'unknown'})"
                failures.append(f"{pid}: {last_error}")
                next_pid = str((candidates[idx + 1] or {}).get("provider") or "") if idx + 1 < len(candidates) else ""
                switched_from = switched_from or pid
                if next_pid:
                    _emit_think(f"Kuota {pid} tidak tersedia, mengalihkan otomatis ke {next_pid}")
                else:
                    _emit_think(f"Kuota {pid} tidak tersedia; kandidat terakhir dilewati")
                continue
            if pid in pc.CLI_PROVIDERS:
                result = run_cli_agent(pid, mid, handoff.get("handoff_block", ""),
                                       user_prompt, effort,
                                       on_delta=_tracked_delta if on_delta else None)
            else:
                result = direct_chat(pid, mid, handoff, user_prompt, attachments, effort,
                                     on_delta=_tracked_delta if on_delta else None,
                                     cfg=cfg, workspace=workspace)
            used = {"provider": pid, "model": result.get("model") or mid}
            break
        except Exception as exc:
            last_error = str(exc)[:200]
            failures.append(f"{pid}/{mid or 'default'}: {last_error}")
            # Teks parsial kandidat ini TIDAK boleh bercampur dengan fallback.
            _reset_partial_stream()
            if reserved:
                ut.record_usage(pid, mid, requests=0, error=True)
            if isinstance(exc, HubError) and exc.retry_after:
                ut.mark_retry_after(pid, exc.retry_after)
            elif isinstance(exc, HubError) and exc.status == 429:
                ut.mark_retry_after(pid, 60)
            if idx < len(candidates) - 1 and _is_retryable(exc):
                switched_from = switched_from or pid
                next_pid = str((candidates[idx + 1] or {}).get("provider") or "")
                _emit_think(f"Mengalihkan otomatis ke {next_pid} setelah {last_error[:120]}")
                continue
            raise

    if result is None:
        detail = " | ".join(failures[:4]) if failures else (last_error or "Semua provider gagal")
        raise HubError(
            0,
            "Tidak ada provider AI yang bisa menjawab. " + detail +
            " - buka Pengaturan AI untuk melengkapi API Key atau login CLI.",
            route.get("provider", ""),
        )

    reply = str(result.get("content") or "").strip()
    tool_steps = list(prefetch_steps) + list(result.get("tool_steps") or [])
    tokens = int(result.get("tokens") or 0)
    used_provider = used.get("provider") or route.get("provider") or ""
    used_model = used.get("model") or route.get("model") or ""
    # Request count was atomically reserved before network I/O. Persist only
    # the returned token usage here so one attempt is never counted twice.
    ut.record_usage(used_provider, used_model, tokens=tokens, requests=0)

    visual_summaries: Dict[str, str] = {}
    if attachments and result.get("multimodal"):
        summary_source = reply[:1200] if reply else "Analisis visual selesai."
        for path in attachments:
            visual_summaries[path] = summary_source
    _persist_context_safely(
        context_persistence_warnings,
        lambda: cm.record_turn(
            "user", user_prompt, used_model, used_provider, "", session_id,
            workspace, attachments=attachments
        ),
    )
    _persist_context_safely(
        context_persistence_warnings,
        lambda: cm.record_turn(
            "assistant", reply, used_model, used_provider,
            " ; ".join(tool_steps)[:600], session_id, workspace,
            attachments=attachments, visual_summaries=visual_summaries
        ),
    )
    for step in tool_steps:
        _persist_context_safely(
            context_persistence_warnings,
            lambda step=step: cm.add_completed_step(step, session_id, workspace),
        )

    meta = {
        "mode": "auto" if (provider or "auto").lower() == "auto" else "manual",
        "taskType": profile.get("task_type"),
        "provider": used_provider,
        "model": used_model,
        "multimodal": bool(result.get("multimodal")),
        "tokens": tokens,
        "latencyMs": int((time.time() - started) * 1000),
        "switchedFrom": switched_from,
        "memory_persisted": not context_persistence_warnings,
        "memory_warning": (
            _CONTEXT_PERSISTENCE_WARNING if context_persistence_warnings else ""
        ),
    }
    _emit_meta(meta)
    if event_callback:
        try:
            event_callback({"type": "meta", **meta})
        except Exception:
            pass

    return {
        "status": "ok",
        "reply": reply or "Permintaan telah diproses.",
        "provider": used_provider,
        "model": used_model,
        "task_type": profile.get("task_type"),
        "meta": meta,
        "steps": [{"tool": s.split(":")[0], "status": "done", "detail": s[:160]} for s in tool_steps],
    }


def cli_main(argv: Optional[List[str]] = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="llm_hub.py", description="ContentStudio Unified Agent Hub V3.7")
    parser.add_argument("prompt", nargs="?", default="")
    parser.add_argument("--workspace", default="")
    parser.add_argument("--session-id", default=None)
    parser.add_argument("--provider", default="auto")
    parser.add_argument("--model", default=None)
    parser.add_argument("--effort", default=None, choices=["low", "medium", "high"])
    parser.add_argument("--attachment", action="append", default=[])
    parser.add_argument("--mode", default="director")
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])
    if not args.prompt:
        print("ContentStudio Agent Hub V3.7 siap.")
        return 0
    res = run_agent_turn(args.prompt, args.workspace, args.session_id, args.attachment,
                         args.provider, args.model, args.effort, args.mode)
    print(res["reply"])
    return 0


if __name__ == "__main__":
    raise SystemExit(cli_main())
