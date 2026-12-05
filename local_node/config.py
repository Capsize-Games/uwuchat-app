"""Local Node configuration resolution.

Pure resolution only: nothing here creates directories, reads
the database, or mutates the process environment. The port
stays a parameter (D1 D-01 is undecided); its default is the
shipped client build's own fallback origin port
(``projects/uwuchat/client/types/api.ts``).
"""

from __future__ import annotations

import ipaddress
import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PORT = 8188
LOOPBACK_HOST = "127.0.0.1"
DATA_DIR_ENV = "UWUCHAT_LOCAL_NODE_DATA_DIR"
PORT_ENV = "UWUCHAT_LOCAL_NODE_PORT"
STATIC_DIR_ENV = "UWUCHAT_LOCAL_NODE_STATIC_DIR"
DATABASE_FILENAME = "airunner.db"
JWT_SECRET_FILENAME = "jwt-secret"
MODEL_SETTINGS_FILENAME = "model-settings.json"

_LOOPBACK_NAMES = frozenset({"localhost", "127.0.0.1", "::1"})


def is_loopback_host(host: str) -> bool:
    """Return whether *host* names a loopback interface only."""
    normalized = host.strip().lower()
    if normalized in _LOOPBACK_NAMES:
        return True
    try:
        return ipaddress.ip_address(normalized).is_loopback
    except ValueError:
        return False


def require_loopback_host(host: str) -> str:
    """Return *host* when loopback; refuse every other value."""
    if not is_loopback_host(host):
        raise ValueError(
            f"Local Node binds loopback only; refused host {host!r}"
        )
    return host.strip().lower()


def _validate_port(port: int) -> int:
    """Return *port* when it is a usable TCP port number."""
    if not 0 <= port <= 65535:
        raise ValueError(f"Invalid Local Node port: {port}")
    return port


def _default_data_dir(
    environ: Mapping[str, str], home: Path, platform: str
) -> Path:
    """Return the per-user data directory for *platform*."""
    if platform.startswith("win"):
        local = environ.get("LOCALAPPDATA", "").strip()
        base = Path(local) if local else home / "AppData" / "Local"
        return base / "UwUChat" / "data"
    if platform == "darwin":
        return home / "Library" / "Application Support" / "UwUChat" / "data"
    xdg = environ.get("XDG_DATA_HOME", "").strip()
    base = Path(xdg) if xdg else home / ".local" / "share"
    return base / "uwuchat" / "data"


def resolve_data_dir(
    explicit: Path | None,
    environ: Mapping[str, str],
    home: Path,
    platform: str,
) -> Path:
    """Resolve the data dir: explicit, then env, then XDG-style."""
    if explicit is not None:
        return Path(explicit).expanduser()
    from_env = environ.get(DATA_DIR_ENV, "").strip()
    if from_env:
        return Path(from_env).expanduser()
    return _default_data_dir(environ, home, platform)


def _bundled_static_dir() -> Path | None:
    """Return the built client ``dist`` beside this package, if any."""
    candidate = Path(__file__).resolve().parents[1] / "client" / "dist"
    if (candidate / "index.html").is_file():
        return candidate
    return None


def _checked_static_dir(value: str, source: str) -> Path:
    """Return an explicitly named static dir, or raise if unusable."""
    path = Path(value).expanduser()
    if not (path / "index.html").is_file():
        raise ValueError(
            f"{source} does not name a built client directory "
            f"(no index.html): {path}"
        )
    return path


def resolve_static_dir(
    explicit: Path | None, environ: Mapping[str, str]
) -> Path | None:
    """Resolve the static client dir; ``None`` means API-only."""
    if explicit is not None:
        return _checked_static_dir(str(explicit), "static dir argument")
    from_env = environ.get(STATIC_DIR_ENV, "").strip()
    if from_env:
        return _checked_static_dir(from_env, STATIC_DIR_ENV)
    return _bundled_static_dir()


def resolve_port(
    explicit: int | None, environ: Mapping[str, str]
) -> int:
    """Resolve the listen port: explicit, then env, then default."""
    if explicit is not None:
        return _validate_port(explicit)
    raw = environ.get(PORT_ENV, "").strip()
    if raw:
        try:
            return _validate_port(int(raw))
        except ValueError:
            raise ValueError(
                f"{PORT_ENV} must be a port number, got {raw!r}"
            ) from None
    return DEFAULT_PORT


@dataclass(frozen=True)
class LocalNodeConfig:
    """One resolved Local Node boot configuration."""

    data_dir: Path | str
    host: str = LOOPBACK_HOST
    port: int = DEFAULT_PORT
    static_dir: Path | str | None = None

    def __post_init__(self) -> None:
        """Enforce the loopback bind and a usable port."""
        object.__setattr__(
            self, "data_dir", Path(self.data_dir).expanduser()
        )
        if self.static_dir is not None:
            object.__setattr__(
                self, "static_dir", Path(self.static_dir).expanduser()
            )
        require_loopback_host(self.host)
        _validate_port(self.port)

    @property
    def db_path(self) -> Path:
        """Return the SQLite database file inside the data dir."""
        return Path(self.data_dir) / DATABASE_FILENAME

    @property
    def database_url(self) -> str:
        """Return the SQLite URL for this node's database file."""
        return f"sqlite:///{self.db_path}"

    @property
    def jwt_secret_path(self) -> Path:
        """Return the persisted JWT secret file in the data dir."""
        return Path(self.data_dir) / JWT_SECRET_FILENAME

    @property
    def model_settings_path(self) -> Path:
        """Return the saved AI model choice file in the data dir."""
        return Path(self.data_dir) / MODEL_SETTINGS_FILENAME

    @property
    def origin(self) -> str:
        """Return the loopback origin the node serves on."""
        host = f"[{self.host}]" if ":" in self.host else self.host
        return f"http://{host}:{self.port}"


def resolve_config(
    data_dir: Path | None = None,
    host: str = LOOPBACK_HOST,
    port: int | None = None,
    static_dir: Path | None = None,
    environ: Mapping[str, str] | None = None,
    home: Path | None = None,
    platform: str | None = None,
) -> LocalNodeConfig:
    """Resolve a full config from arguments, env, and defaults."""
    env = os.environ if environ is None else environ
    return LocalNodeConfig(
        data_dir=resolve_data_dir(
            data_dir,
            env,
            Path.home() if home is None else home,
            sys.platform if platform is None else platform,
        ),
        host=require_loopback_host(host),
        port=resolve_port(port, env),
        static_dir=resolve_static_dir(static_dir, env),
    )


__all__ = [
    "DATABASE_FILENAME",
    "DATA_DIR_ENV",
    "DEFAULT_PORT",
    "JWT_SECRET_FILENAME",
    "LOOPBACK_HOST",
    "MODEL_SETTINGS_FILENAME",
    "PORT_ENV",
    "STATIC_DIR_ENV",
    "LocalNodeConfig",
    "is_loopback_host",
    "require_loopback_host",
    "resolve_config",
    "resolve_data_dir",
    "resolve_port",
    "resolve_static_dir",
]
