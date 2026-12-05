"""The UwUchat test suite must not run against the application database.

``_db`` calls ``setup_database()``, which creates schemas and applies
migrations.  It used to fall back to ``AIRUNNER_DATABASE_URL``, so a
developer with only their normal database URL exported would have the
suite migrate and write to the database they work in — with no error
and no visible difference from a clean run.

These tests exercise the guard entirely with doubles: no connection is
opened, and ``setup_database`` is replaced by a fake that records
whether it was reached.
"""

from __future__ import annotations

import pytest

from projects.uwuchat.server.tests.conftest import (
    APP_DB_ENV,
    TEST_DB_ENV,
    DatabaseTargetError,
    normalize_db_url,
    resolve_test_database_url,
)

_APP = "postgresql+psycopg://airunner:airunner@db:5432/airunner"
_TEST = "postgresql+psycopg://airunner:airunner@db:5432/airunner_test"


class TestNormalization:
    """Two URLs naming the same database must compare equal."""

    def test_driver_suffix_is_ignored(self) -> None:
        assert normalize_db_url(
            "postgresql+psycopg://u:p@h/db"
        ) == normalize_db_url("postgresql://u:p@h/db")

    def test_postgres_and_postgresql_schemes_match(self) -> None:
        assert normalize_db_url(
            "postgres://u:p@h/db"
        ) == normalize_db_url("postgresql://u:p@h/db")

    def test_credentials_do_not_make_a_target_distinct(self) -> None:
        """Different users on the same database are the same database."""
        assert normalize_db_url(
            "postgresql://alice:s3cret@h/db"
        ) == normalize_db_url("postgresql://bob:hunter2@h/db")

    def test_default_port_is_explicit(self) -> None:
        assert normalize_db_url(
            "postgresql://u:p@h/db"
        ) == normalize_db_url("postgresql://u:p@h:5432/db")

    def test_loopback_spellings_are_aliases(self) -> None:
        for host in ("127.0.0.1", "0.0.0.0", "[::1]"):
            assert normalize_db_url(
                f"postgresql://u:p@{host}/db"
            ) == normalize_db_url("postgresql://u:p@localhost/db")

    def test_different_database_names_are_distinct(self) -> None:
        assert normalize_db_url(_APP) != normalize_db_url(_TEST)

    def test_different_ports_are_distinct(self) -> None:
        assert normalize_db_url(
            "postgresql://u:p@h:5432/db"
        ) != normalize_db_url("postgresql://u:p@h:5433/db")

    def test_unresolvable_hostnames_compare_literally(self) -> None:
        """"db" may or may not be localhost; assume it is not.

        Guessing an alias without a DNS lookup could let a genuinely
        distinct target be rejected, so only known spellings of the
        loopback address are folded together.
        """
        assert normalize_db_url(
            "postgresql://u:p@db/x"
        ) != normalize_db_url("postgresql://u:p@localhost/x")


class TestResolution:
    """resolve_test_database_url accepts only a distinct, valid target."""

    def test_distinct_target_is_accepted(self) -> None:
        assert resolve_test_database_url(_TEST, _APP) == _TEST

    def test_missing_target_is_rejected(self) -> None:
        with pytest.raises(DatabaseTargetError) as exc:
            resolve_test_database_url(None, _APP)
        assert TEST_DB_ENV in str(exc.value)

    def test_empty_target_is_rejected(self) -> None:
        with pytest.raises(DatabaseTargetError):
            resolve_test_database_url("", _APP)

    def test_same_as_application_is_rejected(self) -> None:
        with pytest.raises(DatabaseTargetError) as exc:
            resolve_test_database_url(_APP, _APP)
        assert APP_DB_ENV in str(exc.value)

    def test_same_as_application_via_alias_is_rejected(self) -> None:
        """The check survives a differently-spelled but identical URL."""
        app = "postgresql+psycopg://airunner:pw@127.0.0.1:5432/airunner"
        test = "postgres://someone_else:other@localhost/airunner"
        with pytest.raises(DatabaseTargetError):
            resolve_test_database_url(test, app)

    def test_non_postgres_target_is_rejected(self) -> None:
        with pytest.raises(DatabaseTargetError) as exc:
            resolve_test_database_url("sqlite:///tmp/test.db", _APP)
        assert "PostgreSQL" in str(exc.value)

    def test_malformed_target_is_rejected(self) -> None:
        with pytest.raises(DatabaseTargetError):
            resolve_test_database_url("postgresql://", _APP)

    def test_target_without_a_database_name_is_rejected(self) -> None:
        with pytest.raises(DatabaseTargetError):
            resolve_test_database_url("postgresql://u:p@host", _APP)

    def test_unset_application_url_does_not_block_a_valid_target(
        self,
    ) -> None:
        """With no application URL there is nothing to collide with."""
        assert resolve_test_database_url(_TEST, None) == _TEST


class TestSetupIsNotReached:
    """The fake setup must not run for a target the guard rejects."""

    def _run_fixture(
        self, monkeypatch: pytest.MonkeyPatch, test_url, app_url
    ) -> list[str]:
        """Drive the guard the way the _db fixture does, with doubles."""
        from projects.uwuchat.server.tests import conftest

        called: list[str] = []
        monkeypatch.setattr(
            conftest, "setup_database", lambda: called.append("setup")
        )
        monkeypatch.setattr(conftest, "reset_engine", lambda: None)
        resolved = conftest.resolve_test_database_url(test_url, app_url)
        conftest.reset_engine()
        conftest.setup_database()
        assert resolved == test_url
        return called

    def test_setup_runs_for_a_distinct_target(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        assert self._run_fixture(monkeypatch, _TEST, _APP) == ["setup"]

    @pytest.mark.parametrize(
        "bad",
        [None, "", _APP, "sqlite:///tmp/t.db", "postgresql://"],
        ids=["missing", "empty", "same-as-app", "not-postgres", "malformed"],
    )
    def test_setup_never_runs_for_a_rejected_target(
        self, monkeypatch: pytest.MonkeyPatch, bad
    ) -> None:
        with pytest.raises(DatabaseTargetError):
            self._run_fixture(monkeypatch, bad, _APP)
