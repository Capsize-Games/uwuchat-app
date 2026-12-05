"""``restore``: install a backup archive into a data dir.

Stop the node first. The archive is verified before anything
is written: manifest, member names, SQLite header, accounts
table, and table count must all agree, so a corrupt archive
leaves the target untouched. A non-empty data directory is
refused unless ``--force`` is passed, and even then a locked
database (a node still running) is refused. Stale WAL
sidecars are removed so they cannot pair with the restored
database file.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import tarfile
import tempfile
from pathlib import Path

from projects.uwuchat.local_node.backup_manifest import (
    MANIFEST_FILENAME,
    load_manifest,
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

_ALLOWED_MEMBERS = frozenset(
    {MANIFEST_FILENAME, DATABASE_FILENAME, JWT_SECRET_FILENAME}
)
_MAX_SECRET_BYTES = 64 * 1024
_WAL_SUFFIXES = ("-wal", "-shm", "-journal")


def _corrupt(reason: str) -> LocalNodeOperatorError:
    """Return the corrupt-archive error for *reason*."""
    return LocalNodeOperatorError(f"corrupt backup archive: {reason}")


def _open_archive(source: Path) -> tarfile.TarFile:
    """Open *source* as a tar archive, or refuse as corrupt."""
    try:
        return tarfile.open(source, "r:*")
    except (tarfile.TarError, OSError, EOFError) as exc:
        raise _corrupt("not a readable tar archive") from exc


def _checked_members(
    archive: tarfile.TarFile,
) -> dict[str, tarfile.TarInfo]:
    """Return members by name; refuse anything unexpected."""
    try:
        found = archive.getmembers()
    except (tarfile.TarError, OSError, EOFError) as exc:
        raise _corrupt("truncated or unreadable archive") from exc
    members: dict[str, tarfile.TarInfo] = {}
    for member in found:
        if member.name not in _ALLOWED_MEMBERS or not member.isfile():
            raise _corrupt(f"unexpected member {member.name!r}")
        members[member.name] = member
    for required in (MANIFEST_FILENAME, DATABASE_FILENAME):
        if required not in members:
            raise _corrupt(f"missing {required}")
    return members


def _member_bytes(
    archive: tarfile.TarFile, member: tarfile.TarInfo
) -> bytes:
    """Read one small member fully, or refuse as corrupt."""
    stream = archive.extractfile(member)
    if stream is None:
        raise _corrupt(f"cannot read member {member.name!r}")
    with stream:
        return stream.read()


def _extract_database(
    archive: tarfile.TarFile,
    member: tarfile.TarInfo,
    dest: Path,
) -> None:
    """Copy the database member to *dest* for verification."""
    stream = archive.extractfile(member)
    if stream is None:
        raise _corrupt(f"cannot read member {member.name!r}")
    with stream, dest.open("wb") as out:
        shutil.copyfileobj(stream, out)


def _extract(
    source: Path, work_dir: Path
) -> tuple[dict[str, object], Path, bytes | None]:
    """Extract one archive into *work_dir*; return its parts."""
    with _open_archive(source) as archive:
        members = _checked_members(archive)
        manifest = load_manifest(
            _member_bytes(archive, members[MANIFEST_FILENAME])
        )
        db_copy = work_dir / DATABASE_FILENAME
        _extract_database(
            archive, members[DATABASE_FILENAME], db_copy
        )
        secret = _extract_secret(archive, members)
    return manifest, db_copy, secret


def _extract_secret(
    archive: tarfile.TarFile,
    members: dict[str, tarfile.TarInfo],
) -> bytes | None:
    """Return the archived JWT secret bytes, when carried."""
    member = members.get(JWT_SECRET_FILENAME)
    if member is None:
        return None
    raw = _member_bytes(archive, member)
    if not raw.strip() or len(raw) > _MAX_SECRET_BYTES:
        raise _corrupt("jwt-secret member is empty or oversized")
    return raw


def _verify_database(
    db_copy: Path, manifest: dict[str, object]
) -> None:
    """Refuse unless *db_copy* matches the manifest."""
    import sqlalchemy as sa

    require_sqlite_file(db_copy)
    engine = open_engine(db_copy)
    try:
        require_accounts_table(engine)
        count = len(table_names(engine))
    except sa.exc.DatabaseError as exc:
        raise _corrupt("database member is not readable") from exc
    finally:
        engine.dispose()
    if count != int(manifest["table_count"]):
        raise _corrupt(
            f"database holds {count} tables, manifest says "
            f"{manifest['table_count']}"
        )


def _require_unlocked(db_path: Path) -> None:
    """Refuse when a running node still holds the database."""
    connection = sqlite3.connect(db_path, timeout=0.25)
    try:
        connection.execute("BEGIN EXCLUSIVE")
        connection.execute("ROLLBACK")
    except sqlite3.OperationalError as exc:
        raise LocalNodeOperatorError(
            "target database is locked; stop the Local Node "
            "and re-run restore"
        ) from exc
    finally:
        connection.close()


def _require_installable(
    config: LocalNodeConfig, force: bool
) -> None:
    """Refuse a non-empty or locked restore target."""
    data_dir = Path(config.data_dir)
    nonempty = data_dir.is_dir() and any(data_dir.iterdir())
    if nonempty and not force:
        raise LocalNodeOperatorError(
            f"refusing to overwrite non-empty data "
            f"directory {data_dir}; stop the node, then "
            "pass --force to replace its database"
        )
    if config.db_path.is_file():
        _require_unlocked(config.db_path)


def _remove_wal_sidecars(config: LocalNodeConfig) -> None:
    """Drop WAL sidecars that belong to the replaced database."""
    for suffix in _WAL_SUFFIXES:
        sidecar = config.db_path.with_name(
            config.db_path.name + suffix
        )
        sidecar.unlink(missing_ok=True)


def _write_secret(path: Path, raw: bytes) -> None:
    """Write the JWT secret file owner-only."""
    handle = os.open(
        path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600
    )
    with os.fdopen(handle, "wb") as stream:
        stream.write(raw)
    os.chmod(path, 0o600)


def _install(
    config: LocalNodeConfig, db_copy: Path, secret: bytes | None
) -> None:
    """Install the verified database (and secret) in place."""
    data_dir = Path(config.data_dir)
    os.makedirs(data_dir, mode=0o700, exist_ok=True)
    try:
        os.chmod(data_dir, 0o700)
    except OSError:
        pass
    _remove_wal_sidecars(config)
    shutil.copyfile(db_copy, config.db_path)
    os.chmod(config.db_path, 0o600)
    if secret is not None:
        _write_secret(config.jwt_secret_path, secret)


def restore_backup(
    config: LocalNodeConfig, source: Path, force: bool
) -> dict[str, object]:
    """Restore the archive *source* into the node's data dir.

    Returns the archive's manifest.
    """
    if not source.is_file():
        raise LocalNodeOperatorError(
            f"backup archive not found: {source}"
        )
    with tempfile.TemporaryDirectory(
        prefix="node-restore-"
    ) as work:
        manifest, db_copy, secret = _extract(source, Path(work))
        _verify_database(db_copy, manifest)
        _require_installable(config, force)
        _install(config, db_copy, secret)
    return manifest


__all__ = ["restore_backup"]
