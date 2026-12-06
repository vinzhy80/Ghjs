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

def get_ffmpeg_bin() -> str:
    """Membaca binary ffmpeg dari FFMPEG_BIN, shutil.which('ffmpeg'), atau fallback Android."""
    env_bin = os.environ.get("FFMPEG_BIN")
    if env_bin and os.path.exists(env_bin):
        return env_bin
    import shutil
    which_bin = shutil.which("ffmpeg")
    if which_bin:
        return which_bin
    known_paths = [
        "/data/user/0/com.agy/files/usr/bin/ffmpeg",
        "/data/data/com.agy/files/usr/bin/ffmpeg",
        "/system/bin/ffmpeg"
    ]
    for p in known_paths:
        if os.path.exists(p):
            return p
    return "ffmpeg"

def get_ffprobe_bin() -> str:
    """Membaca binary ffprobe dari FFPROBE_BIN, shutil.which('ffprobe'), atau fallback Android."""
    env_bin = os.environ.get("FFPROBE_BIN")
    if env_bin and os.path.exists(env_bin):
        return env_bin
    import shutil
    which_bin = shutil.which("ffprobe")
    if which_bin:
        return which_bin
    known_paths = [
        "/data/user/0/com.agy/files/usr/bin/ffprobe",
        "/data/data/com.agy/files/usr/bin/ffprobe",
        "/system/bin/ffprobe"
    ]
    for p in known_paths:
        if os.path.exists(p):
            return p
    return "ffprobe"

def get_output_base_dir() -> str:
    """Membaca base output direktori dari CONTENTSTUDIO_OUT_DIR atau fallback Android-safe."""
    env_out = os.environ.get("CONTENTSTUDIO_OUT_DIR")
    if env_out:
        return os.path.abspath(env_out)
    if os.path.exists("/sdcard"):
        return "/sdcard/ContentStudio/out"
    return os.path.join(get_root_dir(), "out")

def get_inbox_dir() -> str:
    """Membaca direktori inbox ContentStudio."""
    env_inbox = os.environ.get("CONTENTSTUDIO_INBOX_DIR")
    if env_inbox:
        return os.path.abspath(env_inbox)
    if os.path.exists("/sdcard"):
        return "/sdcard/ContentStudio/inbox"
    return os.path.join(get_root_dir(), "inbox")

def get_fonts_dir() -> str:
    """Membaca direktori fonts ContentStudio."""
    return os.path.join(get_root_dir(), "assets", "fonts")

def get_assets_dir() -> str:
    """Membaca direktori assets ContentStudio (memprioritaskan persistent storage jika ada)."""
    if os.path.exists("/sdcard/ContentStudio/assets") and os.access("/sdcard/ContentStudio/assets", os.W_OK):
        return "/sdcard/ContentStudio/assets"
    return os.path.join(get_root_dir(), "assets")

def resolve_workspace_dir(name: str, must_exist: bool = True) -> str:
    """Resolve one direct workspace child; reject traversal and symlink aliases."""
    value = str(name or "").strip()
    if (
        not value
        or value in (".", "..")
        or os.path.basename(value) != value
        or "/" in value
        or "\\" in value
    ):
        raise ValueError("Nama workspace tidak valid")
    root = os.path.realpath(get_workspaces_dir())
    candidate = os.path.join(root, value)
    resolved = os.path.realpath(candidate)
    if resolved != candidate or os.path.commonpath((root, resolved)) != root:
        raise ValueError("Workspace symlink atau path di luar workspace ditolak")
    if must_exist and not os.path.isdir(resolved):
        raise FileNotFoundError(f'Workspace "{value}" tidak ditemukan')
    return resolved


def resolve_workspace_child(workspace_dir: str, relative_path: str, must_exist: bool = False) -> str:
    """Resolve a workspace child while rejecting traversal and symlinked path components."""
    root = os.path.realpath(workspace_dir)
    rel = str(relative_path or "").replace("\\", "/")
    parts = [part for part in rel.split("/") if part not in ("", ".")]
    if not parts or os.path.isabs(str(relative_path or "")) or any(part == ".." for part in parts):
        raise ValueError("Path relatif workspace tidak valid")
    candidate = root
    for part in parts:
        candidate = os.path.join(candidate, part)
        if os.path.lexists(candidate):
            if os.path.islink(candidate) or os.path.realpath(candidate) != candidate:
                raise ValueError("Symlink di dalam workspace tidak diizinkan")
    if os.path.commonpath((root, candidate)) != root:
        raise ValueError("Path keluar dari workspace")
    if must_exist and not os.path.exists(candidate):
        raise FileNotFoundError(f"Path workspace tidak ditemukan: {relative_path}")
    return candidate


def get_workspaces_dir() -> str:
    """Resolusi tunggal direktori workspace; override runtime mengalahkan fallback."""
    configured = os.environ.get("CONTENTSTUDIO_WORKSPACES_DIR", "").strip()
    if configured:
        return os.path.abspath(os.path.expanduser(configured))
    if os.path.exists("/sdcard/ContentStudio/workspaces") and os.access("/sdcard/ContentStudio/workspaces", os.W_OK):
        return "/sdcard/ContentStudio/workspaces"
    return os.path.join(get_root_dir(), "workspaces")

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
