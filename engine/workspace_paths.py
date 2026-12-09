#!/usr/bin/env python3
"""Canonical validation and resolution for project workspace paths."""

import os
import stat

from engine.runtime import get_workspaces_dir


def validate_workspace_name(value: object) -> str:
    """Return a single safe workspace name; never normalize traversal into another name."""
    name = str(value or "").strip()
    if (
        not name
        or name in {".", ".."}
        or "/" in name
        or "\\" in name
        or any(ord(char) < 32 or ord(char) == 127 for char in name)
        or os.path.basename(name) != name
    ):
        raise ValueError("Nama workspace tidak valid")
    return name


def get_workspace_path(value: object) -> str:
    """Resolve a workspace child while rejecting symlink roots and child escapes.

    The directory itself may not exist yet (for workspace creation), but its
    canonical parent must always be the configured workspaces root.
    """
    name = validate_workspace_name(value)
    configured_root = os.path.abspath(os.path.normpath(get_workspaces_dir()))
    content_root = os.path.dirname(configured_root)

    if os.path.islink(content_root) or os.path.islink(configured_root):
        raise ValueError("Root ContentStudio/workspaces tidak boleh berupa symlink")

    root = os.path.realpath(configured_root)
    candidate = os.path.join(root, name)

    try:
        metadata = os.lstat(candidate)
    except FileNotFoundError:
        metadata = None
    except OSError as exc:
        raise ValueError("Workspace tidak dapat diperiksa") from exc

    if metadata is not None:
        if stat.S_ISLNK(metadata.st_mode):
            raise ValueError("Workspace tidak boleh berupa symlink")
        if not stat.S_ISDIR(metadata.st_mode):
            raise ValueError("Workspace harus berupa direktori")

    resolved = os.path.realpath(candidate)
    if os.path.dirname(resolved) != root:
        raise ValueError("Workspace berada di luar direktori workspace")
    return candidate
