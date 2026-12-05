"""Finding the UwUChat app that runs on this computer.

The companion only talks to UwUChat over this computer's own
network address; nothing here imports that app's code. The data
folder and port rules mirror ``local_node/config.py`` in this
repository so both apps look in the same place.
"""

from __future__ import annotations

import http.client
import ipaddress
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from collections.abc import Mapping, Sequence
from pathlib import Path
from urllib.parse import urlsplit

DEFAULT_PORT = 8188
DATA_DIR_ENV = "UWUCHAT_LOCAL_NODE_DATA_DIR"
NODE_ENV = "UWUCHAT_NODE"
NODE_FILE = "node.json"

_LAUNCHER_NAMES = (
    "uwuchat-node",
    "uwuchat-local-node",
    "uwuchat-node.exe",
    "uwuchat-local-node.exe",
)
_APPIMAGE_PATTERNS = (
    "UwUChat-LocalNode*.AppImage",
    "uwuchat-local-node*.AppImage",
)


def node_data_dir(
    environ: Mapping[str, str] | None = None,
    home: Path | None = None,
    platform: str | None = None,
) -> Path:
    """Return the other app's data folder for this user."""
    env = os.environ if environ is None else environ
    from_env = env.get(DATA_DIR_ENV, "").strip()
    if from_env:
        return Path(from_env).expanduser()
    base_home = Path.home() if home is None else home
    system = sys.platform if platform is None else platform
    return _default_data_dir(env, base_home, system)


def _default_data_dir(
    environ: Mapping[str, str], home: Path, platform: str
) -> Path:
    """Return the per-user data folder for *platform*."""
    if platform.startswith("win"):
        local = environ.get("LOCALAPPDATA", "").strip()
        base = Path(local) if local else home / "AppData" / "Local"
        return base / "UwUChat" / "data"
    if platform == "darwin":
        suffix = Path("Library/Application Support/UwUChat/data")
        return home / suffix
    xdg = environ.get("XDG_DATA_HOME", "").strip()
    base = Path(xdg) if xdg else home / ".local" / "share"
    return base / "uwuchat" / "data"


def recorded_port(data_dir: Path) -> int | None:
    """Return the port saved in ``node.json``, when usable."""
    try:
        saved = json.loads((data_dir / NODE_FILE).read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(saved, dict):
        return None
    port = saved.get("port")
    if isinstance(port, bool) or not isinstance(port, int):
        return None
    return port if 1 <= port <= 65535 else None


def default_origin(
    environ: Mapping[str, str] | None = None,
    home: Path | None = None,
    platform: str | None = None,
) -> str:
    """Return this computer's UwUChat address to try first."""
    data_dir = node_data_dir(environ, home, platform)
    port = recorded_port(data_dir) or DEFAULT_PORT
    return f"http://127.0.0.1:{port}"


def is_loopback_origin(origin: str) -> bool:
    """Return whether *origin* stays on this computer."""
    host = urlsplit(origin).hostname or ""
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def node_is_up(origin: str, timeout: float = 1.0) -> bool:
    """Return whether UwUChat itself answers on this computer."""
    request = urllib.request.Request(f"{origin}/health")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            if reply.status != 200:
                return False
            payload = json.loads(reply.read().decode("utf-8"))
    except (OSError, http.client.HTTPException, ValueError):
        return False
    return (
        isinstance(payload, dict)
        and payload.get("status") == "healthy"
        and "version" in payload
    )


def companion_dirs(
    environ: Mapping[str, str] | None = None,
    executable: str | None = None,
    argv0: str | None = None,
) -> list[Path]:
    """Return folders this companion was opened from."""
    env = os.environ if environ is None else environ
    found: list[Path] = []
    image = env.get("APPIMAGE", "").strip()
    if image:
        found.append(Path(image).expanduser().parent)
    found.append(Path(executable or sys.executable).parent)
    start = argv0 if argv0 is not None else next(iter(sys.argv), "")
    if start:
        found.append(Path(start).expanduser().resolve().parent)
    unique: list[Path] = []
    for folder in found:
        if folder not in unique:
            unique.append(folder)
    return unique


def find_node_launcher(
    environ: Mapping[str, str] | None = None,
    search_dirs: Sequence[Path] | None = None,
) -> Path | None:
    """Find a way to open UwUChat, nearest first."""
    env = os.environ if environ is None else environ
    chosen = _env_launcher(env)
    if chosen is not None:
        return chosen
    folders = companion_dirs(env) if search_dirs is None else search_dirs
    for folder in folders:
        chosen = _launcher_in(folder)
        if chosen is not None:
            return chosen
    for name in _LAUNCHER_NAMES:
        on_path = shutil.which(name, path=env.get("PATH"))
        if on_path:
            return Path(on_path)
    return None


def _env_launcher(environ: Mapping[str, str]) -> Path | None:
    """Return the launcher named by ``UWUCHAT_NODE``, if usable."""
    value = environ.get(NODE_ENV, "").strip()
    if not value:
        return None
    candidate = Path(value).expanduser()
    if _is_runnable(candidate):
        return candidate
    if candidate.name == value:
        on_path = shutil.which(value, path=environ.get("PATH"))
        if on_path:
            return Path(on_path)
    return None


def _launcher_in(folder: Path) -> Path | None:
    """Return a UwUChat launcher sitting in *folder*, if any."""
    for name in _LAUNCHER_NAMES:
        candidate = folder / name
        if _is_runnable(candidate):
            return candidate
    for pattern in _APPIMAGE_PATTERNS:
        for candidate in sorted(folder.glob(pattern)):
            if _is_runnable(candidate):
                return candidate
    return None


def _is_runnable(path: Path) -> bool:
    """Return whether *path* is a file that can be opened."""
    return path.is_file() and os.access(path, os.X_OK)


def launch_node(launcher: Path) -> subprocess.Popen[bytes]:
    """Open UwUChat on its own, separate from this window."""
    return subprocess.Popen(
        [str(launcher)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        close_fds=True,
    )


__all__ = [
    "DATA_DIR_ENV",
    "DEFAULT_PORT",
    "NODE_ENV",
    "NODE_FILE",
    "companion_dirs",
    "default_origin",
    "find_node_launcher",
    "is_loopback_origin",
    "launch_node",
    "node_data_dir",
    "node_is_up",
    "recorded_port",
]
