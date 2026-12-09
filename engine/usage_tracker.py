#!/usr/bin/env python3
"""
ContentStudio Live Quota & Official Limits Tracker (V3.7)

Menyimpan ledger pemakaian di `config/usage_ledger.json`, menghitung batas
harian/bulanan, membaca header rate limit nyata (`x-ratelimit-*`, `retry-after`),
dan menyediakan status `ok` / `warning` / `exhausted` siap tampil di UI.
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


import json
import os
import re
import stat
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Iterator, List, Optional, Tuple

try:
    import fcntl
except ImportError:  # pragma: no cover - the Android/Linux runtime provides fcntl.
    fcntl = None


from engine.runtime import get_root_dir

LEDGER_REL_PATH = os.path.join("config", "usage_ledger.json")

_LEDGER_THREAD_LOCK = threading.RLock()


@contextmanager
def _ledger_file_lock(path: Optional[str] = None) -> Iterator[None]:
    """Serialize ledger operations across threads and processes.

    The adjacent lock file is intentionally stable and is never unlinked:
    replacing its inode could let two processes hold different locks for the
    same ledger path. Android/Termux and the supported CI runtime are POSIX.
    """
    if fcntl is None:
        raise RuntimeError("Cross-process quota ledger locking is unavailable")

    ledger_path = os.path.abspath(path or get_ledger_path())
    parent = os.path.dirname(ledger_path) or "."
    os.makedirs(parent, exist_ok=True)
    lock_path = ledger_path + ".lock"

    with _LEDGER_THREAD_LOCK:
        flags = (
            os.O_CREAT
            | os.O_RDWR
            | getattr(os, "O_CLOEXEC", 0)
            | getattr(os, "O_NOFOLLOW", 0)
        )
        fd = os.open(lock_path, flags, 0o600)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise OSError("Quota ledger lock path is not a regular file")
            fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)



# Baseline resmi (konservatif) — bisa diperbarui otomatis dari header / endpoint /models.
BASELINE_LIMITS: Dict[str, Dict[str, Any]] = {
    "antigravity": {"period": "dynamic", "rpm": 0, "requests_per_day": 0, "requests_per_month": 0,
                    "tokens_per_day": 0, "unit": "CLI lokal", "note": "Mengikuti kuota CLI bawaan"},
    "cline": {"period": "dynamic", "rpm": 0, "requests_per_day": 0, "requests_per_month": 0,
              "tokens_per_day": 0, "unit": "CLI lokal", "note": "Headless agent lokal"},
    "gemini": {"period": "dynamic", "rpm": 10, "requests_per_day": 250, "requests_per_month": 0,
               "tokens_per_day": 0, "unit": "req/hari", "note": "AI Studio free tier"},
    "groq": {"period": "dynamic", "rpm": 30, "requests_per_day": 1000, "requests_per_month": 0,
             "tokens_per_day": 0, "unit": "req/hari", "note": "Free tier per model"},
    "mistral": {"period": "monthly", "rpm": 60, "requests_per_day": 0, "requests_per_month": 1000,
                "tokens_per_day": 0, "unit": "req/bulan", "note": "Free mode eksperimental"},
    "zai": {"period": "dynamic", "rpm": 20, "requests_per_day": 500, "requests_per_month": 0,
            "tokens_per_day": 0, "unit": "req/hari", "note": "GLM Flash free"},
    "cohere": {"period": "monthly", "rpm": 20, "requests_per_day": 0, "requests_per_month": 1000,
               "tokens_per_day": 0, "unit": "req/bulan", "note": "Trial key"},
    "nvidia": {"period": "dynamic", "rpm": 40, "requests_per_day": 1000, "requests_per_month": 0,
               "tokens_per_day": 0, "unit": "req/hari", "note": "NIM free credits"},
    "sambanova": {"period": "dynamic", "rpm": 20, "requests_per_day": 500, "requests_per_month": 0,
                  "tokens_per_day": 0, "unit": "req/hari", "note": "Cloud free tier"},
    "cloudflare": {"period": "daily", "rpm": 0, "requests_per_day": 0, "requests_per_month": 0,
                   "tokens_per_day": 10000, "unit": "Neurons/hari", "note": "Workers AI free neurons"},
    "openrouter": {"period": "dynamic", "rpm": 20, "requests_per_day": 50, "requests_per_month": 0,
                   "tokens_per_day": 0, "unit": "req/hari", "note": "Free model :free"},
    "custom": {"period": "dynamic", "rpm": 0, "requests_per_day": 0, "requests_per_month": 0,
               "tokens_per_day": 0, "unit": "custom", "note": "Mengikuti penyedia kustom"},
}


def get_ledger_path() -> str:
    return os.path.join(get_root_dir(), LEDGER_REL_PATH)


def _today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _month() -> str:
    return datetime.now().strftime("%Y-%m")


def default_ledger() -> Dict[str, Any]:
    return {
        "version": 1,
        "day": _today(),
        "month": _month(),
        "providers": {},
        "last_sync": "",
    }


def _empty_provider() -> Dict[str, Any]:
    return {
        "requests_today": 0,
        "tokens_today": 0,
        "requests_month": 0,
        "tokens_month": 0,
        "last_used_at": "",
        "models": {},
        "limits": {},
        "live_limits": {},
        "retry_after_until": 0,
        "request_timestamps": [],
        "synced_at": "",
        "errors": 0,
    }


def load_ledger() -> Dict[str, Any]:
    path = get_ledger_path()
    if not os.path.exists(path):
        return default_ledger()

    try:
        with open(path, "r", encoding="utf-8") as f:
            data: Any = json.load(f)
    except Exception as exc:
        # Never reset a damaged quota ledger to zero: doing so would silently
        # make an exhausted provider appear to have its full free allowance.
        raise RuntimeError("Usage ledger tidak dapat dibaca; pemilihan provider dihentikan.") from exc

    if not isinstance(data, dict) or not isinstance(data.get("providers"), dict):
        raise RuntimeError("Struktur usage ledger tidak valid; pemilihan provider dihentikan.")

    ledger = default_ledger()
    ledger["providers"] = data["providers"]
    ledger["last_sync"] = str(data.get("last_sync") or "")
    required_counters = (
        "requests_today", "tokens_today", "requests_month", "tokens_month",
        "retry_after_until",
    )
    optional_objects = ("models", "limits", "live_limits")
    for pid, val in list(ledger["providers"].items()):
        if not isinstance(pid, str) or not pid.strip() or not isinstance(val, dict):
            raise RuntimeError(f"Data kuota provider {pid} tidak valid; pemilihan provider dihentikan.")

        # Do not fill missing usage counters with zero: a truncated record could
        # otherwise restore a provider's free allowance. Accept only integral,
        # non-negative JSON numbers (bool is an int subclass in Python).
        for field in required_counters:
            value = val.get(field)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise RuntimeError(
                    f"Data kuota provider {pid} tidak valid pada {field}; pemilihan provider dihentikan."
                )
        for field in optional_objects:
            if field in val and not isinstance(val[field], dict):
                raise RuntimeError(
                    f"Data kuota provider {pid} tidak valid pada {field}; pemilihan provider dihentikan."
                )
        timestamps = val.get("request_timestamps", [])
        if (
            not isinstance(timestamps, list)
            or any(
                isinstance(item, bool)
                or not isinstance(item, (int, float))
                or item < 0
                for item in timestamps
            )
        ):
            raise RuntimeError(
                f"Data kuota provider {pid} tidak valid pada request_timestamps; pemilihan provider dihentikan."
            )

        base = _empty_provider()
        base.update(val)
        ledger["providers"][pid] = base
    if data.get("day") != _today():
        for p in ledger["providers"].values():
            p["requests_today"] = 0
            p["tokens_today"] = 0
        ledger["day"] = _today()
    if data.get("month") != _month():
        for p in ledger["providers"].values():
            p["requests_month"] = 0
            p["tokens_month"] = 0
        ledger["month"] = _month()
    return ledger


def _save_ledger_unlocked(ledger: Dict[str, Any], path: str) -> bool:
    """Persist under the caller's ledger lock; never replace damaged history."""
    tmp = None
    try:
        parent = os.path.dirname(path) or "."
        os.makedirs(parent, exist_ok=True)

        if os.path.exists(path):
            load_ledger()

        fd, tmp = tempfile.mkstemp(prefix=".usage-ledger-", suffix=".tmp", dir=parent)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(ledger, stream, indent=2, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
        tmp = None

        try:
            dir_fd = os.open(parent, os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except (AttributeError, OSError):
            pass
        return True
    except (OSError, TypeError, ValueError, RuntimeError):
        return False
    finally:
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def save_ledger(ledger: Dict[str, Any]) -> bool:
    """Persist quota state atomically while holding the cross-process lock."""
    path = os.path.abspath(get_ledger_path())
    try:
        with _ledger_file_lock(path):
            return _save_ledger_unlocked(ledger, path)
    except (OSError, RuntimeError):
        return False


@contextmanager
def _ledger_transaction() -> Iterator[Dict[str, Any]]:
    """Lock, reload the latest ledger, and atomically commit one mutation."""
    path = os.path.abspath(get_ledger_path())
    with _ledger_file_lock(path):
        ledger = load_ledger()
        yield ledger
        if not _save_ledger_unlocked(ledger, path):
            raise OSError("Usage ledger could not be persisted; existing data was preserved")

def _provider_entry(ledger: Dict[str, Any], provider: str) -> Dict[str, Any]:
    pid = (provider or "").lower()
    entry = ledger["providers"].get(pid)
    if not isinstance(entry, dict):
        entry = _empty_provider()
        ledger["providers"][pid] = entry
    for key, val in _empty_provider().items():
        entry.setdefault(key, val)
    return entry


def _apply_usage(
    entry: Dict[str, Any],
    model: str = "",
    tokens: int = 0,
    requests: int = 0,
    error: bool = False,
) -> None:
    request_count = max(0, int(requests))
    token_count = max(0, int(tokens))
    now = time.time()
    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    entry["requests_today"] = int(entry.get("requests_today") or 0) + request_count
    entry["requests_month"] = int(entry.get("requests_month") or 0) + request_count
    entry["tokens_today"] = int(entry.get("tokens_today") or 0) + token_count
    entry["tokens_month"] = int(entry.get("tokens_month") or 0) + token_count
    entry["last_used_at"] = now_iso
    if error:
        entry["errors"] = int(entry.get("errors") or 0) + 1

    if request_count:
        recent = [
            float(ts) for ts in (entry.get("request_timestamps") or [])
            if float(ts) > now - 60
        ]
        recent.extend([now] * request_count)
        entry["request_timestamps"] = recent[-240:]

    if model:
        models = entry.get("models")
        if not isinstance(models, dict):
            models = {}
        model_entry = models.get(model) if isinstance(models.get(model), dict) else {}
        model_entry["requests"] = int(model_entry.get("requests") or 0) + request_count
        model_entry["tokens"] = int(model_entry.get("tokens") or 0) + token_count
        model_entry["last_used_at"] = now_iso
        models[model] = model_entry
        entry["models"] = models


def reserve_request(provider: str, model: str = "") -> Tuple[bool, Dict[str, Any]]:
    """Atomically reserve one provider request before network I/O.

    This closes the quota-check/request race between concurrent chat workers.
    A rejected reservation does not increment usage or call the provider.
    """
    with _ledger_transaction() as ledger:
        entry = _provider_entry(ledger, provider)
        status = _quota_status_from_entry(provider, model, entry)
        if status.get("status") not in ("ok", "warning"):
            return False, status
        _apply_usage(entry, model=model, requests=1)
        return True, status


def record_usage(provider: str, model: str = "", tokens: int = 0, requests: int = 1,
                 error: bool = False) -> Dict[str, Any]:
    with _ledger_transaction() as ledger:
        entry = _provider_entry(ledger, provider)
        _apply_usage(entry, model=model, tokens=tokens, requests=requests, error=error)
    return entry


def _num(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        return float(str(value).strip())
    except Exception:
        return None


def _epoch_from_header(value: str) -> int:
    val = str(value or "").strip()
    if not val:
        return 0
    if re.fullmatch(r"\d+(\.\d+)?", val):
        num = float(val)
        if num > 1e12:
            return int(num / 1000)
        if num > 1e9:
            return int(num)
    try:
        from email.utils import parsedate_to_datetime
        return int(parsedate_to_datetime(val).timestamp())
    except Exception:
        pass
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return int(datetime.strptime(val, fmt).timestamp())
        except Exception:
            continue
    return 0


def update_from_headers(provider: str, headers: Any, model: str = "") -> Dict[str, Any]:
    """Baca header rate limit nyata dan simpan batas aktual + retry-after."""
    h = {str(k).lower(): str(v) for k, v in (headers or {}).items()} if hasattr(headers, "items") else {}
    with _ledger_transaction() as ledger:
        entry = _provider_entry(ledger, provider)
        live = entry.get("live_limits") if isinstance(entry.get("live_limits"), dict) else {}
        if model:
            live.setdefault("models", {})
            live["models"].setdefault(model, {})
            target = live["models"][model]
        else:
            target = live

        retry_after_deadline: Optional[int] = None
        retry_after_seconds: Optional[int] = None
        mapping = {
            "requests_limit": ["x-ratelimit-limit-requests", "x-ratelimit-limit"],
            "requests_remaining": ["x-ratelimit-remaining-requests", "x-ratelimit-remaining"],
            "tokens_limit": ["x-ratelimit-limit-tokens", "x-ratelimit-token-limit"],
            "tokens_remaining": ["x-ratelimit-remaining-tokens", "x-ratelimit-token-remaining"],
            "reset_at": ["x-ratelimit-reset-requests", "x-ratelimit-reset", "x-ratelimit-reset-tokens"],
            "retry_after": ["retry-after"],
        }
        for out_key, candidates in mapping.items():
            for cand in candidates:
                if cand in h:
                    raw = h[cand]
                    if out_key in ("reset_at", "retry_after"):
                        num = _num(raw)
                        if num is None:
                            parsed_time = _epoch_from_header(raw)
                            if out_key == "retry_after":
                                retry_after_deadline = parsed_time
                            else:
                                target[out_key] = parsed_time
                        elif out_key == "retry_after":
                            retry_after_seconds = max(0, int(num))
                        else:
                            target[out_key] = int(num) if num > 1e9 else int(time.time() + num)
                    else:
                        n = _num(raw)
                        if n is not None:
                            target[out_key] = int(n)
                    break

        for key in (
            "requests_limit", "requests_remaining", "tokens_limit",
            "tokens_remaining", "reset_at",
        ):
            if target.get(key) is not None:
                live[key] = target[key]

        now = int(time.time())
        remaining = target.get("requests_remaining")
        if retry_after_deadline is not None:
            entry["retry_after_until"] = max(0, retry_after_deadline)
        elif retry_after_seconds is not None:
            entry["retry_after_until"] = now + retry_after_seconds if retry_after_seconds > 0 else 0
        elif remaining is not None and int(remaining) > 0:
            entry["retry_after_until"] = 0
        elif remaining is not None and int(remaining) <= 0:
            reset_at = int(target.get("reset_at") or 0)
            entry["retry_after_until"] = reset_at if reset_at > now else now + 60
        entry["live_limits"] = live
        entry["synced_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    return entry


def _limits_for(provider: str, entry: Dict[str, Any]) -> Dict[str, Any]:
    limits = dict(BASELINE_LIMITS.get((provider or "").lower(), BASELINE_LIMITS["custom"]))
    live = entry.get("live_limits") if isinstance(entry.get("live_limits"), dict) else {}
    models_live = live.get("models") if isinstance(live.get("models"), dict) else {}
    if models_live:
        latest = list(models_live.values())[-1]
        if isinstance(latest, dict):
            live = {**live, **latest}
    if live.get("requests_limit"):
        limits["requests_per_day"] = int(live["requests_limit"])
        limits["period"] = "dynamic"
        limits["unit"] = "req/hari"
    if live.get("tokens_limit"):
        limits["tokens_per_day"] = int(live["tokens_limit"])
        limits["unit"] = "token/hari"
    return limits


def _quota_status_from_entry(provider: str, model: str, entry: Dict[str, Any]) -> Dict[str, Any]:
    limits = _limits_for(provider, entry)
    period = limits.get("period") or "dynamic"

    used = 0
    limit = 0
    unit = limits.get("unit") or "req/hari"
    if period == "monthly" and limits.get("requests_per_month"):
        used, limit = int(entry.get("requests_month") or 0), int(limits["requests_per_month"])
    elif limits.get("tokens_per_day"):
        used, limit = int(entry.get("tokens_today") or 0), int(limits["tokens_per_day"])
    elif limits.get("requests_per_day"):
        used, limit = int(entry.get("requests_today") or 0), int(limits["requests_per_day"])
    elif limits.get("requests_per_month"):
        used, limit = int(entry.get("requests_month") or 0), int(limits["requests_per_month"])

    now = time.time()
    rpm = max(0, int(limits.get("rpm") or 0))
    timestamps = entry.get("request_timestamps")
    if not isinstance(timestamps, list):
        timestamps = []
    recent = [
        float(ts) for ts in timestamps
        if isinstance(ts, (int, float)) and not isinstance(ts, bool)
        and now - 60 < float(ts) <= now
    ]
    requests_last_minute = len(recent)
    rpm_exhausted = rpm > 0 and requests_last_minute >= rpm
    rpm_retry_until = int(min(recent) + 60) if rpm_exhausted and recent else 0

    percent = round((used / limit) * 100.0, 1) if limit > 0 else 0.0
    retry_until = max(int(entry.get("retry_after_until") or 0), rpm_retry_until)
    exhausted = bool(retry_until and retry_until > now)
    if limit > 0 and used >= limit:
        exhausted = True
    if rpm_exhausted:
        exhausted = True
    if exhausted:
        status = "exhausted"
    elif percent >= 80.0:
        status = "warning"
    else:
        status = "ok"

    if limit > 0:
        label = f"{used} / {limit} {unit}"
    else:
        label = f"{used} {unit} (dinamis)"
    if rpm > 0:
        label += f" | {requests_last_minute}/{rpm} req/menit"
    if exhausted and retry_until > now:
        mins = max(1, int((retry_until - now) / 60))
        label += f" | tunggu {mins}m"
    if status == "warning":
        label += " | mendekati batas"

    return {
        "provider": (provider or "").lower(),
        "model": model,
        "status": status,
        "percent": percent,
        "used": used,
        "limit": limit,
        "unit": unit,
        "period": period,
        "label": label,
        "requests_today": int(entry.get("requests_today") or 0),
        "requests_last_minute": requests_last_minute,
        "rpm": rpm,
        "tokens_today": int(entry.get("tokens_today") or 0),
        "requests_month": int(entry.get("requests_month") or 0),
        "tokens_month": int(entry.get("tokens_month") or 0),
        "last_used_at": entry.get("last_used_at") or "",
        "synced_at": entry.get("synced_at") or "",
        "retry_after_until": int(retry_until),
        "limits": limits,
        "live_limits": entry.get("live_limits") or {},
    }


def quota_status(provider: str, model: str = "") -> Dict[str, Any]:
    ledger = load_ledger()
    entry = _provider_entry(ledger, provider)
    return _quota_status_from_entry(provider, model, entry)


def summary(provider_ids: Optional[List[str]] = None) -> Dict[str, Any]:
    from engine.provider_config import PROVIDER_IDS
    ids = provider_ids or list(PROVIDER_IDS)
    rows = [quota_status(p) for p in ids]
    return {
        "day": _today(),
        "month": _month(),
        "providers": {r["provider"]: r for r in rows},
        "last_sync": load_ledger().get("last_sync", ""),
    }


def is_available(provider: str) -> bool:
    """Return True only when quota state is explicitly usable; fail closed on errors."""
    try:
        status = quota_status(provider).get("status")
        return isinstance(status, str) and status.lower() in ("ok", "warning")
    except Exception:
        return False


def mark_retry_after(provider: str, seconds: int = 60) -> None:
    with _ledger_transaction() as ledger:
        entry = _provider_entry(ledger, provider)
        entry["retry_after_until"] = int(time.time()) + max(1, int(seconds))



LIVE_MODEL_ENDPOINTS: Dict[str, str] = {
    "gemini": "https://generativelanguage.googleapis.com/v1beta/models",
    "groq": "https://api.groq.com/openai/v1/models",
    "mistral": "https://api.mistral.ai/v1/models",
    "nvidia": "https://integrate.api.nvidia.com/v1/models",
    "sambanova": "https://api.sambanova.ai/v1/models",
    "openrouter": "https://openrouter.ai/api/v1/models",
}


def _http_get_json(url: str, headers: Dict[str, str], timeout: float = 8.0) -> Any:
    """Fetch a known provider endpoint without forwarding credentials off-origin."""
    import urllib.parse
    import urllib.request

    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Provider catalog URL must be a valid HTTPS origin")

    class _SameOriginHTTPSRedirectHandler(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, response_headers, newurl):
            target = urllib.parse.urlsplit(newurl)
            source_port = parsed.port or 443
            target_port = target.port or (443 if target.scheme == "https" else 80)
            if (
                target.scheme != "https"
                or target.hostname != parsed.hostname
                or target_port != source_port
                or target.username
                or target.password
            ):
                raise ValueError("Cross-origin or insecure provider redirect was blocked")
            return super().redirect_request(req, fp, code, msg, response_headers, newurl)

    req = urllib.request.Request(url, headers=headers, method="GET")
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _SameOriginHTTPSRedirectHandler(),
    )
    with opener.open(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def refresh_live_catalog_and_limits() -> Dict[str, Any]:
    """Tarik model gratis terbaru + kuota key dari endpoint resmi (best effort)."""
    from engine.provider_config import load_config, resolve_key, save_config, _is_openrouter_free_model

    cfg = load_config()
    updates: Dict[str, Any] = {"synced": [], "failed": [], "models_added": {}}

    # Preserve the previous fail-closed behavior: validate the persisted
    # ledger before making provider requests, but do not hold the lock while
    # waiting on network I/O.
    with _ledger_file_lock():
        load_ledger()
    ledger_updates: Dict[str, Dict[str, Any]] = {}

    for provider, url in LIVE_MODEL_ENDPOINTS.items():
        key = resolve_key(provider, cfg)
        if not key:
            continue
        headers = {"Authorization": f"Bearer {key}", "Accept": "application/json"}
        if provider == "gemini":
            # Gemini API credentials must never be placed in the URL/query string.
            headers = {"x-goog-api-key": key, "Accept": "application/json"}
        try:
            data = _http_get_json(url, headers)
            models: List[Dict[str, Any]] = []
            if provider == "gemini":
                for item in (data.get("models") or []):
                    methods = item.get("supportedGenerationMethods") or []
                    if "generateContent" not in methods:
                        continue
                    mid = str(item.get("name") or "").replace("models/", "")
                    if not mid:
                        continue
                    models.append({
                        "id": mid,
                        "label": item.get("displayName") or mid,
                        "multimodal": False,
                        "capabilities": {"multimodal": False, "tools": False, "reasoning": False,
                                         "speed": "fast", "coding": False},
                    })
            elif provider == "openrouter":
                for item in (data.get("data") or []):
                    if not _is_openrouter_free_model(item):
                        continue
                    mid = str(item.get("id") or "")
                    if not mid:
                        continue
                    architecture = item.get("architecture") or {}
                    modality = str(architecture.get("modality") or "")
                    supported_parameters = sorted({
                        str(value) for value in (item.get("supported_parameters") or [])
                        if isinstance(value, str)
                    })
                    models.append({
                        "id": mid,
                        "label": item.get("name") or mid,
                        "multimodal": "image" in modality,
                        "capabilities": {
                            "multimodal": "image" in modality,
                            "tools": bool({"tools", "tool_choice"} & set(supported_parameters)),
                            "reasoning": "reasoning" in supported_parameters,
                            "speed": "fast",
                            "coding": False,
                        },
                        "capability_evidence": {
                            "source": "openrouter_models_api",
                            "modality": modality,
                            "supported_parameters": supported_parameters,
                        },
                        "context_window": item.get("context_length"),
                    })
            else:
                for item in (data.get("data") or []):
                    mid = str(item.get("id") or "")
                    if mid:
                        models.append({"id": mid, "label": mid, "multimodal": False,
                                       "capabilities": {"multimodal": False, "tools": False,
                                                        "reasoning": False, "speed": "fast", "coding": False}})
            if models:
                cfg.setdefault("dynamic_models", {})[provider] = models[:200]
                updates["models_added"][provider] = len(models)
            ledger_updates.setdefault(provider, {})["synced_at"] = (
                datetime.now(timezone.utc).replace(microsecond=0).isoformat()
            )
            updates["synced"].append(provider)
        except Exception as exc:
            updates["failed"].append({"provider": provider, "error": str(exc)[:160]})

    # Kuota key OpenRouter (opsional, hanya bila key tersedia).
    or_key = resolve_key("openrouter", cfg)
    if or_key:
        try:
            data = _http_get_json("https://openrouter.ai/api/v1/auth/key",
                                  {"Authorization": f"Bearer {or_key}"})
            d = data.get("data") or {}
            ledger_updates["openrouter"] = {
                "live_limits": {
                    "requests_limit": d.get("rate_limit", {}).get("requests"),
                    "requests_remaining": None,
                    "usage": d.get("usage"),
                    "limit": d.get("limit"),
                    "is_free_tier": d.get("is_free_tier"),
                },
                "synced_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            }
        except Exception:
            pass

    cfg["updated_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    if not save_config(cfg):
        updates["failed"].append({
            "provider": "provider_config",
            "error": "Live model catalog could not be persisted; previous provider settings were preserved",
        })
        return updates
    try:
        # Reload only after network calls complete; commit metadata deltas onto
        # the latest quota counters so concurrent usage writes are not lost.
        with _ledger_transaction() as ledger:
            for provider, delta in ledger_updates.items():
                entry = _provider_entry(ledger, provider)
                if isinstance(delta.get("live_limits"), dict):
                    current_live = entry.get("live_limits")
                    merged_live = dict(current_live) if isinstance(current_live, dict) else {}
                    merged_live.update({
                        key: value
                        for key, value in delta["live_limits"].items()
                        if value is not None
                    })
                    entry["live_limits"] = merged_live
                if delta.get("synced_at"):
                    entry["synced_at"] = delta["synced_at"]
            ledger["last_sync"] = cfg["updated_at"]
        updates["last_sync"] = cfg["updated_at"]
    except Exception as exc:
        updates["failed"].append({
            "provider": "usage_ledger",
            "error": str(exc)[:160] or "Quota ledger could not be persisted",
        })
    return updates


def cli_main(argv: Optional[List[str]] = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="usage_tracker.py", description="ContentStudio Quota Tracker V3.7")
    sub = parser.add_subparsers(dest="cmd")
    p_status = sub.add_parser("status", help="Ringkasan kuota semua provider (JSON)")
    p_status.add_argument("--provider", default=None)
    p_headers = sub.add_parser("headers", help="Simulasi/pembaruan batas dari header (JSON string)")
    p_headers.add_argument("--provider", required=True)
    p_headers.add_argument("--headers", required=True)
    p_headers.add_argument("--model", default="")
    p_sync = sub.add_parser("refresh", help="Sinkronisasi live katalog & limit")
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    if args.cmd == "refresh":
        print(json.dumps(refresh_live_catalog_and_limits(), indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "headers":
        try:
            headers = json.loads(args.headers)
        except Exception:
            print(json.dumps({"status": "error", "message": "headers bukan JSON valid"}))
            return 1
        update_from_headers(args.provider, headers, args.model)
        print(json.dumps(quota_status(args.provider, args.model), indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "status" and args.provider:
        print(json.dumps(quota_status(args.provider), indent=2, ensure_ascii=False))
        return 0
    print(json.dumps(summary(), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(cli_main())
