#!/usr/bin/env python3
"""
ContentStudio Centralized Runtime & Android-Safe Environment (engine/runtime.py)
Sprint H: Sumber kebenaran tunggal untuk resolusi path, binary toolchain,
          dan konfigurasi environment APK Chaquopy / CLI.
"""

import os
import sys
import tempfile
from typing import Dict, Any, Optional

def get_root_dir() -> str:
    """Membaca CONTENTSTUDIO_ROOT dari environment atau fallback ke parent engine/."""
    env_root = os.environ.get("CONTENTSTUDIO_ROOT")
    if env_root and os.path.isdir(env_root):
        return os.path.abspath(env_root)
    # Fallback ke direktori induk dari folder engine/
    current_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.abspath(os.path.dirname(current_dir))

def _resolve_media_binary(name: str, env_name: str) -> str:
    """Resolve a media binary only from an explicit executable or the runtime PATH."""
    import shutil

    env_bin = os.environ.get(env_name, "").strip()
    if env_bin and os.path.isfile(env_bin) and os.access(env_bin, os.X_OK):
        return os.path.realpath(env_bin)

    located = shutil.which(name)
    if located and os.path.isfile(located) and os.access(located, os.X_OK):
        return os.path.realpath(located)

    prefix = (os.environ.get("PREFIX") or os.environ.get("TERMUX_PREFIX") or "").strip()
    if prefix:
        candidate = os.path.join(prefix, "bin", name)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return os.path.realpath(candidate)

    system_candidate = os.path.join("/system/bin", name)
    if os.path.isfile(system_candidate) and os.access(system_candidate, os.X_OK):
        return os.path.realpath(system_candidate)
    return name


def get_ffmpeg_bin() -> str:
    """Resolve FFmpeg from the active runtime instead of a stale package-specific path."""
    return _resolve_media_binary("ffmpeg", "FFMPEG_BIN")


def get_ffprobe_bin() -> str:
    """Resolve FFprobe from the active runtime instead of a stale package-specific path."""
    return _resolve_media_binary("ffprobe", "FFPROBE_BIN")

def get_output_base_dir() -> str:
    """Membaca base output direktori dari CONTENTSTUDIO_OUT_DIR atau fallback Android-safe."""
    env_out = os.environ.get("CONTENTSTUDIO_OUT_DIR")
    if env_out:
        return os.path.abspath(env_out)
    external_out = "/sdcard/ContentStudio/out"
    if os.path.isdir(external_out) and os.access(external_out, os.W_OK):
        return external_out
    return os.path.join(get_root_dir(), "out")

def get_inbox_dir() -> str:
    """Membaca direktori inbox ContentStudio."""
    env_inbox = os.environ.get("CONTENTSTUDIO_INBOX_DIR")
    if env_inbox:
        return os.path.abspath(env_inbox)
    external_inbox = "/sdcard/ContentStudio/inbox"
    if os.path.isdir(external_inbox) and os.access(external_inbox, os.R_OK | os.W_OK):
        return external_inbox
    return os.path.join(get_root_dir(), "inbox")

def get_fonts_dir() -> str:
    """Membaca direktori fonts ContentStudio."""
    return os.path.join(get_root_dir(), "assets", "fonts")

def get_assets_dir() -> str:
    """Membaca direktori assets ContentStudio (memprioritaskan persistent storage jika ada)."""
    if os.path.exists("/sdcard/ContentStudio/assets") and os.access("/sdcard/ContentStudio/assets", os.W_OK):
        return "/sdcard/ContentStudio/assets"
    return os.path.join(get_root_dir(), "assets")

def get_workspaces_dir() -> str:
    """Membaca direktori workspaces ContentStudio (memprioritaskan persistent storage jika ada)."""
    if os.path.exists("/sdcard/ContentStudio/workspaces") and os.access("/sdcard/ContentStudio/workspaces", os.W_OK):
        return "/sdcard/ContentStudio/workspaces"
    return os.path.join(get_root_dir(), "workspaces")

def get_workspace_dir(project: str) -> str:
    """Resolve one workspace and reject traversal or symlink escapes."""
    raw_name = str(project or "").strip()
    if (
        not raw_name
        or raw_name in {".", ".."}
        or os.path.basename(raw_name) != raw_name
        or "/" in raw_name
        or chr(92) in raw_name
        or any(ord(ch) < 32 for ch in raw_name)
    ):
        raise ValueError("Nama workspace tidak valid")

    base_dir = os.path.realpath(get_workspaces_dir())
    candidate_dir = os.path.join(base_dir, raw_name)
    if os.path.islink(candidate_dir):
        raise ValueError("Workspace symlink tidak diizinkan")
    target_dir = os.path.realpath(candidate_dir)
    if os.path.commonpath((base_dir, target_dir)) != base_dir or target_dir == base_dir:
        raise ValueError("Akses direktori di luar workspaces dilarang")
    return target_dir


def get_skills_dir() -> str:
    """Membaca direktori skills ContentStudio (memprioritaskan persistent storage jika ada)."""
    if os.path.exists("/sdcard/ContentStudio/skills") and os.access("/sdcard/ContentStudio/skills", os.W_OK):
        return "/sdcard/ContentStudio/skills"
    p_skills = os.path.join(get_root_dir(), "skills")
    if os.path.exists(p_skills):
        return p_skills
    return os.path.join(get_root_dir(), ".agents", "skills")

def get_cache_dir() -> str:
    """Membaca direktori cache ContentStudio."""
    return os.path.join(get_root_dir(), ".cache")

def resolve_path(path: str) -> str:
    """Mengatasi path Linux virtual /tmp/ yang dialihkan ke $TMPDIR pada Android."""
    if not path:
        return path
    if path.startswith("/tmp/") and not os.path.exists("/tmp"):
        rel = os.path.relpath(path, "/tmp")
        resolved = os.path.join(tempfile.gettempdir(), rel)
        os.makedirs(os.path.dirname(resolved), exist_ok=True)
        return resolved
    return os.path.abspath(path)

def load_runtime_env() -> Dict[str, str]:
    """Membaca environment variables dengan fallback ke .env di root ContentStudio."""
    env_vars = dict(os.environ)
    env_file = os.path.join(get_root_dir(), ".env")
    if os.path.exists(env_file):
        try:
            with open(env_file, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip("'\"")
                    if k and k not in env_vars:
                        env_vars[k] = v
                    elif k and not env_vars.get(k):
                        env_vars[k] = v
        except Exception:
            pass
    return env_vars
