"""``grant-admin``: make one node account a superuser.

Sets ``Account.is_superuser`` for the account with the given
email in the node database. The node owner invokes this
explicitly; there is no automatic first-account seeding.

Running-node posture: stop the node first. The write is one
row in one short transaction and SQLite WAL plus the engine's
``busy_timeout`` tolerate a second writer briefly, but if the
database is locked the command refuses instead of retrying on
its own. It is idempotent: an account that already is a
superuser is reported unchanged and no write happens.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from projects.uwuchat.local_node.config import LocalNodeConfig
from projects.uwuchat.local_node.node_db import (
    open_node_engine,
    require_accounts_table,
    require_sqlite_file,
)
from projects.uwuchat.local_node.operator_errors import (
    LocalNodeOperatorError,
)

if TYPE_CHECKING:
    import sqlalchemy as sa


def _normalize_email(email: str) -> str:
    """Return *email* as registration stores it."""
    normalized = email.strip().lower()
    if not normalized:
        raise LocalNodeOperatorError("--email must not be empty")
    return normalized


def _accounts_table() -> sa.Table:
    """Return the ORM ``accounts`` table (lazy model import)."""
    from extensions.auth.server.models import Account

    return Account.__table__


def _find_account(
    connection: sa.Connection,
    table: sa.Table,
    email: str,
) -> tuple[int, str, bool]:
    """Return ``(id, stored email, is_superuser)`` for *email*."""
    import sqlalchemy as sa

    rows = connection.execute(
        sa.select(table.c.id, table.c.email, table.c.is_superuser)
        .where(table.c.email == email)
    ).all()
    if not rows:
        raise LocalNodeOperatorError(
            f"no account with email {email!r} in this node "
            "database; register the account first, then re-run"
        )
    if len(rows) > 1:
        raise LocalNodeOperatorError(
            f"email {email!r} matches {len(rows)} accounts; "
            "refusing to guess"
        )
    row = rows[0]
    return int(row[0]), str(row[1]), bool(row[2])


def _set_superuser(
    connection: sa.Connection, table: sa.Table, account_id: int
) -> None:
    """Set ``is_superuser`` on one account row."""
    import sqlalchemy as sa

    result = connection.execute(
        sa.update(table)
        .where(table.c.id == account_id)
        .values(is_superuser=True)
    )
    if result.rowcount != 1:
        raise LocalNodeOperatorError(
            f"expected to update 1 account row, "
            f"updated {result.rowcount}"
        )


def _grant(engine: sa.Engine, email: str) -> tuple[int, str, bool]:
    """Run the grant transaction on one open engine."""
    require_accounts_table(engine)
    table = _accounts_table()
    with engine.begin() as connection:
        account_id, stored, already = _find_account(
            connection, table, email
        )
        if already:
            return account_id, stored, False
        _set_superuser(connection, table, account_id)
    return account_id, stored, True


def grant_admin(
    config: LocalNodeConfig, email: str
) -> tuple[int, str, bool]:
    """Make the account with *email* a superuser.

    Returns ``(account id, stored email, changed)``; ``changed``
    is false when the account already was a superuser.
    """
    import sqlalchemy as sa

    normalized = _normalize_email(email)
    require_sqlite_file(config.db_path)
    engine = open_node_engine(config)
    try:
        return _grant(engine, normalized)
    except sa.exc.OperationalError as exc:
        if "locked" in str(exc).lower():
            raise LocalNodeOperatorError(
                "node database is locked; stop the Local Node "
                "and re-run grant-admin"
            ) from exc
        raise
    finally:
        engine.dispose()


__all__ = ["grant_admin"]
