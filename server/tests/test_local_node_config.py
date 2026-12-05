"""Local Node config, environment, and import-purity proofs.

The purity test is the hosted-safety contract: importing the
Local Node package (every module) must not engage the offline
gate, select the in-process task runner, or point the process
at SQLite. Those changes happen only when a boot applies the
node environment, and restoring it returns the exact prior
process state.
"""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from projects.uwuchat.local_node.config import (
    DEFAULT_PORT,
    LocalNodeConfig,
    resolve_config,
)
from projects.uwuchat.local_node.environment import (
    apply_local_environment,
    restore_environment,
)

_NODE_ENV_KEYS = (
    "AIRUNNER_OFFLINE_MODE",
    "AIRUNNER_TASK_RUNNER",
    "AIRUNNER_DATABASE_URL",
    "AIRUNNER_DB_TENANCY",
    "AIRUNNER_STATIC_DIR",
)


def test_str_data_dir_is_coerced(tmp_path: Path) -> None:
    """A hand-built config with a str data_dir still resolves paths."""
    config = LocalNodeConfig(data_dir=str(tmp_path))
    assert isinstance(config.data_dir, Path)
    assert config.db_path == tmp_path / "airunner.db"
    assert config.database_url == f"sqlite:///{tmp_path}/airunner.db"


def test_default_port_is_the_client_fallback(tmp_path: Path) -> None:
    """Default port is 8188, the shipped client's fallback."""
    config = resolve_config(data_dir=tmp_path, environ={})
    assert config.port == DEFAULT_PORT == 8188
    assert config.host == "127.0.0.1"
    assert config.db_path == tmp_path / "airunner.db"
    assert config.database_url == f"sqlite:///{tmp_path}/airunner.db"
    assert config.origin == "http://127.0.0.1:8188"


def test_port_stays_a_parameter(tmp_path: Path) -> None:
    """Explicit port wins over env; env wins over the default."""
    env = {"UWUCHAT_LOCAL_NODE_PORT": "9191"}
    from_env = resolve_config(data_dir=tmp_path, environ=env)
    explicit = resolve_config(
        data_dir=tmp_path, port=7000, environ=env
    )
    assert from_env.port == 9191
    assert explicit.port == 7000
    assert explicit.origin == "http://127.0.0.1:7000"


def test_data_dir_precedence(tmp_path: Path) -> None:
    """Explicit arg beats env beats the XDG-style default."""
    home = tmp_path / "home"
    env = {
        "UWUCHAT_LOCAL_NODE_DATA_DIR": str(tmp_path / "env-data"),
        "XDG_DATA_HOME": str(tmp_path / "xdg"),
    }
    explicit = resolve_config(
        data_dir=tmp_path / "arg-data", environ=env, home=home
    )
    from_env = resolve_config(environ=env, home=home)
    default = resolve_config(
        environ={"XDG_DATA_HOME": str(tmp_path / "xdg")}, home=home
    )
    assert explicit.data_dir == tmp_path / "arg-data"
    assert from_env.data_dir == tmp_path / "env-data"
    assert default.data_dir == tmp_path / "xdg" / "uwuchat" / "data"


def test_data_dir_platform_defaults(tmp_path: Path) -> None:
    """Windows and macOS resolve their per-user data locations."""
    mac = resolve_config(
        environ={}, home=tmp_path, platform="darwin"
    )
    win = resolve_config(
        environ={"LOCALAPPDATA": str(tmp_path / "Local")},
        home=tmp_path,
        platform="win32",
    )
    assert mac.data_dir == (
        tmp_path / "Library" / "Application Support"
        / "UwUChat" / "data"
    )
    assert win.data_dir == tmp_path / "Local" / "UwUChat" / "data"


@pytest.mark.parametrize(
    "host", ["0.0.0.0", "192.168.1.5", "example.com", "", "::"]
)
def test_non_loopback_hosts_refused(host: str, tmp_path: Path) -> None:
    """Every non-loopback bind value is refused at resolution."""
    with pytest.raises(ValueError, match="loopback"):
        resolve_config(data_dir=tmp_path, host=host, environ={})


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "::1"])
def test_loopback_hosts_accepted(host: str, tmp_path: Path) -> None:
    """Loopback spellings resolve without error."""
    config = resolve_config(data_dir=tmp_path, host=host, environ={})
    assert config.host == host


def test_cli_refuses_non_loopback(tmp_path: Path) -> None:
    """The ``python -m`` entry exits before serving non-loopback."""
    from projects.uwuchat.local_node.__main__ import main

    with pytest.raises(SystemExit) as caught:
        main(["--host", "0.0.0.0", "--data-dir", str(tmp_path)])
    assert caught.value.code == 2


def _purity_subprocess_env() -> dict[str, str]:
    """Return the process env with every node-owned key removed."""
    env = dict(os.environ)
    for key in (*_NODE_ENV_KEYS, "AIRUNNER_EXTENSIONS"):
        env.pop(key, None)
    return env


def _purity_script() -> str:
    """Return the fresh-interpreter import-purity probe source."""
    return (
        "import json, os\n"
        f"keys = {repr(_NODE_ENV_KEYS)}\n"
        "before = {k: os.environ.get(k) for k in keys}\n"
        "import projects.uwuchat.local_node\n"
        "import projects.uwuchat.local_node.boot\n"
        "import projects.uwuchat.local_node.config\n"
        "import projects.uwuchat.local_node.database\n"
        "import projects.uwuchat.local_node.environment\n"
        "from airunner_engine.conf.env_flags import is_offline_mode\n"
        "from airunner_engine.tasks.dispatch import inprocess_enabled\n"
        "after = {k: os.environ.get(k) for k in keys}\n"
        "print(json.dumps({'before': before, 'after': after,\n"
        "  'offline': is_offline_mode(),\n"
        "  'inprocess': inprocess_enabled()}))\n"
    )


def _run_purity_probe() -> dict:
    """Run the purity probe in a fresh interpreter; parse output."""
    result = subprocess.run(
        [sys.executable, "-c", _purity_script()],
        capture_output=True,
        text=True,
        env=_purity_subprocess_env(),
        timeout=300,
        check=True,
    )
    return json.loads(result.stdout.strip().splitlines()[-1])


def test_importing_local_node_mutates_nothing() -> None:
    """A fresh interpreter's hosted defaults survive the import."""
    payload = _run_purity_probe()
    assert payload["before"] == payload["after"]
    assert payload["offline"] is False
    assert payload["inprocess"] is False


def test_apply_and_restore_environment(tmp_path: Path) -> None:
    """Apply owns the node posture; restore returns hosted state."""
    config = resolve_config(data_dir=tmp_path, environ={})
    env = {"AIRUNNER_DATABASE_URL": "postgresql://hosted/db"}
    previous = apply_local_environment(config, env)
    assert env["AIRUNNER_OFFLINE_MODE"] == "1"
    assert env["AIRUNNER_TASK_RUNNER"] == "inprocess"
    assert env["AIRUNNER_DATABASE_URL"] == config.database_url
    assert env["AIRUNNER_DB_TENANCY"] == "single"
    assert env["AIRUNNER_ALLOW_DEV_SEED"] == "0"
    assert env["AIRUNNER_STATIC_DIR"] == (
        "" if config.static_dir is None else str(config.static_dir)
    )
    first_secret = env["AIRUNNER_JWT_SECRET"]
    restore_environment(previous, env)
    assert env == {"AIRUNNER_DATABASE_URL": "postgresql://hosted/db"}
    again = apply_local_environment(config, env)
    assert env["AIRUNNER_JWT_SECRET"] == first_secret
    restore_environment(again, env)


def test_generated_jwt_secret_is_owner_only(tmp_path: Path) -> None:
    """The persisted JWT secret file is created with mode 0600."""
    config = resolve_config(data_dir=tmp_path, environ={})
    env: dict[str, str] = {}
    previous = apply_local_environment(config, env)
    try:
        mode = stat.S_IMODE(config.jwt_secret_path.stat().st_mode)
        assert mode == 0o600
        assert len(env["AIRUNNER_JWT_SECRET"]) == 64
    finally:
        restore_environment(previous, env)


def test_operator_jwt_secret_wins(tmp_path: Path) -> None:
    """An env-supplied JWT secret is never replaced or persisted."""
    config = resolve_config(data_dir=tmp_path, environ={})
    env = {"AIRUNNER_JWT_SECRET": "operator-secret"}
    previous = apply_local_environment(config, env)
    try:
        assert env["AIRUNNER_JWT_SECRET"] == "operator-secret"
        assert not config.jwt_secret_path.exists()
    finally:
        restore_environment(previous, env)
    assert env == {"AIRUNNER_JWT_SECRET": "operator-secret"}


def test_static_ui_gate_needs_static_env(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Hosted shape (no static env) keeps the UI behind auth."""
    from extensions.auth.server.middleware import (
        _is_static_ui_request,
    )

    monkeypatch.delenv("AIRUNNER_STATIC_DIR", raising=False)
    assert _is_static_ui_request("/", "GET") is False
    monkeypatch.setenv("AIRUNNER_STATIC_DIR", str(tmp_path))
    assert _is_static_ui_request("/", "GET") is True
    assert _is_static_ui_request("/api/v1/health", "GET") is False
    assert _is_static_ui_request("/", "POST") is False


def test_default_static_dir_is_real_or_absent(
    tmp_path: Path,
) -> None:
    """The bundled-dist default is a real build or honestly None."""
    config = resolve_config(data_dir=tmp_path, environ={})
    if config.static_dir is not None:
        assert (config.static_dir / "index.html").is_file()
