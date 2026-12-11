#!/usr/bin/env python3
"""
ContentStudio Provider Catalog & Hub Configuration (V3.8)

Mengelola `config/providers.json` untuk 5 provider resmi:
- auto (Auto Router)
- antigravity (CLI bawaan)
- gemini (Google Gemini Direct)
- groq (Groq Direct)
- openrouter (OpenRouter Direct)
- custom (Custom OpenAI-Compatible)

Nol hardcode model tebakan: verified_models untuk gemini, groq, openrouter
awalnya kosong ([]) dan hanya terisi setelah live verifikasi koneksi API sukses.
"""

import os
import sys

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if sys.path and sys.path[0] == _SCRIPT_DIR:
    sys.path.pop(0)
_ROOT_DIR = os.path.dirname(_SCRIPT_DIR)
if _ROOT_DIR not in sys.path:
    sys.path.append(_ROOT_DIR)

import json
import shutil
import subprocess
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from engine.runtime import get_root_dir

CONFIG_REL_PATH = os.path.join("config", "providers.json")

# Batas tegas untuk kesehatan provider CLI (Antigravity, dll).
# - Cek cepat PASIF : tanpa spawn, < 50 ms (dipakai jalur chat & katalog)
# - Tes AKTIF        : `--version` + `-p ping`, maks 20 detik (tombol Tes Koneksi)
CLI_STATUS_TIMEOUT_SECONDS = 20
CLI_STATUS_TTL_SECONDS = 120
CLI_STATUS_CACHE_TTL_SECONDS = 24 * 3600
OPENROUTER_PRICING_EVIDENCE_TTL_SECONDS = 24 * 3600

# Model Gemini AKTIF (Desember 2026). Keluarga 1.0/1.5/2.0 dan 3-pro-preview
# sudah pensiun, jadi tidak boleh dipakai sebagai default/fallback.
GEMINI_FAST_MODEL = "gemini-3.5-flash-lite"
GEMINI_FAST_FALLBACK = "gemini-3.1-flash-lite"
GEMINI_VISION_MODEL = "gemini-3.8-flash"
GEMINI_VISION_FALLBACKS = ("gemini-4-hydrogen", "gemini-3.5-flash-lite")
GEMINI_DEEP_MODELS = ("gemini-4-hydrogen",)

# Allowlist ketat: hanya model chat yang secara eksplisit tersedia pada Gemini
# API Free Tier. Model baru/berbayar tidak otomatis dianggap gratis.
GEMINI_FREE_CHAT_MODELS = frozenset({
    "gemini-4-hydrogen",
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
})
GEMINI_RETIRED_PREFIXES = (
    "gemini-1.0", "gemini-1.5", "gemini-2.0-flash", "gemini-3-pro-preview",
    "text-embedding-004",
)
# Model non-chat (embedding/TTS/vision-image) tidak pernah dipakai untuk chat.
NON_CHAT_MODEL_HINTS = ("embedding", "aqa", "tts", "-image", "-live", "audio")


def is_deprecated_model(model_id: str) -> bool:
    """True bila model sudah shutdown/pensiun atau bukan model chat."""
    mid = str(model_id or "").lower().strip()
    if not mid:
        return True
    if any(mid.startswith(prefix) for prefix in GEMINI_RETIRED_PREFIXES):
        return True
    return any(hint in mid for hint in NON_CHAT_MODEL_HINTS)

# Sesi login interaktif headless (PTY): URL OAuth diambil dari output,
# kode otorisasi dikirim ke stdin proses yang tetap hidup.
CLI_LOGIN_SESSION_TIMEOUT_SECONDS = 180
CLI_LOGIN_URL_WAIT_SECONDS = 30
CLI_LOGIN_ARGS_ENV = "ANTIGRAVITY_LOGIN_ARGS"


def cli_login_state_path() -> str:
    return os.path.join(get_root_dir(), "config", "cli_login_state.json")


def cli_status_cache_path() -> str:
    return os.path.join(get_root_dir(), "config", "cli_status_cache.json")


def cli_login_code_path() -> str:
    return os.path.join(get_root_dir(), "config", "cli_login_code.txt")

CLI_BINARY_ENV = {
    "cline": "CLINE_BIN",
}

# Petunjuk kegagalan autentikasi dari CLI (OAuth/API key belum aktif).
CLI_AUTH_ERROR_HINTS = (
    "unauthorized", "not logged in", "not authenticated", "login required",
    "please log in", "please login", "run login", "sign in", "api key",
    "credentials", "401", "403", "auth",
)

DIRECT_PROVIDERS = ("gemini", "groq", "cerebras", "openrouter", "custom")
CLI_PROVIDERS = ()  # Antigravity CLI tidak dipanggil dari aplikasi pihak ketiga.
PROVIDER_IDS = DIRECT_PROVIDERS

PROVIDER_META: Dict[str, Dict[str, Any]] = {
    "gemini": {
        "label": "Google Gemini",
        "kind": "direct",
        "format": "gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "env_keys": ["GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GEMINI_API_KEY"],
        "needs_account_id": False,
    },
    "groq": {
        "label": "Groq",
        "kind": "direct",
        "format": "openai",
        "base_url": "https://api.groq.com/openai/v1",
        "env_keys": ["GROQ_API_KEY"],
        "needs_account_id": False,
    },
    "cerebras": {
        "label": "Cerebras",
        "kind": "direct",
        "format": "openai",
        "base_url": "https://api.cerebras.ai/v1",
        "env_keys": ["CEREBRAS_API_KEY"],
        "needs_account_id": False,
    },
    "openrouter": {
        "label": "OpenRouter",
        "kind": "direct",
        "format": "openai",
        "base_url": "https://openrouter.ai/api/v1",
        "env_keys": ["OPENROUTER_API_KEY"],
        "needs_account_id": False,
    },
    "custom": {
        "label": "Custom Endpoint",
        "kind": "direct",
        "format": "openai",
        "base_url": "",
        "env_keys": ["CUSTOM_API_KEY", "CUSTOM_BASE_URL", "CUSTOM_MODEL"],
        "needs_account_id": False,
    },
}

def cli_binary_path(provider: str) -> str:
    """Path binary CLI nyata (env override dulu, lalu PATH sistem)."""
    provider = (provider or "").lower()
    env_key = CLI_BINARY_ENV.get(provider)
    if env_key:
        override = os.environ.get(env_key, "").strip()
        if override and os.path.exists(override):
            return override
    if provider not in CLI_BINARY_ENV:
        return ""
    return shutil.which(provider) or ""


def _cli_run(binary: str, args: List[str], timeout: int) -> Tuple[int, str]:
    """Jalankan CLI dengan timeout tegas; tidak pernah melempar exception ke pemanggil."""
    try:
        proc = subprocess.run(
            [binary] + args,
            capture_output=True,
            text=True,
            timeout=max(1, timeout),
            env={**os.environ, "PYTHONUNBUFFERED": "1"},
        )
        output = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        return int(proc.returncode), output
    except subprocess.TimeoutExpired:
        return 124, f"CLI tidak merespons dalam {timeout} detik"
    except FileNotFoundError:
        return 127, "Binary CLI tidak ditemukan"
    except Exception as exc:
        return 1, str(exc)


def _load_cli_status_cache() -> Dict[str, Any]:
    path = cli_status_cache_path()
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_cli_status_cache(cache: Dict[str, Any]) -> None:
    try:
        path = cli_status_cache_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception:
        pass


def _cli_auth_marker_path() -> str:
    home = os.environ.get("HOME") or os.path.expanduser("~")
    return os.path.join(home, ".antigravity_auth_ok")


def _cli_login_marker_present() -> bool:
    """Cek murah (< 50 ms) penanda login/token CLI di disk tanpa men-spawn CLI."""
    try:
        if os.path.exists(_cli_auth_marker_path()):
            return True
        state = read_cli_login_state()
        return str(state.get("state") or "") == "success"
    except Exception:
        return False


def cli_provider_status(provider: str, force: bool = False) -> Dict[str, Any]:
    """
    Status autentikasi provider CLI dalam dua tingkat:

    - Cek cepat PASIF (< 50 ms, jalur chat & katalog): HANYA memeriksa
      keberadaan binary + penanda login/token di disk. Tidak pernah men-spawn
      `agy`, jadi chat tidak pernah menunggu probe `-p ping`.
    - Tes AKTIF (`force=True`, tombol Tes Koneksi & tepat setelah login):
      menjalankan `--version` + `-p ping` sungguhan (maks 20 detik), lalu
      hasilnya ditulis ke `config/cli_status_cache.json` (TTL 24 jam) agar
      proses Python berikutnya membacanya secara instan.

    Return auth_status: connected | not_logged_in | unavailable.
    """
    provider = (provider or "").lower()
    now = time.time()
    binary = cli_binary_path(provider)

    if provider not in CLI_PROVIDERS:
        return {"provider": provider, "auth_status": "unavailable",
                "authenticated": False, "binary": binary, "detail":
                f"Provider {provider} bukan provider CLI", "checked_at": now}

    cache = _load_cli_status_cache()
    tested = cache.get(provider) if isinstance(cache.get(provider), dict) else {}
    tested_at = float(tested.get("tested_at") or 0)
    fresh_test = bool(tested_at) and (now - tested_at) < CLI_STATUS_CACHE_TTL_SECONDS

    if not force and fresh_test:
        if not binary:
            return {"provider": provider, "auth_status": "unavailable",
                    "authenticated": False, "binary": "",
                    "detail": f"Binary CLI {provider} tidak terpasang",
                    "checked_at": tested_at, "source": "active-cache"}
        result = dict(tested)
        result.update({"binary": binary, "checked_at": tested_at,
                       "source": "active-cache"})
        return result

    if not binary:
        return {"provider": provider, "auth_status": "unavailable",
                "authenticated": False, "binary": "",
                "detail": f"Binary CLI {provider} tidak terpasang",
                "checked_at": now, "source": "passive"}

    if not force:
        if _cli_login_marker_present():
            return {"provider": provider, "auth_status": "connected",
                    "authenticated": True, "binary": binary, "version": "",
                    "detail": "Penanda login ditemukan (cek pasif, tanpa probe)",
                    "checked_at": now, "source": "passive"}
        return {"provider": provider, "auth_status": "not_logged_in",
                "authenticated": False, "binary": binary, "version": "",
                "detail": "Belum ada penanda login. Tekan Login atau Tes Koneksi.",
                "checked_at": now, "source": "passive"}

    # ── Tes AKTIF (hanya tombol Tes Koneksi / setelah login) ────────────────
    code, version_out = _cli_run(binary, ["--version"], 8)
    if code != 0:
        if isinstance(cache.get(provider), dict):
            cache.pop(provider, None)
            _save_cli_status_cache(cache)
        return {"provider": provider, "auth_status": "unavailable",
                "authenticated": False, "binary": binary,
                "detail": (version_out or f"CLI keluar dengan kode {code}")[:180],
                "checked_at": now, "source": "active"}

    probe_code, probe_out = _cli_run(
        binary, ["--dangerously-skip-permissions", "-p", "ping"],
        CLI_STATUS_TIMEOUT_SECONDS)
    lowered = (probe_out or "").lower()
    has_output = bool((probe_out or "").strip())
    auth_error = probe_code != 0 and any(hint in lowered for hint in CLI_AUTH_ERROR_HINTS)

    if auth_error:
        auth_status = "not_logged_in"
        detail = "CLI belum login. Jalankan Login untuk autentikasi."
    elif probe_code == 0 and has_output:
        auth_status = "connected"
        detail = "CLI merespons & terautentikasi"
    elif probe_code == 124:
        auth_status = "unavailable"
        detail = (probe_out or "CLI timeout")[:180]
    else:
        auth_status = "not_logged_in" if probe_code != 0 else "connected"
        detail = (probe_out or f"CLI keluar dengan kode {probe_code}")[:180]

    status = {
        "provider": provider,
        "auth_status": auth_status,
        "authenticated": auth_status == "connected",
        "binary": binary,
        "version": (version_out or "")[:120],
        "detail": detail,
        "checked_at": now,
        "source": "active",
    }
    # Hasil tes aktif yang SUKSES dipakai langsung oleh proses Python berikut.
    # Hasil gagal tidak di-cache agar cek pasif (penanda disk) tetap dipakai.
    if auth_status == "connected":
        cache[provider] = dict(status, tested_at=now)
        _save_cli_status_cache(cache)
    elif isinstance(cache.get(provider), dict):
        cache.pop(provider, None)
        _save_cli_status_cache(cache)
    return status


def provider_status(provider: str, force: bool = False) -> Dict[str, Any]:
    """Status autentikasi nyata untuk provider CLI maupun BYOK (dipakai tombol Tes Koneksi)."""
    provider = (provider or "").lower()
    if provider in CLI_PROVIDERS:
        return cli_provider_status(provider, force=force)
    if provider not in PROVIDER_IDS:
        return {"provider": provider, "auth_status": "unavailable",
                "authenticated": False, "detail": "Provider tidak dikenali"}
    cfg = load_config()
    if not resolve_key(provider, cfg):
        return {"provider": provider, "auth_status": "not_configured",
                "authenticated": False, "detail": "API Key belum diisi"}
    res = verify_and_fetch_models(provider)
    if res.get("ok"):
        return {"provider": provider, "auth_status": "connected", "authenticated": True,
                "detail": f"{res.get('count', 0)} model terverifikasi live"}
    return {"provider": provider, "auth_status": "not_configured", "authenticated": False,
            "detail": str(res.get("error") or "Verifikasi API Key gagal")[:200]}


def cli_login_args(provider: str) -> List[str]:
    """Argumen sesi login interaktif resmi CLI (OAuth), bukan perintah one-shot."""
    override = os.environ.get(CLI_LOGIN_ARGS_ENV, "").strip()
    if override:
        return override.split()
    binary = cli_binary_path(provider)
    if binary:
        _code, help_out = _cli_run(binary, ["--help"], 8)
        lowered = (help_out or "").lower()
        if "acp" in lowered and "--login" in lowered:
            return ["acp", "--login"]
        if "login" in lowered:
            return ["login"]
    # Antigravity membuka alur OAuth pada sesi interaktif `-p` (alur yang terbukti).
    return ["-p", "ping"]


def read_cli_login_state() -> Dict[str, Any]:
    path = cli_login_state_path()
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write_json_atomic(path: str, payload: Dict[str, Any]) -> bool:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
        return True
    except Exception:
        return False


def start_cli_login_session(provider: str, wait_seconds: int = CLI_LOGIN_URL_WAIT_SECONDS) -> Dict[str, Any]:
    """
    Buka sesi login interaktif headless (PTY) yang TETAP HIDUP:
    - menangkap URL OAuth Google dari output proses,
    - menyimpan state ke config/cli_login_state.json,
    - meneruskan kode otorisasi (config/cli_login_code.txt) ke stdin proses,
    - timeout tegas 3 menit. Tidak ada lagi `cli-login` one-shot yang gagal.
    """
    provider = (provider or "").lower()
    if provider not in CLI_PROVIDERS:
        return {"ok": False, "provider": provider, "state": "failed",
                "error": f"Provider {provider} bukan provider CLI"}
    binary = cli_binary_path(provider)
    if not binary:
        return {"ok": False, "provider": provider, "state": "failed",
                "error": f"Binary CLI {provider} tidak terpasang"}

    # Pakai cache status singkat agar tombol Login tidak menunggu probe 20 detik.
    existing = cli_provider_status(provider)
    if existing.get("authenticated"):
        return {"ok": True, "provider": provider, "state": "success", "url": "",
                "session_id": "", "authenticated": True,
                "instruction": "CLI sudah terautentikasi.", "status": existing}

    session_id = f"login_{int(time.time() * 1000)}"
    _write_json_atomic(cli_login_state_path(), {
        "provider": provider,
        "session_id": session_id,
        "state": "starting",
        "url": "",
        "error": "",
        "started_at": time.time(),
        "updated_at": time.time(),
    })
    try:
        code_path = cli_login_code_path()
        if os.path.exists(code_path):
            os.remove(code_path)
    except Exception:
        pass

    script = os.path.join(_SCRIPT_DIR, "cli_login_session.py")
    python_bin = sys.executable or shutil.which("python3") or "python3"
    env = {
        **os.environ,
        "PYTHONUNBUFFERED": "1",
        "ANTIGRAVITY_BIN": binary,
    }
    try:
        subprocess.Popen(
            [python_bin, "-u", script, "--provider", provider,
             "--timeout", str(CLI_LOGIN_SESSION_TIMEOUT_SECONDS),
             "--session-id", session_id],
            cwd=get_root_dir(),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except Exception as exc:
        return {"ok": False, "provider": provider, "session_id": session_id,
                "state": "failed", "url": "",
                "error": f"Gagal membuka sesi login: {exc}"}

    deadline = time.time() + max(1, int(wait_seconds))
    state: Dict[str, Any] = {}
    while time.time() < deadline:
        state = read_cli_login_state()
        if state.get("session_id") == session_id:
            if state.get("url") or state.get("state") in ("awaiting_code", "success", "failed", "timeout"):
                break
        time.sleep(0.25)

    url = str(state.get("url") or "")
    auth_state = str(state.get("state") or "starting")
    ok = bool(url) or auth_state == "success"
    return {
        "ok": ok,
        "provider": provider,
        "session_id": session_id,
        "state": auth_state,
        "url": url,
        "authenticated": auth_state == "success",
        "instruction": ("Buka link login di browser, tempel kode otorisasi, lalu kirim."
                        if url else "Menunggu URL login dari CLI..."),
        "error": "" if ok else str(state.get("error") or "URL login belum ditemukan dari CLI"),
        "status": cli_provider_status(provider, force=True) if auth_state == "success" else None,
    }


def cli_login_status(provider: str) -> Dict[str, Any]:
    provider = (provider or "").lower()
    state = read_cli_login_state()
    if not state or str(state.get("provider") or provider) != provider:
        return {"ok": False, "provider": provider, "state": "idle", "url": "",
                "authenticated": False, "detail": "Belum ada sesi login aktif"}
    auth_state = str(state.get("state") or "starting")
    return {
        "ok": auth_state == "success",
        "provider": provider,
        "session_id": str(state.get("session_id") or ""),
        "state": auth_state,
        "url": str(state.get("url") or ""),
        "authenticated": auth_state == "success",
        "detail": str(state.get("detail") or state.get("error") or ""),
    }


def submit_cli_login_code(provider: str, code: str, wait_seconds: int = 25) -> Dict[str, Any]:
    provider = (provider or "").lower()
    value = str(code or "").strip()
    if not value:
        return {"ok": False, "provider": provider, "state": "failed",
                "error": "Kode otorisasi kosong"}
    state = read_cli_login_state()
    if not state or str(state.get("provider") or provider) != provider:
        return {"ok": False, "provider": provider, "state": "idle",
                "error": "Tidak ada sesi login aktif. Tekan Login terlebih dahulu."}
    try:
        code_path = cli_login_code_path()
        os.makedirs(os.path.dirname(code_path), exist_ok=True)
        tmp = code_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(value)
        os.replace(tmp, code_path)
    except Exception as exc:
        return {"ok": False, "provider": provider, "state": "failed",
                "error": f"Gagal mengirim kode: {exc}"}

    deadline = time.time() + max(1, int(wait_seconds))
    latest = state
    while time.time() < deadline:
        latest = read_cli_login_state()
        if str(latest.get("state") or "") in ("success", "failed", "timeout"):
            break
        time.sleep(0.5)
    auth_state = str(latest.get("state") or "awaiting_code")
    ok = auth_state == "success"
    return {
        "ok": ok,
        "provider": provider,
        "session_id": str(latest.get("session_id") or ""),
        "state": auth_state,
        "authenticated": ok,
        "detail": "" if ok else str(latest.get("error") or "Menunggu konfirmasi CLI..."),
    }


def login_cli_provider(provider: str, timeout: int = 60) -> Dict[str, Any]:
    """Kompatibilitas: mulai sesi login interaktif (bukan one-shot)."""
    return start_cli_login_session(provider, wait_seconds=min(30, max(5, int(timeout))))


def _caps(multimodal: bool = False, tools: bool = False, reasoning: bool = False,
          speed: str = "fast", coding: bool = False) -> Dict[str, Any]:
    return {
        "multimodal": bool(multimodal),
        "tools": bool(tools),
        "reasoning": bool(reasoning),
        "speed": speed,
        "coding": bool(coding),
    }

def _model(model_id: str, label: str, caps: Dict[str, Any],
           context_window: Optional[int] = None, free: bool = False) -> Dict[str, Any]:
    item: Dict[str, Any] = {
        "id": model_id,
        "label": label,
        "capabilities": caps,
        "free": bool(free),
    }
    if context_window:
        item["context_window"] = context_window
    return item

# Provider BYOK (gemini, groq, cerebras, openrouter, custom) awalnya KOSONG ([]).
PROVIDER_MODELS: Dict[str, List[Dict[str, Any]]] = {
    "gemini": [],
    "groq": [],
    "cerebras": [],
    "openrouter": [],
    "custom": [],
}

DEFAULT_FALLBACK_ORDER = [
    "gemini",
    "openrouter",
    "groq",
    "cerebras",
    "custom",
]

def default_config() -> Dict[str, Any]:
    return {
        "version": 2,
        "active_provider": "auto",
        "active_model": "smart-auto",
        "reasoning_effort": "medium",
        "auto_fallback": True,
        "fallback_order": list(DEFAULT_FALLBACK_ORDER),
        "keys": {p: "" for p in PROVIDER_IDS},
        "verified_models": {p: [] for p in PROVIDER_IDS},
        "custom": {
            "base_url": "",
            "api_key": "",
            "model_id": "",
            "multimodal": False,
        },
        "updated_at": "",
    }

def get_config_path() -> str:
    return os.path.join(get_root_dir(), CONFIG_REL_PATH)

def _merge_defaults(data: Any) -> Dict[str, Any]:
    cfg = default_config()
    if not isinstance(data, dict):
        return cfg
    for key, val in data.items():
        if key == "keys" and isinstance(val, dict):
            for p in PROVIDER_IDS:
                cfg["keys"][p] = str(val.get(p) or "")
        elif key == "verified_models" and isinstance(val, dict):
            for p in PROVIDER_IDS:
                v_list = val.get(p)
                if isinstance(v_list, list):
                    cfg["verified_models"][p] = v_list
        elif key == "custom" and isinstance(val, dict):
            cfg["custom"].update({k: val.get(k, cfg["custom"].get(k)) for k in cfg["custom"]})
        elif key in cfg:
            cfg[key] = val
    order = [str(p).lower() for p in (cfg.get("fallback_order") or []) if str(p).lower() in PROVIDER_IDS]
    for p in DEFAULT_FALLBACK_ORDER:
        if p not in order:
            order.append(p)
    cfg["fallback_order"] = order
    # Migrasi konfigurasi lama: integrasi Antigravity CLI tidak lagi digunakan
    # dari aplikasi pihak ketiga. Jangan biarkan pilihan lama memutus chat.
    if str(cfg.get("active_provider") or "").lower() == "antigravity":
        cfg["active_provider"] = "auto"
        cfg["active_model"] = "smart-auto"
    return cfg

def load_config() -> Dict[str, Any]:
    path = get_config_path()
    data: Any = {}
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = {}
    return _merge_defaults(data)

def save_config(config: Dict[str, Any]) -> bool:
    path = get_config_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        payload = _merge_defaults(config)
        import time
        payload["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
        return True
    except Exception:
        return False

def _env_lookup(names: List[str]) -> str:
    for n in names:
        v = os.environ.get(n)
        if v and v.strip():
            return v.strip()
    try:
        from engine.router import load_env
        env = load_env()
        for n in names:
            v = env.get(n)
            if v and str(v).strip():
                return str(v).strip()
    except Exception:
        pass
    return ""

def resolve_key(provider: str, config: Optional[Dict[str, Any]] = None) -> str:
    provider = (provider or "").lower()
    cfg = config or load_config()
    meta = PROVIDER_META.get(provider) or {}
    if meta.get("kind") == "cli":
        return "cli"
    if provider == "custom":
        val = str((cfg.get("custom") or {}).get("api_key") or "").strip()
        return val or _env_lookup(meta.get("env_keys") or [])
    val = str((cfg.get("keys") or {}).get(provider) or "").strip()
    return val or _env_lookup(meta.get("env_keys") or [])

def resolve_base_url(provider: str, config: Optional[Dict[str, Any]] = None) -> str:
    provider = (provider or "").lower()
    cfg = config or load_config()
    if provider == "custom":
        base = str((cfg.get("custom") or {}).get("base_url") or "").strip()
        return base or _env_lookup(["CUSTOM_BASE_URL"])
    return str((PROVIDER_META.get(provider) or {}).get("base_url") or "")

def is_configured(provider: str, config: Optional[Dict[str, Any]] = None) -> bool:
    provider = (provider or "").lower()
    cfg = config or load_config()
    meta = PROVIDER_META.get(provider) or {}
    if meta.get("kind") == "cli":
        # Provider CLI hanya dianggap aktif jika CLI benar-benar terautentikasi.
        return bool(cli_provider_status(provider).get("authenticated"))
    if not resolve_key(provider, cfg):
        return False
    if provider == "custom":
        custom = cfg.get("custom") or {}
        return bool(resolve_base_url(provider, cfg) and (custom.get("model_id") or custom.get("model")))
    return bool(provider_models(provider, cfg))

def provider_models(provider: str, config: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    provider = (provider or "").lower()
    cfg = config or load_config()
    if provider == "custom":
        custom = cfg.get("custom") or {}
        mid = str(custom.get("model_id") or custom.get("model") or "").strip()
        if mid and resolve_base_url(provider, cfg):
            # Multimodal is an explicit user-configured override; tool calling is
            # unknown for arbitrary OpenAI-compatible endpoints and stays disabled.
            return [_model(
                mid, mid,
                _caps(
                    bool(custom.get("multimodal")),
                    False,
                    custom.get("reasoning") is True,
                    "fast",
                ),
                free=False,
            )]
        return []
    verified = (cfg.get("verified_models") or {}).get(provider)
    if not isinstance(verified, list):
        verified = []

    if provider == "gemini":
        if not verified:
            return []
        # The Gemini models endpoint exposes generateContent but does not
        # establish image-input or function-calling support. Old cached flags
        # are not trusted as capability evidence.
        return [
            dict(
                m,
                free=True,
                # Model-level Free Tier pricing does not prove this Google
                # project is on the Free usage tier. Keep manual selection
                # available, but never let Auto Router send a potentially
                # billable request until project-tier eligibility is verified.
                auto_free=False,
                billing_tier_status="unknown",
                billing_note=(
                    "Gemini API Free Tier is project-specific; the models endpoint "
                    "does not verify billing tier. Confirm the project tier in AI Studio."
                ),
                capabilities=_caps(),
                multimodal=False,
            )
            for m in verified
            if isinstance(m, dict) and str(m.get("id") or "") in GEMINI_FREE_CHAT_MODELS
        ]
    if provider == "openrouter":
        # OpenRouter exposes modality and supported_parameters in its model
        # catalogue. Recompute capabilities from that evidence; never trust
        # capability booleans from older cached model records.
        free_models = []
        for item in verified:
            if not isinstance(item, dict) or not str(item.get("id") or "").lower().endswith(":free"):
                continue
            # A :free suffix or stale boolean is not price evidence. Only
            # retain a cached model when the official catalogue's prompt AND
            # completion prices were explicitly observed as zero.
            price_evidence = item.get("pricing_evidence")
            if (
                not isinstance(price_evidence, dict)
                or price_evidence.get("source") != "openrouter_models_api"
                or not _price_is_zero(price_evidence.get("prompt"))
                or not _price_is_zero(price_evidence.get("completion"))
                or not _openrouter_price_evidence_is_fresh(price_evidence)
            ):
                continue
            evidence = item.get("capability_evidence")
            evidence = evidence if isinstance(evidence, dict) and evidence.get("source") == "openrouter_models_api" else {}
            modality = str(evidence.get("modality") or "")
            supported = set(evidence.get("supported_parameters") or [])
            model = dict(item, free=True)
            model["multimodal"] = "image" in modality
            model["capabilities"] = _caps(
                multimodal="image" in modality,
                tools=bool({"tools", "tool_choice"} & supported),
                reasoning="reasoning" in supported,
                speed="fast",
            )
            free_models.append(model)
        if not any(m.get("id") == "openrouter/free" for m in free_models):
            # The official Free Models Router dynamically selects only free
            # variants and filters for image understanding and tool calling.
            # Do not infer reasoning support; it is not guaranteed by the router.
            free_models.append(_model(
                "openrouter/free", "OpenRouter Free Router",
                _caps(multimodal=True, tools=True, reasoning=False),
                None, free=True
            ))
        return free_models

    if not verified:
        return []

    # Groq/Cerebras catalogues do not provide model-level capability evidence.
    # Keep them selectable for text chat, but never infer tools/multimodal from
    # provider membership or stale cached flags.
    return [
        dict(m, free=False, multimodal=False, capabilities=_caps())
        for m in verified if isinstance(m, dict)
    ]

def get_model(provider: str, model_id: Optional[str], config: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    models = provider_models(provider, config)
    if not models:
        return None
    if not model_id or model_id == "smart-auto" or model_id == "default":
        return models[0]
    for m in models:
        if m.get("id") == model_id:
            return m
    # Model ID eksplisit yang sudah tidak tersedia tidak boleh diam-diam
    # diganti dengan model pertama; pemanggil dapat menampilkan error/fallback.
    return None

def list_providers(config: Optional[Dict[str, Any]] = None, include_keys: bool = False) -> List[Dict[str, Any]]:
    cfg = config or load_config()
    out: List[Dict[str, Any]] = []
    for pid in PROVIDER_IDS:
        meta = PROVIDER_META[pid]
        key = resolve_key(pid, cfg) if pid != "custom" else resolve_key("custom", cfg)
        masked = ""
        if key and key != "cli":
            masked = (key[:3] + "..." + key[-3:]) if len(key) > 8 else "***"
        models = provider_models(pid, cfg)
        configured = is_configured(pid, cfg)
        auth_status = "connected" if configured else "not_configured"
        auth_detail = "API key tersimpan & terverifikasi" if configured else "Belum ada API key valid"
        if meta.get("kind") == "cli":
            cli_state = cli_provider_status(pid)
            auth_status = str(cli_state.get("auth_status") or "unavailable")
            auth_detail = str(cli_state.get("detail") or "")
        entry: Dict[str, Any] = {
            "id": pid,
            "label": meta.get("label"),
            "kind": meta.get("kind"),
            "format": meta.get("format", "cli"),
            "base_url": resolve_base_url(pid, cfg),
            "configured": configured,
            "auth_status": auth_status,
            "auth_detail": auth_detail,
            "login_available": meta.get("kind") == "cli",
            "has_key": bool(key),
            "key_masked": masked,
            "models": models,
        }
        if include_keys:
            entry["key"] = key
        out.append(entry)
    return out

def catalog(config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    cfg = config or load_config()
    return {
        "providers": list_providers(cfg),
        "models": {pid: provider_models(pid, cfg) for pid in PROVIDER_IDS},
        "active_provider": cfg.get("active_provider", "auto"),
        "active_model": cfg.get("active_model", "smart-auto"),
        "reasoning_effort": cfg.get("reasoning_effort", "medium"),
        "auto_fallback": bool(cfg.get("auto_fallback", True)),
        "fallback_order": cfg.get("fallback_order", list(DEFAULT_FALLBACK_ORDER)),
    }

def set_active(provider: str, model: str = "smart-auto", effort: str = "medium",
               auto_fallback: Optional[bool] = None) -> bool:
    provider = (provider or "auto").lower()
    if provider not in PROVIDER_IDS and provider != "auto":
        return False
    effort = (effort or "medium").lower()
    if effort not in ("low", "medium", "high"):
        effort = "medium"
    cfg = load_config()
    cfg["active_provider"] = provider
    cfg["active_model"] = "smart-auto" if provider == "auto" else (model or "smart-auto")
    cfg["reasoning_effort"] = effort
    if auto_fallback is not None:
        cfg["auto_fallback"] = bool(auto_fallback)
    return save_config(cfg)

def mask_key(value: str) -> str:
    value = str(value or "")
    if not value:
        return ""
    if len(value) <= 8:
        return "*" * len(value)
    return value[:4] + "*" * (len(value) - 8) + value[-4:]

def apply_settings(payload: Dict[str, Any]) -> Dict[str, Any]:
    cfg = load_config()
    provider = str(payload.get("active_provider") or cfg.get("active_provider") or "auto").lower()
    if provider != "auto" and provider not in PROVIDER_IDS:
        provider = "auto"
    cfg["active_provider"] = provider
    cfg["active_model"] = "smart-auto" if provider == "auto" else str(payload.get("active_model") or cfg.get("active_model") or "smart-auto")
    effort = str(payload.get("reasoning_effort") or cfg.get("reasoning_effort") or "medium").lower()
    cfg["reasoning_effort"] = effort if effort in ("low", "medium", "high") else "medium"
    if "auto_fallback" in payload:
        cfg["auto_fallback"] = bool(payload.get("auto_fallback"))

    incoming_keys = payload.get("keys")
    if isinstance(incoming_keys, dict):
        keys = cfg.get("keys") if isinstance(cfg.get("keys"), dict) else {}
        verified = cfg.get("verified_models") if isinstance(cfg.get("verified_models"), dict) else {}
        for p, val in incoming_keys.items():
            pid = str(p).lower()
            if pid not in PROVIDER_IDS:
                continue
            text = str(val or "").strip()
            if not text:
                keys[pid] = ""
                verified[pid] = []
            elif "*" not in text:
                if text != str(keys.get(pid) or ""):
                    keys[pid] = text
                    verified[pid] = []
        cfg["keys"] = keys
        cfg["verified_models"] = verified

    custom = payload.get("custom")
    if isinstance(custom, dict):
        base = cfg.get("custom") if isinstance(cfg.get("custom"), dict) else {}
        for field in ("base_url", "model", "model_id", "label"):
            if field in custom:
                base[field] = str(custom.get(field) or "").strip()
        if "model" in custom and "model_id" not in custom:
            base["model_id"] = str(custom.get("model") or "").strip()
        if "api_key" in custom:
            key_text = str(custom.get("api_key") or "").strip()
            if not key_text:
                base["api_key"] = ""
            elif "*" not in key_text:
                base["api_key"] = key_text
        if "multimodal" in custom:
            base["multimodal"] = bool(custom.get("multimodal"))
        cfg["custom"] = base

    cfg["updated_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    if not save_config(cfg):
        raise OSError("Konfigurasi provider gagal disimpan; perubahan tidak dikonfirmasi ke UI")
    return sanitized_settings(cfg)

def sanitized_settings(cfg: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    cfg = cfg or load_config()
    keys = cfg.get("keys") if isinstance(cfg.get("keys"), dict) else {}
    masked = {}
    configured = {}
    for p in PROVIDER_IDS:
        raw = str(keys.get(p) or "")
        masked[p] = mask_key(raw)
        configured[p] = is_configured(p, cfg)
    custom_cfg = dict(cfg.get("custom") or {})
    if custom_cfg.get("api_key"):
        custom_cfg["api_key"] = mask_key(str(custom_cfg.get("api_key")))
    return {
        "active_provider": cfg.get("active_provider", "auto"),
        "active_model": cfg.get("active_model", "smart-auto"),
        "reasoning_effort": cfg.get("reasoning_effort", "medium"),
        "auto_fallback": bool(cfg.get("auto_fallback", True)),
        "fallback_order": cfg.get("fallback_order", list(DEFAULT_FALLBACK_ORDER)),
        "keys_masked": masked,
        "configured": configured,
        "custom": custom_cfg,
        "updated_at": cfg.get("updated_at") or "",
    }

def _price_is_zero(value: Any) -> bool:
    # bool is an int subclass in Python; False must not masquerade as an
    # explicit numeric price supplied by the provider catalogue.
    if value is None or isinstance(value, bool):
        return False
    try:
        return float(value) == 0.0
    except (TypeError, ValueError, OverflowError):
        return False


def _openrouter_price_evidence_is_fresh(
    evidence: Any, now: Optional[float] = None
) -> bool:
    """Accept cached OpenRouter prices only for 24 hours after verification."""
    if not isinstance(evidence, dict):
        return False
    verified_at = evidence.get("verified_at")
    if isinstance(verified_at, bool) or not isinstance(verified_at, (int, float)):
        return False
    try:
        age = (time.time() if now is None else float(now)) - float(verified_at)
    except (TypeError, ValueError, OverflowError):
        return False
    return 0 <= age <= OPENROUTER_PRICING_EVIDENCE_TTL_SECONDS


def _is_openrouter_free_model(model: Dict[str, Any]) -> bool:
    model_id = str(model.get("id") or "").lower()
    pricing = model.get("pricing") or {}
    return (
        model_id.endswith(":free")
        and _price_is_zero(pricing.get("prompt"))
        and _price_is_zero(pricing.get("completion"))
    )


# ── Live Connection Verification & Model Fetching (V3.8) ────────────────────

def verify_and_fetch_models(provider: str, api_key: str = "",
                            base_url: Optional[str] = None,
                            model_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Live test ke endpoint resmi provider.
    Jika sukses: mengembalikan {ok: True, count: N, models: [...]} dan menyimpan
    verified_models ke config/providers.json.
    Jika gagal: mengembalikan {ok: False, error: "..."} dan mengosongkan verified_models.
    """
    provider = (provider or "").lower().strip()
    if provider not in PROVIDER_IDS:
        return {"ok": False, "error": f"Provider {provider} tidak dikenali"}

    cfg = load_config()
    key = api_key.strip() if api_key else resolve_key(provider, cfg)

    if provider in CLI_PROVIDERS:
        status = cli_provider_status(provider, force=True)
        if not status.get("authenticated"):
            return {
                "ok": False,
                "auth_status": status.get("auth_status"),
                "error": status.get("detail") or f"CLI {provider} belum siap",
            }
        models = [dict(m) for m in PROVIDER_MODELS[provider]]
        return {"ok": True, "count": len(models), "models": models,
                "auth_status": "connected"}

    if not key and provider != "custom":
        cfg.setdefault("verified_models", {})[provider] = []
        if not save_config(cfg):
            return {
                "ok": False,
                "error": "API Key kosong; katalog model lama gagal dihapus dari penyimpanan",
            }
        return {"ok": False, "error": "API Key kosong"}

    try:
        models: List[Dict[str, Any]] = []

        if provider == "gemini":
            url = "https://generativelanguage.googleapis.com/v1beta/models"
            req = urllib.request.Request(url, headers={
                "User-Agent": "ContentStudio/3.8",
                "x-goog-api-key": key,
            })
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            raw_models = data.get("models") or []
            for m in raw_models:
                methods = m.get("supportedGenerationMethods") or []
                if "generateContent" in methods:
                    mid = str(m.get("name") or "").replace("models/", "")
                    display = str(m.get("displayName") or mid)
                    # Tolak model berbayar/tidak dikenal meskipun API key dapat
                    # melihatnya. Katalog auto hanya berisi model Free Tier terverifikasi.
                    if is_deprecated_model(mid) or mid not in GEMINI_FREE_CHAT_MODELS:
                        continue
                    caps = _caps(multimodal=False, tools=False, reasoning=False, speed="fast")
                    models.append(_model(mid, display, caps, m.get("inputTokenLimit") or 1000000, free=True))

        elif provider == "groq":
            url = "https://api.groq.com/openai/v1/models"
            req = urllib.request.Request(
                url,
                headers={
                    "Authorization": f"Bearer {key}",
                    "User-Agent": "ContentStudio/3.8"
                }
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            raw_models = data.get("data") or []
            discard = ("whisper", "tts", "guard", "safeguard", "audio", "distil")
            for m in raw_models:
                mid = str(m.get("id") or "")
                if not mid or any(d in mid.lower() for d in discard):
                    continue
                caps = _caps(multimodal=False, tools=False, reasoning=False, speed="ultra")
                models.append(_model(mid, mid, caps, m.get("context_window") or 131072))

        elif provider == "cerebras":
            url = "https://api.cerebras.ai/v1/models"
            req = urllib.request.Request(
                url,
                headers={
                    "Authorization": f"Bearer {key}",
                    "User-Agent": "ContentStudio/3.8"
                }
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            raw_models = data.get("data") or []
            discard = ("whisper", "tts", "embedding", "rerank")
            for m in raw_models:
                mid = str(m.get("id") or "")
                if not mid or any(d in mid.lower() for d in discard):
                    continue
                caps = _caps(multimodal=False, tools=True, reasoning=False, speed="ultra")
                models.append(_model(mid, mid, caps, m.get("context_window") or 131072))

        elif provider == "openrouter":
            # 1. Cek autentikasi key
            auth_url = "https://openrouter.ai/api/v1/auth/key"
            auth_req = urllib.request.Request(
                auth_url,
                headers={
                    "Authorization": f"Bearer {key}",
                    "User-Agent": "ContentStudio/3.8"
                }
            )
            with urllib.request.urlopen(auth_req, timeout=15) as resp:
                if resp.status != 200:
                    raise Exception(f"Autentikasi OpenRouter gagal (HTTP {resp.status})")

            # 2. Ambil daftar model free
            models_url = "https://openrouter.ai/api/v1/models"
            m_req = urllib.request.Request(models_url, headers={"User-Agent": "ContentStudio/3.8"})
            with urllib.request.urlopen(m_req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            catalog_verified_at = int(time.time())
            raw_models = data.get("data") or []
            for m in raw_models:
                mid = str(m.get("id") or "")
                pricing = m.get("pricing") or {}
                # Hanya varian :free dengan harga input DAN output nol.
                if _is_openrouter_free_model(m):
                    name = str(m.get("name") or mid)
                    architecture = m.get("architecture") or {}
                    modality = str(architecture.get("modality") or "")
                    supported_parameters = sorted({
                        str(value) for value in (m.get("supported_parameters") or [])
                        if isinstance(value, str)
                    })
                    caps = _caps(
                        multimodal="image" in modality,
                        tools=bool({"tools", "tool_choice"} & set(supported_parameters)),
                        reasoning="reasoning" in supported_parameters,
                        speed="fast",
                    )
                    model = _model(mid, name, caps, m.get("context_length") or 128000, free=True)
                    model["multimodal"] = "image" in modality
                    model["capability_evidence"] = {
                        "source": "openrouter_models_api",
                        "modality": modality,
                        "supported_parameters": supported_parameters,
                    }
                    model["pricing_evidence"] = {
                        "source": "openrouter_models_api",
                        "prompt": str(pricing.get("prompt")),
                        "completion": str(pricing.get("completion")),
                        "verified_at": catalog_verified_at,
                    }
                    models.append(model)
            if not any(m.get("id") == "openrouter/free" for m in models):
                models.append(_model(
                    "openrouter/free", "OpenRouter Free Router",
                    _caps(multimodal=True, tools=True, reasoning=False),
                    None, free=True
                ))

        elif provider == "custom":
            b_url = (base_url or resolve_base_url("custom", cfg)).strip().rstrip("/")
            m_id = (model_id or (cfg.get("custom") or {}).get("model_id") or "").strip()
            if not b_url:
                raise Exception("Base URL custom kosong")
            if not m_id:
                raise Exception("Model ID custom kosong")
            # Tes koneksi HTTP ringan
            test_url = f"{b_url}/models"
            headers = {"User-Agent": "ContentStudio/3.8"}
            if key:
                headers["Authorization"] = f"Bearer {key}"
            req = urllib.request.Request(test_url, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=15) as resp:
                    pass
            except urllib.error.HTTPError as he:
                # Bila 404 (beberapa provider tidak sediakan /models), coba options/head
                if he.code not in (200, 404, 405):
                    raise Exception(f"HTTP Error {he.code}: {he.reason}")
            caps = _caps(multimodal=bool((cfg.get("custom") or {}).get("multimodal")), tools=False, reasoning=False, speed="fast")
            models.append(_model(m_id, m_id, caps, 128000))

        if not models:
            raise Exception("Tidak ada model aktif yang ditemukan untuk akun ini")

        # Urutkan berdasarkan id/label
        models.sort(key=lambda x: x.get("label", ""))

        # Simpan verified_models ke config
        cfg.setdefault("verified_models", {})[provider] = models
        if api_key:
            if provider == "custom":
                cfg.setdefault("custom", {})["api_key"] = api_key
                if base_url:
                    cfg["custom"]["base_url"] = base_url
                if model_id:
                    cfg["custom"]["model_id"] = model_id
            else:
                cfg.setdefault("keys", {})[provider] = api_key
        if not save_config(cfg):
            return {
                "ok": False,
                "error": "Provider berhasil diuji, tetapi konfigurasi/kredensial gagal disimpan. Perubahan belum berlaku.",
            }

        return {"ok": True, "count": len(models), "models": models}

    except Exception as e:
        # Bersihkan verified_models jika gagal; laporkan jika invalidasi juga tidak durable.
        cfg.setdefault("verified_models", {})[provider] = []
        persisted = save_config(cfg)
        err_msg = str(e)
        if not persisted:
            err_msg = f"{err_msg}; katalog model lama gagal diinvalidasi dari penyimpanan"
        if "HTTP Error 401" in err_msg or "401" in err_msg:
            err_msg = "API Key tidak valid atau kedaluwarsa"
        elif "HTTP Error 403" in err_msg:
            err_msg = "Akses ditolak (kuota habis atau izin dibatasi)"
        elif "timed out" in err_msg.lower():
            err_msg = "Koneksi time out saat memverifikasi API"
        return {"ok": False, "error": err_msg}

def _read_stdin_json_object() -> Dict[str, Any]:
    """Read a secret-bearing JSON request from stdin, never from process argv."""
    raw = sys.stdin.read()
    if not raw.strip():
        raise ValueError("Payload stdin kosong")
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise ValueError("Payload stdin harus berupa object JSON")
    return payload


def cli_main(argv: Optional[List[str]] = None) -> int:
    import argparse
    import sys

    parser = argparse.ArgumentParser(prog="provider_config.py", description="ContentStudio Provider Catalog V3.8")
    sub = parser.add_subparsers(dest="cmd")
    p_models = sub.add_parser("models", help="Tampilkan katalog provider & model (JSON)")
    p_models.add_argument("--full", action="store_true", help="Sertakan semua metadata")
    p_set = sub.add_parser("set", help="Simpan provider/model aktif")
    p_set.add_argument("--provider", required=True)
    p_set.add_argument("--model", default="smart-auto")
    p_set.add_argument("--effort", default="medium", choices=["low", "medium", "high"])
    p_set.add_argument("--no-fallback", action="store_true")
    p_show = sub.add_parser("show", help="Tampilkan config (key dimasking)")
    p_settings = sub.add_parser("settings", help="Tampilkan settings hub (key dimasking)")
    p_save = sub.add_parser("save-settings", help="Simpan settings hub dari JSON")
    p_save.add_argument("--json", default=None, help="Legacy JSON input; prefer --stdin-json for secrets")
    p_save.add_argument("--stdin-json", action="store_true", help="Read JSON payload from stdin")
    p_test = sub.add_parser("test-provider", help="Verifikasi koneksi & fetch model live")
    p_test.add_argument("--provider", required=True)
    p_test.add_argument("--key", default="", help="Legacy key input; prefer --stdin-json")
    p_test.add_argument("--base-url", default=None)
    p_test.add_argument("--model-id", default=None)
    p_test.add_argument("--stdin-json", action="store_true", help="Read API key and provider options from stdin JSON")
    p_cli_status = sub.add_parser("cli-status", help="Status autentikasi nyata CLI (JSON)")
    p_cli_status.add_argument("--provider", required=True)
    p_cli_status.add_argument("--force", action="store_true")
    p_cli_login = sub.add_parser("cli-login", help="Mulai sesi login CLI interaktif (headless) dan tampilkan URL")
    p_cli_login.add_argument("--provider", required=True)
    p_cli_login.add_argument("--wait", type=int, default=CLI_LOGIN_URL_WAIT_SECONDS)
    p_cli_login_status = sub.add_parser("cli-login-status", help="Status sesi login CLI (JSON)")
    p_cli_login_status.add_argument("--provider", required=True)
    p_cli_login_code = sub.add_parser("cli-login-code", help="Kirim kode otorisasi ke sesi login CLI")
    p_cli_login_code.add_argument("--provider", required=True)
    p_cli_login_code.add_argument("--code", default=None, help="Legacy code input; prefer --stdin-json")
    p_cli_login_code.add_argument("--stdin-json", action="store_true", help="Read authorization code from stdin JSON")
    p_cli_login_code.add_argument("--wait", type=int, default=25)

    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    if args.cmd == "set":
        ok = set_active(args.provider, args.model, args.effort, not args.no_fallback)
        print(json.dumps({"status": "ok" if ok else "error"}, ensure_ascii=False))
        return 0 if ok else 1
    if args.cmd == "show":
        print(json.dumps(load_config(), indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "settings":
        print(json.dumps(sanitized_settings(), indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "save-settings":
        try:
            payload = _read_stdin_json_object() if args.stdin_json else json.loads(args.json or "")
        except Exception:
            print(json.dumps({"status": "error", "error": "JSON tidak valid"}))
            return 1
        print(json.dumps({"status": "ok", **apply_settings(payload)}, ensure_ascii=False))
        return 0
    if args.cmd == "test-provider":
        try:
            request = _read_stdin_json_object() if args.stdin_json else {}
        except Exception:
            print(json.dumps({"ok": False, "error": "Payload verifikasi provider tidak valid"}))
            return 1
        requested_provider = str(request.get("provider") or args.provider).strip().lower()
        if requested_provider != args.provider.strip().lower():
            print(json.dumps({"ok": False, "error": "Provider payload tidak cocok"}))
            return 1
        key = str(request.get("api_key") or request.get("key") or args.key or "").strip()
        base_url = str(request.get("base_url") or args.base_url or "").strip() or None
        model_id = str(request.get("model_id") or request.get("model") or args.model_id or "").strip() or None
        res = verify_and_fetch_models(args.provider, key, base_url, model_id)
        print(json.dumps(res, ensure_ascii=False))
        return 0 if res.get("ok") else 1
    if args.cmd == "cli-status":
        res = provider_status(args.provider, force=args.force)
        print(json.dumps({"status": "ok", **res}, ensure_ascii=False))
        return 0
    if args.cmd == "cli-login":
        res = start_cli_login_session(args.provider, wait_seconds=args.wait)
        print(json.dumps(res, ensure_ascii=False))
        return 0 if res.get("ok") else 1
    if args.cmd == "cli-login-status":
        res = cli_login_status(args.provider)
        print(json.dumps(res, ensure_ascii=False))
        return 0
    if args.cmd == "cli-login-code":
        try:
            request = _read_stdin_json_object() if args.stdin_json else {}
        except Exception:
            print(json.dumps({"ok": False, "error": "Payload kode otorisasi tidak valid"}))
            return 1
        code = str(request.get("code") or args.code or "").strip()
        if not code:
            print(json.dumps({"ok": False, "error": "Kode otorisasi kosong"}))
            return 1
        res = submit_cli_login_code(args.provider, code, wait_seconds=args.wait)
        print(json.dumps(res, ensure_ascii=False))
        return 0 if res.get("ok") else 1

    data = catalog()
    if not getattr(args, "full", False):
        for p in data["providers"]:
            p.pop("models", None)
    print(json.dumps(data, indent=2, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    raise SystemExit(cli_main())
