"""Owner-only native companion credential path handling."""

from __future__ import annotations

import os
import stat
from pathlib import Path


def default_base_path(os_name: str, environ: dict[str, str],
                     home: Path) -> Path:
    """Return the per-user data home for this OS without creating it.

    Linux keeps the established data directory so existing installs do
    not migrate; other systems resolve their own per-user location.
    """
    if os_name == "nt":
        local = environ.get("LOCALAPPDATA")
        if local:
            return Path(local) / "airunner"
        return home / "AppData" / "Local" / "airunner"
    return home / ".local" / "share" / "airunner"


def resolve_base_path() -> Path:
    """Resolve the configured or established AIRunner data directory."""
    configured = os.environ.get("AIRUNNER_BASE_PATH")
    if configured:
        base = Path(configured).expanduser()
    else:
        base = default_base_path(os.name, dict(os.environ), Path.home())
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = base.lstat()
    if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
        raise PermissionError("AIRUNNER_BASE_PATH must be a real directory.")
    if hasattr(os, "getuid") and info.st_uid != os.getuid():
        raise PermissionError("AIRUNNER_BASE_PATH belongs to another user.")
    return base


def _secure_directory(path: Path) -> Path:
    """Create or tighten one app-owned directory without following links."""
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
        raise PermissionError("Profile path must be a real directory.")
    if hasattr(os, "getuid") and info.st_uid != os.getuid():
        raise PermissionError("Profile directory belongs to another user.")
    if os.name == "posix":
        path.chmod(0o700)
    return path


def companion_directory(base_path: Path) -> Path:
    """Return the private app directory below AIRUNNER_BASE_PATH."""
    return _secure_directory(base_path / "uwuchat-companion")


def token_file_path(base_path: Path) -> Path:
    """Return the owner-only MCP token file location for this app."""
    return companion_directory(base_path) / "uwuchat-token"
