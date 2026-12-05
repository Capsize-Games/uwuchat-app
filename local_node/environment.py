"""Process-environment wiring for one Local Node boot.

``apply_local_environment`` is the only place the node posture
(offline master gate, in-process task runner, SQLite database
URL, single tenancy) enters the process, and it runs only when
a boot is invoked — hosted defaults in a process that merely
imports this package stay byte-for-byte as they were. Every
value written is recorded so :func:`restore_environment` can
put the previous process state back exactly.
"""

from __future__ import annotations

import os
import secrets
from collections.abc import MutableMapping
from pathlib import Path

from projects.uwuchat.local_node.config import LocalNodeConfig

_JWT_SECRET_ENV = "AIRUNNER_JWT_SECRET"
_EXTENSIONS_ENV = "AIRUNNER_EXTENSIONS"
_DEFAULT_EXTENSIONS = (
    "extensions.auth.config,projects.uwuchat.config"
)

PreviousEnv = dict[str, str | None]


def _node_env_values(config: LocalNodeConfig) -> dict[str, str]:
    """Return the environment values one Local Node boot owns."""
    static = (
        str(config.static_dir) if config.static_dir is not None else ""
    )
    return {
        "AIRUNNER_OFFLINE_MODE": "1",
        "AIRUNNER_TASK_RUNNER": "inprocess",
        "AIRUNNER_DATABASE_URL": config.database_url,
        "AIRUNNER_DB_TENANCY": "single",
        "AIRUNNER_BASE_PATH": str(config.data_dir),
        "AIRUNNER_USER_DATA_PATH": str(config.data_dir),
        "AIRUNNER_STATIC_DIR": static,
        "AIRUNNER_ALLOW_DEV_SEED": "0",
        "AIRUNNER_SKIP_CATALOG_SYNC": "1",
        "AIRUNNER_INSECURE_NO_AUTH": "0",
        "AIRUNNER_PROJECT": "uwuchat",
    }


def _set_recorded(
    environ: MutableMapping[str, str],
    previous: PreviousEnv,
    name: str,
    value: str,
) -> None:
    """Set one env value, remembering what it replaced."""
    if name not in previous:
        previous[name] = environ.get(name)
    environ[name] = value


def _read_secret(path: Path) -> str:
    """Return the secret stored at *path*, or empty when absent."""
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _create_secret(path: Path) -> str:
    """Create a new owner-only secret file; return its value."""
    os.makedirs(path.parent, mode=0o700, exist_ok=True)
    secret = secrets.token_hex(32)
    try:
        handle = os.open(
            path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600
        )
    except FileExistsError:
        return _read_secret(path)
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        stream.write(secret)
    return secret


def _ensure_jwt_secret(
    config: LocalNodeConfig,
    environ: MutableMapping[str, str],
    previous: PreviousEnv,
) -> None:
    """Give this process a durable JWT secret from the data dir.

    An operator-supplied secret always wins. Otherwise the
    node generates one once (owner-only file, never prompted)
    and reuses it across restarts so issued tokens stay valid.
    """
    if environ.get(_JWT_SECRET_ENV, "").strip():
        return
    secret = _read_secret(config.jwt_secret_path)
    if not secret:
        secret = _create_secret(config.jwt_secret_path)
    _set_recorded(environ, previous, _JWT_SECRET_ENV, secret)


def apply_local_environment(
    config: LocalNodeConfig,
    environ: MutableMapping[str, str] | None = None,
) -> PreviousEnv:
    """Apply the Local Node posture to *environ*; return prior state."""
    env = os.environ if environ is None else environ
    previous: PreviousEnv = {}
    for name, value in _node_env_values(config).items():
        _set_recorded(env, previous, name, value)
    if not env.get(_EXTENSIONS_ENV, "").strip():
        _set_recorded(
            env, previous, _EXTENSIONS_ENV, _DEFAULT_EXTENSIONS
        )
    _ensure_jwt_secret(config, env, previous)
    return previous


def restore_environment(
    previous: PreviousEnv,
    environ: MutableMapping[str, str] | None = None,
) -> None:
    """Undo :func:`apply_local_environment` exactly."""
    env = os.environ if environ is None else environ
    for name, value in previous.items():
        if value is None:
            env.pop(name, None)
        else:
            env[name] = value


__all__ = [
    "PreviousEnv",
    "apply_local_environment",
    "restore_environment",
]
