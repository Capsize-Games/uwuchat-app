"""Shared fixtures for UwUchat server tests.

The ``_db`` fixture runs ``setup_database()``, which creates schemas and
applies migrations.  It used to fall back to ``AIRUNNER_DATABASE_URL``
when no test database was configured, so a developer who had simply
exported their normal database URL would have the test suite migrate
the database they actually work in — silently, and looking exactly like
a normal passing run.

The test target is therefore explicit and must be a different database
from the application's.  Comparison is on (scheme family, host, port,
database name), so credentials alone never make two URLs look distinct.
"""

from __future__ import annotations

import os
from urllib.parse import urlsplit

import pytest

from airunner_engine.database.session import reset_engine
from airunner_engine.database.setup_database import setup_database

TEST_DB_ENV = "AIRUNNER_TEST_DATABASE_URL"
APP_DB_ENV = "AIRUNNER_DATABASE_URL"

# Hostnames that address the same machine.  Deliberately conservative:
# a container hostname such as "db" cannot be resolved to an alias
# without a DNS lookup, so it is compared literally.
_LOCAL_ALIASES = frozenset(
    {"localhost", "127.0.0.1", "0.0.0.0", "::1", "[::1]"}
)
_DEFAULT_PORT = 5432


class DatabaseTargetError(Exception):
    """The configured test database is missing, malformed, or the app's."""


def _is_ci() -> bool:
    """Return whether this run is in CI, where absence is an error."""
    return (os.environ.get("CI") or "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def normalize_db_url(url: str) -> tuple[str, str, int, str]:
    """Return a comparable (scheme, host, port, database) for *url*.

    The SQLAlchemy driver suffix and the credentials are dropped:
    ``postgresql+psycopg://a:b@h/db`` and ``postgres://c:d@h:5432/db``
    address the same database and must compare equal.
    """
    parts = urlsplit(url)
    scheme = parts.scheme.split("+", 1)[0].lower()
    if scheme == "postgres":
        scheme = "postgresql"
    host = (parts.hostname or "").lower()
    if host in _LOCAL_ALIASES:
        host = "localhost"
    port = parts.port or _DEFAULT_PORT
    database = parts.path.lstrip("/")
    return scheme, host, port, database


def _require_postgres(url: str) -> None:
    """Raise unless *url* names a usable PostgreSQL database."""
    scheme, host, _port, database = normalize_db_url(url)
    if scheme != "postgresql":
        raise DatabaseTargetError(
            f"{TEST_DB_ENV} must be a PostgreSQL URL, got scheme "
            f"{scheme!r}"
        )
    if not host or not database:
        raise DatabaseTargetError(
            f"{TEST_DB_ENV} is malformed — it must name a host and a "
            "database"
        )


def resolve_test_database_url(
    test_url: str | None, app_url: str | None
) -> str:
    """Return the test database URL, or raise if it is not usable.

    Raises :class:`DatabaseTargetError` when the target is
    missing, malformed, or the same database as the application's.
    """
    if not test_url:
        raise DatabaseTargetError(
            f"{TEST_DB_ENV} is not set. These tests create schemas and "
            "run migrations, so they need a disposable database of "
            f"their own — they will not fall back to {APP_DB_ENV}."
        )
    _require_postgres(test_url)
    if app_url and normalize_db_url(test_url) == normalize_db_url(app_url):
        raise DatabaseTargetError(
            f"{TEST_DB_ENV} points at the same database as "
            f"{APP_DB_ENV}. Running the suite against it would migrate "
            "and write to the application's data. Point it at a "
            "separate, disposable database."
        )
    return test_url


@pytest.fixture()
def _db(monkeypatch: pytest.MonkeyPatch) -> str:
    """Point the app at an isolated test database and initialise it."""
    try:
        db_url = resolve_test_database_url(
            os.environ.get(TEST_DB_ENV), os.environ.get(APP_DB_ENV)
        )
    except DatabaseTargetError as exc:
        # A misconfigured target is always an error.  An absent one is
        # an error in CI, where the database is part of the job, and a
        # skip locally, where not every developer runs PostgreSQL.
        if os.environ.get(TEST_DB_ENV) or _is_ci():
            pytest.fail(str(exc))
        pytest.skip(str(exc))
    monkeypatch.setenv(APP_DB_ENV, db_url)
    monkeypatch.setenv("AIRUNNER_DISABLE_DB_SETUP_CACHE", "1")
    reset_engine()
    try:
        setup_database()
    except Exception as exc:
        pytest.skip(f"Database unavailable: {exc}")
    return db_url


@pytest.fixture()
def uwuchat_extension_loaded() -> None:
    """Register the real UwUchat extension for one dispatch test.

    The framework discovers project overrides through loaded
    extension configs, not bare importability. Removed afterwards:
    the loader is a process-global singleton and later tests must
    not see it.
    """
    from airunner_engine.extensions.loader import get_loader
    from projects.uwuchat.config import UwuchatExtension

    loader = get_loader()
    loader.configs["uwuchat"] = UwuchatExtension()
    yield
    loader.configs.pop("uwuchat", None)
