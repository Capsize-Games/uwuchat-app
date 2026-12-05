"""Atomic owner-only file writes with OS-appropriate protections."""

from __future__ import annotations

import os
import stat
import tempfile
from pathlib import Path


def write_private_bytes(path: Path, data: bytes) -> None:
    """Atomically replace *path*; owner-only on POSIX systems.

    On Windows the per-user profile directory carries the access
    control instead, since POSIX mode bits do not apply there.
    """
    fd, temporary = tempfile.mkstemp(
        prefix=f".{path.name}-", dir=path.parent
    )
    try:
        if os.name == "posix":
            os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(temporary, path)
        if os.name == "posix":
            os.chmod(path, 0o600)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def write_private_text(path: Path, text: str) -> None:
    """Atomically replace *path* with UTF-8 text, owner-only on POSIX."""
    write_private_bytes(path, text.encode("utf-8"))


def check_private_file(path: Path) -> None:
    """Raise unless *path* is owned by this user and owner-only.

    The ownership and mode checks only apply on POSIX systems; on
    Windows the per-user profile directory carries the isolation.
    """
    if os.name != "posix":
        return
    info = path.stat()
    if hasattr(os, "getuid") and info.st_uid != os.getuid():
        raise PermissionError(f"{path.name} belongs to another user.")
    if stat.S_IMODE(info.st_mode) & 0o077:
        raise PermissionError(f"{path.name} must be owner-only.")


__all__ = ["check_private_file", "write_private_bytes", "write_private_text"]
