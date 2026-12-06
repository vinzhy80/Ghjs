"""Path validation for filesystem operations exposed to the autonomous agent."""

import os
import stat
import tempfile
from typing import Iterable, Optional

from engine.runtime import get_root_dir

_SENSITIVE_NAMES = {
    ".git", ".cache", ".ssh", ".gnupg", ".aws", ".azure",
    "secrets", "credentials",
}
_SENSITIVE_SUFFIXES = (".pem", ".key", ".p12", ".pfx")
_SENSITIVE_PREFIXES = ("id_rsa", "id_ed25519")


class UnsafeAgentPath(ValueError):
    """Raised when an agent tool attempts an unsafe filesystem path."""


def _is_sensitive(parts: Iterable[str]) -> bool:
    for part in parts:
        name = part.casefold()
        if name in _SENSITIVE_NAMES or name == ".env" or name.startswith(".env."):
            return True
        if name.endswith(_SENSITIVE_SUFFIXES):
            return True
        if name.startswith(_SENSITIVE_PREFIXES):
            return True
    return False


def resolve_agent_path(
    value: str,
    *,
    allowed_roots: Optional[Iterable[str]] = None,
    allow_root: bool = False,
    must_exist: bool = False,
) -> str:
    """Resolve an agent-supplied path inside an approved root, rejecting symlinks.

    This is a policy boundary for agent tools, not a replacement for OS-level
    sandboxing. Callers must still avoid following a path after validation if
    another process can mutate the same directory concurrently.
    """
    raw = str(value or "").strip()
    if not raw or "\x00" in raw or any(ord(ch) < 32 for ch in raw):
        raise UnsafeAgentPath("Path kosong atau mengandung karakter kontrol.")

    roots = [os.path.realpath(p) for p in (allowed_roots or [get_root_dir()])]
    candidate = os.path.abspath(raw) if os.path.isabs(raw) else os.path.abspath(os.path.join(roots[0], raw))

    matching_root = None
    for root in roots:
        try:
            if os.path.commonpath((root, candidate)) == root:
                matching_root = root
                break
        except ValueError:
            continue
    if matching_root is None:
        raise UnsafeAgentPath("Akses di luar direktori Content Studio ditolak.")

    relative = os.path.relpath(candidate, matching_root)
    parts = [] if relative == "." else relative.split(os.sep)
    if not parts and not allow_root:
        raise UnsafeAgentPath("Operasi pada root direktori tidak diizinkan.")
    if _is_sensitive(parts):
        raise UnsafeAgentPath("Akses ke file atau direktori sensitif ditolak.")

    # Reject symlinks in every existing component, including the final target.
    current = matching_root
    if os.path.islink(current):
        raise UnsafeAgentPath("Root direktori tidak boleh berupa symlink.")
    for part in parts:
        current = os.path.join(current, part)
        if os.path.lexists(current) and os.path.islink(current):
            raise UnsafeAgentPath("Akses melalui symlink ditolak.")

    resolved = os.path.realpath(candidate)
    try:
        if os.path.commonpath((matching_root, resolved)) != matching_root:
            raise UnsafeAgentPath("Path keluar dari direktori yang diizinkan.")
    except ValueError as exc:
        raise UnsafeAgentPath("Path tidak valid.") from exc

    if not allow_root and resolved == matching_root:
        raise UnsafeAgentPath("Operasi pada root direktori tidak diizinkan.")
    if must_exist and not os.path.exists(resolved):
        raise UnsafeAgentPath("Path tidak ditemukan.")
    return resolved


def require_regular_file(path: str) -> None:
    """Reject directories, devices, sockets and other non-regular file targets."""
    try:
        mode = os.stat(path, follow_symlinks=False).st_mode
    except OSError as exc:
        raise UnsafeAgentPath("File tidak dapat diperiksa.") from exc
    if not stat.S_ISREG(mode):
        raise UnsafeAgentPath("Operasi hanya diizinkan pada file biasa.")



def atomic_write_agent_text(
    value: str,
    content: str,
    *,
    allowed_roots: Optional[Iterable[str]] = None,
) -> str:
    """Atomically replace a regular file inside an approved agent-accessible root."""
    if not isinstance(content, str):
        raise UnsafeAgentPath("Konten harus berupa teks.")
    target = resolve_agent_path(value, allowed_roots=allowed_roots)
    parent = os.path.dirname(target)
    os.makedirs(parent, exist_ok=True)
    target = resolve_agent_path(target, allowed_roots=allowed_roots)
    if os.path.lexists(target):
        if os.path.islink(target):
            raise UnsafeAgentPath("Target symlink tidak diizinkan.")
        require_regular_file(target)

    fd, temporary = tempfile.mkstemp(prefix=".cs-agent-", suffix=".tmp", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        # Re-check immediately before replacement. The app-private runtime must
        # still be treated as the security boundary; this is not race-free OS sandboxing.
        target = resolve_agent_path(target, allowed_roots=allowed_roots)
        if os.path.lexists(target):
            if os.path.islink(target):
                raise UnsafeAgentPath("Target berubah menjadi symlink; penulisan dibatalkan.")
            require_regular_file(target)
        os.replace(temporary, target)
        return target
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)
