"""``backup``: write one tar archive of the node's state.

The database member is a consistent snapshot made with the
SQLite Online Backup API from a read-only connection, never
a raw copy of the live WAL files, so the node may keep
running while a backup is taken. The archive also carries
the ``jwt-secret`` file when one exists and a manifest (see
:mod:`.backup_manifest`). The archive file is created
owner-only (0600) and an existing destination is refused.
"""

from __future__ import annotations

import os
import sqlite3
import tarfile
import tempfile
from pathlib import Path

from projects.uwuchat.local_node.backup_manifest import (
    MANIFEST_FILENAME,
    build_manifest,
    dump_manifest,
)
from projects.uwuchat.local_node.config import (
    DATABASE_FILENAME,
    JWT_SECRET_FILENAME,
    LocalNodeConfig,
)
from projects.uwuchat.local_node.node_db import (
    open_engine,
    require_accounts_table,
    require_sqlite_file,
    table_names,
)
from projects.uwuchat.local_node.operator_errors import (
    LocalNodeOperatorError,
)


def _snapshot_database(db_path: Path, snapshot: Path) -> None:
    """Write a consistent snapshot of *db_path* to *snapshot*."""
    source = sqlite3.connect(
        f"file:{db_path}?mode=ro", uri=True
    )
    try:
        dest = sqlite3.connect(snapshot)
        try:
            source.backup(dest)
        finally:
            dest.close()
    finally:
        source.close()


def _snapshot_table_count(snapshot: Path) -> int:
    """Verify one snapshot; return its table count."""
    require_sqlite_file(snapshot)
    engine = open_engine(snapshot)
    try:
        require_accounts_table(engine)
        return len(table_names(engine))
    finally:
        engine.dispose()


def _add_member(
    archive: tarfile.TarFile, source: Path, arcname: str
) -> None:
    """Add one file member with owner-only permissions."""
    info = archive.gettarinfo(str(source), arcname)
    info.mode = 0o600
    with source.open("rb") as stream:
        archive.addfile(info, stream)


def _write_archive(
    out: Path,
    manifest: dict[str, object],
    snapshot: Path,
    jwt_secret: Path | None,
) -> None:
    """Write the tar archive at *out* with mode 0600."""
    import io

    handle = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with (
        os.fdopen(handle, "wb") as stream,
        tarfile.open(fileobj=stream, mode="w") as archive,
    ):
        raw = dump_manifest(manifest)
        info = tarfile.TarInfo(MANIFEST_FILENAME)
        info.size = len(raw)
        info.mode = 0o600
        archive.addfile(info, io.BytesIO(raw))
        _add_member(archive, snapshot, DATABASE_FILENAME)
        if jwt_secret is not None:
            _add_member(archive, jwt_secret, JWT_SECRET_FILENAME)


def _prepare_output(out: Path) -> None:
    """Refuse an existing *out*; create its parent directory."""
    if out.exists():
        raise LocalNodeOperatorError(
            f"backup destination already exists: {out}; "
            "choose a new file name"
        )
    out.parent.mkdir(parents=True, exist_ok=True)


def create_backup(
    config: LocalNodeConfig, out: Path
) -> dict[str, object]:
    """Back up the node at *config* into the archive *out*.

    Returns the manifest written into the archive.
    """
    require_sqlite_file(config.db_path)
    _prepare_output(out)
    fd, temp_name = tempfile.mkstemp(
        prefix=".node-backup-", suffix=".db", dir=out.parent
    )
    os.close(fd)
    snapshot = Path(temp_name)
    try:
        manifest = _build_backup(config, out, snapshot)
    finally:
        snapshot.unlink(missing_ok=True)
    os.chmod(out, 0o600)
    return manifest


def _build_backup(
    config: LocalNodeConfig, out: Path, snapshot: Path
) -> dict[str, object]:
    """Snapshot, verify, and archive; clean up on failure."""
    try:
        _snapshot_database(config.db_path, snapshot)
        count = _snapshot_table_count(snapshot)
        jwt = config.jwt_secret_path
        manifest = build_manifest(count, jwt.is_file())
        _write_archive(
            out, manifest, snapshot, jwt if jwt.is_file() else None
        )
    except BaseException:
        out.unlink(missing_ok=True)
        raise
    return manifest


__all__ = ["create_backup"]
