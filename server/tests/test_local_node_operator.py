"""Local Node operator CLI proofs: grant-admin and backup.

One node boots on fresh data, registers the owner, and stops;
the operator commands then run against its data directory
exactly as the owner would run them (the node stopped for
grant-admin, per the documented posture). Restore proofs live
in ``test_local_node_restore.py``.
"""

from __future__ import annotations

import json
import os
import sqlite3
import stat
import tarfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from projects.uwuchat.local_node.__main__ import main
from projects.uwuchat.local_node.backup import create_backup
from projects.uwuchat.local_node.boot import LocalNode
from projects.uwuchat.local_node.config import (
    LocalNodeConfig,
    resolve_config,
)
from projects.uwuchat.local_node.grant_admin import grant_admin
from projects.uwuchat.local_node.operator_errors import (
    LocalNodeOperatorError,
)

_EMAIL = "operator@example.local"
_PASSWORD = "correct horse battery staple 42!"


def _register_owner(client: TestClient) -> None:
    """Register the single local owner over HTTP."""
    from extensions.auth.server.limiter import limiter

    limiter.reset()
    resp = client.post("/api/v1/auth/register", json={
        "email": _EMAIL, "password": _PASSWORD,
        "tos_agreed": True, "age_confirmed": True,
        "entertainment_confirmed": True})
    assert resp.status_code == 201, resp.text


def _boot_register_close(config: LocalNodeConfig) -> None:
    """Boot one node, register the owner, and stop the node.

    The hosted container exports ``AIRUNNER_JWT_SECRET``; a real
    Local Node generates its own ``jwt-secret`` file instead, so
    the variable is hidden for this boot and put back after.
    """
    saved = os.environ.pop("AIRUNNER_JWT_SECRET", None)
    node = LocalNode(config)
    try:
        node.build_app()
        with TestClient(node.app) as client:
            _register_owner(client)
    finally:
        node.close()
        if saved is not None:
            os.environ["AIRUNNER_JWT_SECRET"] = saved


@pytest.fixture(scope="module")
def source(tmp_path_factory: pytest.TempPathFactory) -> SimpleNamespace:
    """Yield a stopped node's config with one registered owner."""
    static_dir = tmp_path_factory.mktemp("operator-static")
    (static_dir / "index.html").write_text(
        "<html><body>OP</body></html>", encoding="utf-8")
    config = resolve_config(
        data_dir=tmp_path_factory.mktemp("operator-data"),
        static_dir=static_dir, environ={})
    _boot_register_close(config)
    return SimpleNamespace(config=config)


@pytest.fixture(scope="module")
def archive(
    source: SimpleNamespace,
    tmp_path_factory: pytest.TempPathFactory,
) -> Path:
    """Back up the source node once for the module."""
    out = tmp_path_factory.mktemp("operator-backup") / "node.tar"
    create_backup(source.config, out)
    return out


def _superuser_flag(data_dir: Path) -> int:
    """Read the owner's is_superuser flag straight from the file."""
    conn = sqlite3.connect(
        f"file:{data_dir / 'airunner.db'}?mode=ro", uri=True)
    try:
        row = conn.execute(
            "SELECT is_superuser FROM accounts WHERE email = ?",
            (_EMAIL,),
        ).fetchone()
    finally:
        conn.close()
    assert row is not None
    return int(row[0])


def test_grant_admin_sets_superuser_idempotently(
    source: SimpleNamespace, capsys: pytest.CaptureFixture,
) -> None:
    """grant-admin flips the flag once and reports no-change after."""
    data_dir = Path(source.config.data_dir)
    assert _superuser_flag(data_dir) == 0
    argv = ["grant-admin", "--data-dir", str(data_dir),
            "--email", _EMAIL]
    assert main(argv) == 0
    assert "is_superuser False -> True" in capsys.readouterr().out
    assert _superuser_flag(data_dir) == 1
    assert main(argv) == 0
    assert "already is_superuser" in capsys.readouterr().out
    assert grant_admin(source.config, _EMAIL)[2] is False


def test_grant_admin_unknown_email_is_typed_error(
    source: SimpleNamespace, capsys: pytest.CaptureFixture,
) -> None:
    """An unregistered email raises the typed error; CLI exits 1."""
    with pytest.raises(LocalNodeOperatorError, match="no account"):
        grant_admin(source.config, "ghost@example.local")
    code = main(["grant-admin", "--data-dir",
                 str(source.config.data_dir),
                 "--email", "ghost@example.local"])
    assert code == 1
    assert "no account" in capsys.readouterr().err


def test_grant_admin_refuses_non_node_databases(
    tmp_path: Path,
) -> None:
    """Missing, non-SQLite, and account-less files are refused."""
    with pytest.raises(LocalNodeOperatorError, match="no Local Node"):
        grant_admin(LocalNodeConfig(data_dir=tmp_path / "e"), _EMAIL)
    bogus = tmp_path / "bogus"
    bogus.mkdir()
    (bogus / "airunner.db").write_text("not sqlite", encoding="utf-8")
    with pytest.raises(LocalNodeOperatorError, match="non-SQLite"):
        grant_admin(LocalNodeConfig(data_dir=bogus), _EMAIL)
    bare = tmp_path / "bare"
    bare.mkdir()
    conn = sqlite3.connect(bare / "airunner.db")
    conn.execute("CREATE TABLE other (id INTEGER)")
    conn.commit()
    conn.close()
    with pytest.raises(LocalNodeOperatorError, match="accounts"):
        grant_admin(LocalNodeConfig(data_dir=bare), _EMAIL)


def test_backup_archive_shape_and_manifest(
    source: SimpleNamespace, archive: Path,
) -> None:
    """The archive is 0600 with DB, secret, and honest manifest."""
    assert stat.S_IMODE(archive.stat().st_mode) == 0o600
    with tarfile.open(archive) as tar:
        names = set(tar.getnames())
        raw = tar.extractfile("manifest.json").read()
        secret = tar.extractfile("jwt-secret").read()
    assert names == {"manifest.json", "airunner.db", "jwt-secret"}
    manifest = json.loads(raw)
    assert manifest["format"] == "uwuchat-local-node-backup"
    assert manifest["table_count"] > 0
    assert manifest["created_at"]
    assert manifest["app_version"]
    assert "contains credentials" in manifest["warning"]
    assert secret == source.config.jwt_secret_path.read_bytes()


def test_backup_refuses_existing_destination(
    source: SimpleNamespace, archive: Path,
) -> None:
    """A second backup to the same path is refused, never clobbered."""
    with pytest.raises(LocalNodeOperatorError, match="already exists"):
        create_backup(source.config, archive)
    code = main(["backup", "--data-dir",
                 str(source.config.data_dir), "--out", str(archive)])
    assert code == 1
