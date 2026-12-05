"""Local Node restore proofs, closing with a boot-level login.

One node boots on fresh data, registers the owner, and stops;
its backup is then restored into fresh directories (the node
stopped, per the documented restore posture), refused against
non-empty and locked targets, and refused when corrupt. The
closing proof boots a node on a restored directory and logs
in with the restored account.
"""

from __future__ import annotations

import io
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
from projects.uwuchat.local_node.operator_errors import (
    LocalNodeOperatorError,
)
from projects.uwuchat.local_node.restore import restore_backup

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
    static_dir = tmp_path_factory.mktemp("restore-static")
    (static_dir / "index.html").write_text(
        "<html><body>OP</body></html>", encoding="utf-8")
    config = resolve_config(
        data_dir=tmp_path_factory.mktemp("restore-data"),
        static_dir=static_dir, environ={})
    _boot_register_close(config)
    return SimpleNamespace(config=config)


@pytest.fixture(scope="module")
def archive(
    source: SimpleNamespace,
    tmp_path_factory: pytest.TempPathFactory,
) -> Path:
    """Back up the source node once for the module."""
    out = tmp_path_factory.mktemp("restore-backup") / "node.tar"
    create_backup(source.config, out)
    return out


def _config(data_dir: Path) -> LocalNodeConfig:
    """Return the operator config for one data directory."""
    return LocalNodeConfig(data_dir=data_dir)


def test_restore_into_fresh_dir(
    source: SimpleNamespace, archive: Path, tmp_path: Path,
) -> None:
    """Restore installs the DB and secret owner-only in a new dir."""
    target = tmp_path / "restored"
    code = main(["restore", "--data-dir", str(target),
                 "--from", str(archive)])
    assert code == 0
    db_mode = stat.S_IMODE((target / "airunner.db").stat().st_mode)
    secret_mode = stat.S_IMODE((target / "jwt-secret").stat().st_mode)
    assert db_mode == 0o600
    assert secret_mode == 0o600
    secret = source.config.jwt_secret_path.read_bytes()
    assert (target / "jwt-secret").read_bytes() == secret


def test_restore_refuses_nonempty_without_force(
    archive: Path, tmp_path: Path,
) -> None:
    """A non-empty target needs --force; with it, restore proceeds."""
    target = tmp_path / "occupied"
    restore_backup(_config(target), archive, force=False)
    with pytest.raises(LocalNodeOperatorError, match="non-empty"):
        restore_backup(_config(target), archive, force=False)
    code = main(["restore", "--data-dir", str(target),
                 "--from", str(archive)])
    assert code == 1
    restore_backup(_config(target), archive, force=True)
    assert (target / "airunner.db").is_file()


def _rewrite_manifest(
    archive: Path, out: Path, **changes: object
) -> None:
    """Copy *archive* to *out* with manifest fields replaced."""
    with tarfile.open(archive) as tar:
        members = {
            n: tar.extractfile(n).read() for n in tar.getnames()
        }
    manifest = json.loads(members["manifest.json"])
    manifest.update(changes)
    members["manifest.json"] = json.dumps(manifest).encode()
    with tarfile.open(out, "w") as tar:
        for name, raw in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(raw)
            tar.addfile(info, io.BytesIO(raw))


def test_restore_refuses_corrupt_archives(
    archive: Path, tmp_path: Path,
) -> None:
    """Garbage, missing, and tampered archives install nothing."""
    garbage = tmp_path / "garbage.tar"
    garbage.write_bytes(b"this is not a tar archive")
    tampered = tmp_path / "tampered.tar"
    _rewrite_manifest(archive, tampered, table_count=99999)
    for bad in (garbage, tampered, tmp_path / "missing.tar"):
        target = tmp_path / f"target-{bad.stem}"
        with pytest.raises(LocalNodeOperatorError):
            restore_backup(_config(target), bad, force=False)
        assert not (target / "airunner.db").exists()


def test_restore_refuses_locked_target(
    archive: Path, tmp_path: Path,
) -> None:
    """--force still refuses while a writer holds the database."""
    target = tmp_path / "locked"
    restore_backup(_config(target), archive, force=False)
    holder = sqlite3.connect(target / "airunner.db")
    holder.execute("BEGIN EXCLUSIVE")
    try:
        with pytest.raises(LocalNodeOperatorError, match="locked"):
            restore_backup(_config(target), archive, force=True)
    finally:
        holder.rollback()
        holder.close()


def _assert_restored_login(node: LocalNode) -> None:
    """Assert the restored account logs in on one booted node."""
    from extensions.auth.server.limiter import limiter

    with TestClient(node.app) as client:
        limiter.reset()
        login = client.post("/api/v1/auth/login", json={
            "email": _EMAIL, "password": _PASSWORD})
        assert login.status_code == 200, login.text
        token = login.json()["access_token"]
        me = client.get("/api/v1/auth/me", headers={
            "Authorization": f"Bearer {token}"})
        assert me.status_code == 200, me.text
        assert me.json()["email"] == _EMAIL


def test_restored_node_boots_and_login_works(
    archive: Path, tmp_path: Path,
) -> None:
    """Boot-level proof: restored account logs in on a fresh node."""
    target = tmp_path / "booted"
    restore_backup(_config(target), archive, force=False)
    static_dir = tmp_path / "boot-static"
    static_dir.mkdir()
    (static_dir / "index.html").write_text(
        "<html><body>OP</body></html>", encoding="utf-8")
    config = resolve_config(
        data_dir=target, static_dir=static_dir, environ={})
    saved = os.environ.pop("AIRUNNER_JWT_SECRET", None)
    node = LocalNode(config)
    try:
        node.build_app()
        _assert_restored_login(node)
    finally:
        node.close()
        if saved is not None:
            os.environ["AIRUNNER_JWT_SECRET"] = saved
