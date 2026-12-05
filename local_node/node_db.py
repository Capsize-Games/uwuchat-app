"""Shared node-database checks for the operator commands.

Operator commands open the database *file* in the data
directory and nothing else: they never read
``AIRUNNER_DATABASE_URL``, so a hosted PostgreSQL database
cannot be targeted by construction. The file must carry the
SQLite header and the public ``accounts`` table before any
command reads or writes a row. SQLAlchemy imports stay lazy
so importing this module stays side-effect free.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from projects.uwuchat.local_node.config import LocalNodeConfig
from projects.uwuchat.local_node.operator_errors import (
    LocalNodeOperatorError,
)

if TYPE_CHECKING:
    import sqlalchemy as sa

SQLITE_HEADER = b"SQLite format 3\x00"
_ACCOUNT_COLUMNS = frozenset({"id", "email", "is_superuser"})


def require_sqlite_file(db_path: Path) -> None:
    """Refuse unless *db_path* is an existing SQLite file."""
    if not db_path.is_file():
        raise LocalNodeOperatorError(
            f"no Local Node database at {db_path}; "
            "start the node once so it creates one, "
            "or pass the right --data-dir"
        )
    with db_path.open("rb") as stream:
        header = stream.read(len(SQLITE_HEADER))
    if header != SQLITE_HEADER:
        raise LocalNodeOperatorError(
            f"refusing non-SQLite database file: {db_path}"
        )


def open_engine(db_path: Path) -> sa.Engine:
    """Return a configured engine for one SQLite file."""
    from airunner_engine.database.db.engine import (
        create_configured_engine,
    )

    return create_configured_engine(f"sqlite:///{db_path}")


def open_node_engine(config: LocalNodeConfig) -> sa.Engine:
    """Return a configured engine for the node's own database."""
    return open_engine(config.db_path)


def table_names(engine: sa.Engine) -> tuple[str, ...]:
    """Return the database's table names, sorted."""
    import sqlalchemy as sa

    return tuple(sorted(sa.inspect(engine).get_table_names()))


def require_accounts_table(engine: sa.Engine) -> None:
    """Refuse unless the database holds the accounts table."""
    import sqlalchemy as sa

    inspector = sa.inspect(engine)
    if not inspector.has_table("accounts"):
        raise LocalNodeOperatorError(
            "database has no accounts table; "
            "this is not a Local Node database"
        )
    columns = {
        column["name"] for column in inspector.get_columns("accounts")
    }
    missing = _ACCOUNT_COLUMNS - columns
    if missing:
        raise LocalNodeOperatorError(
            "accounts table is missing columns "
            f"{sorted(missing)}; not a Local Node database"
        )


__all__ = [
    "open_engine",
    "open_node_engine",
    "require_accounts_table",
    "require_sqlite_file",
    "table_names",
]
