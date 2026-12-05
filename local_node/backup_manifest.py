"""The small JSON manifest inside every backup archive.

The manifest records when the backup was made, how many
tables the snapshot holds, and the application version that
made it. It also states, in plain words, that the archive
contains credentials: the database holds password hashes and
the archive carries the node's JWT secret, so the file must
be stored like a password. The archive is not encrypted.
"""

from __future__ import annotations

import datetime
import json

from projects.uwuchat.local_node.config import (
    DATABASE_FILENAME,
    JWT_SECRET_FILENAME,
)
from projects.uwuchat.local_node.operator_errors import (
    LocalNodeOperatorError,
)

BACKUP_FORMAT = "uwuchat-local-node-backup"
BACKUP_VERSION = 1
MANIFEST_FILENAME = "manifest.json"
CREDENTIALS_WARNING = (
    "This archive contains credentials: the database holds "
    "password hashes and the archive carries the node's JWT "
    "secret. Store this file like a password. The archive "
    "is not encrypted."
)


def app_version() -> str:
    """Return the application version string, or ``unknown``."""
    from airunner_engine.utils.application.get_version import (
        get_version,
    )

    return get_version() or "unknown"


def build_manifest(
    table_count: int, jwt_secret_included: bool
) -> dict[str, object]:
    """Return the manifest for one new backup."""
    return {
        "format": BACKUP_FORMAT,
        "version": BACKUP_VERSION,
        "created_at": datetime.datetime.now(
            datetime.UTC
        ).isoformat(),
        "app_version": app_version(),
        "table_count": table_count,
        "database": DATABASE_FILENAME,
        "jwt_secret": (
            JWT_SECRET_FILENAME if jwt_secret_included else None
        ),
        "contains_credentials": True,
        "warning": CREDENTIALS_WARNING,
    }


def dump_manifest(manifest: dict[str, object]) -> bytes:
    """Serialize *manifest* as the archive's JSON member."""
    text = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    return text.encode("utf-8")


def _corrupt(reason: str) -> LocalNodeOperatorError:
    """Return the corrupt-manifest error for *reason*."""
    return LocalNodeOperatorError(
        f"corrupt backup archive: manifest {reason}"
    )


def load_manifest(raw: bytes) -> dict[str, object]:
    """Parse and validate one archive manifest."""
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise _corrupt("is not valid JSON") from exc
    if not isinstance(parsed, dict):
        raise _corrupt("is not a JSON object")
    _validate_manifest(parsed)
    return parsed


def _validate_manifest(manifest: dict[str, object]) -> None:
    """Refuse a manifest this build cannot restore from."""
    if manifest.get("format") != BACKUP_FORMAT:
        raise _corrupt("has an unknown format")
    if manifest.get("version") != BACKUP_VERSION:
        raise _corrupt(
            f"version {manifest.get('version')!r} is not "
            f"supported (expected {BACKUP_VERSION})"
        )
    if manifest.get("database") != DATABASE_FILENAME:
        raise _corrupt("names an unexpected database file")
    count = manifest.get("table_count")
    if not isinstance(count, int) or isinstance(count, bool):
        raise _corrupt("table_count is not an integer")
    if count < 0:
        raise _corrupt("table_count is negative")
    created = manifest.get("created_at")
    if not isinstance(created, str) or not created.strip():
        raise _corrupt("created_at is missing")


__all__ = [
    "BACKUP_FORMAT",
    "BACKUP_VERSION",
    "CREDENTIALS_WARNING",
    "MANIFEST_FILENAME",
    "app_version",
    "build_manifest",
    "dump_manifest",
    "load_manifest",
]
