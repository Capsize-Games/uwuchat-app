"""Guarded tests for explicit Capsize linking and locked UwU sessions."""

from __future__ import annotations

import os
import uuid

import pytest
from airunner_engine.database.db.engine import create_configured_engine
from airunner_engine.database.session import reset_engine
from airunner_engine.database.setup_database import setup_database
from airunner_engine.utils.crypto.dek_cache import cache_set
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from extensions.auth.server.data_export_routes import router as export_router
from extensions.auth.server.jwt import decode_token
from extensions.auth.server.limiter import limiter
from extensions.auth.server.models import Account
from extensions.auth.server.routes import router as auth_router
from extensions.auth.server.storage import public_session
from projects.uwuchat_hosted.server.capsize_identity import identity_service
from projects.uwuchat_hosted.server.capsize_identity.routes import (
    router as identity_router,
)

_PASSWORD = "TestOnly!Capsize-Identity-Password-493"


def _app() -> FastAPI:
    """Build a small auth app with real auth middleware."""
    from extensions.auth.server.middleware import register

    limiter.enabled = False
    app = FastAPI()
    register(app)
    app.include_router(auth_router, prefix="/api/v1/auth")
    app.include_router(export_router, prefix="/api/v1/auth")
    app.include_router(identity_router, prefix="/api/v1/auth/capsize")
    return app


@pytest.fixture()
def _test_db(monkeypatch: pytest.MonkeyPatch) -> str:
    """Set every database override and verify the live database first."""
    url = os.environ.get("AIRUNNER_TEST_DATABASE_URL")
    assert url, "AIRUNNER_TEST_DATABASE_URL must be configured"
    app_url = os.environ.get("AIRUNNER_DATABASE_URL")
    for name in (
        "DATABASE_URL", "AIRUNNER_DATABASE_URL",
        "AIRUNNER_TEST_DATABASE_URL",
    ):
        monkeypatch.setenv(name, url)
    # This file registers accounts over HTTP; the extension default
    # is waitlist mode, which 403s tokenless registration.
    monkeypatch.setenv("AIRUNNER_SIGNUP_MODE", "open")
    reset_engine()
    _assert_database_name(url, app_url)
    setup_database(url)
    reset_engine()
    return url


def _assert_database_name(url: str, app_url: str | None) -> None:
    """Inspect libpq's real connection before schema setup mutates it.

    Fail closed unless the target is disposable: never the
    application's database, and the name must say test. (This used
    to demand one specific dev-machine database name, which CI
    never provides.)
    """
    from sqlalchemy.engine import make_url

    engine = create_configured_engine(url)
    try:
        with engine.connect() as connection:
            dbname = connection.connection.driver_connection.info.dbname
            app_dbname = make_url(app_url).database if app_url else None
            assert dbname != app_dbname, (
                "refusing to run destructive identity tests against "
                f"the application database {dbname!r}"
            )
            assert "test" in dbname, (
                f"refusing: database {dbname!r} does not look disposable"
            )
    finally:
        engine.dispose()


@pytest.fixture()
def _registered(_test_db: str) -> dict:
    """Register one synthetic account in the guarded test database."""
    email = f"capsize-{uuid.uuid4().hex}@example.invalid"
    client = TestClient(_app())
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": _PASSWORD},
    )
    assert response.status_code == 201
    return {
        "client": client,
        "email": email,
        "password": SecretStr(_PASSWORD),
        "access_token": SecretStr(response.json()["access_token"]),
    }


def _headers(data: dict) -> dict[str, str]:
    """Return bearer headers for the synthetic UwU account."""
    token = data["access_token"].get_secret_value()
    return {"Authorization": f"Bearer {token}"}


def _account_id(email: str) -> int:
    """Find the synthetic account without copying private fields."""
    with public_session() as session:
        return session.query(Account.id).filter_by(email=email).scalar()


def _mock_capsize_subject(monkeypatch, email: str) -> None:
    """Stub only the remote signature boundary for account API tests."""
    claims = {
        "iss": "https://identity.example.invalid",
        "sub": f"opaque-{uuid.uuid4().hex}",
        "email": email,
        "email_verified": True,
    }
    monkeypatch.setattr(
        identity_service, "verify_capsize_access_token",
        lambda _token, _scope: claims,
    )


def _link_identity(client: TestClient, data: dict):
    """Submit both local and external account-link proofs."""
    return client.post(
        "/api/v1/auth/capsize/link", headers=_headers(data),
        json={"current_password": _PASSWORD, "access_token": "test-token"},
    )


def _login_capsize(client: TestClient):
    """Exchange a synthetic signed identity for a local locked session."""
    return client.post(
        "/api/v1/auth/capsize/login", json={"access_token": "test-token"}
    )


def test_public_identity_config_omits_internal_jwks_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Expose only settings needed by the public OAuth client."""
    monkeypatch.setenv("CAPSIZE_OIDC_ISSUER", "https://id.example.invalid/")
    monkeypatch.setenv(
        "CAPSIZE_OIDC_JWKS_URL", "http://identity-internal:8000/jwks"
    )
    response = TestClient(_app()).get("/api/v1/auth/capsize/config")
    assert response.status_code == 200
    assert response.json() == {
        "enabled": True,
        "issuer": "https://id.example.invalid",
        "client_id": "uwuchat-web",
        "audience": "capsize-service",
    }
    assert "Cache-Control" in response.headers
    assert "internal" not in response.text


def test_sso_link_never_matches_by_email_and_keeps_dek_locked(
    _registered: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Require dual proof, map only issuer+subject, and lock SSO tokens."""
    _mock_capsize_subject(monkeypatch, _registered["email"])
    client = _registered["client"]
    unlinked = _login_capsize(client)
    assert unlinked.status_code == 401
    link = _link_identity(client, _registered)
    assert link.status_code == 200
    account_id = _account_id(_registered["email"])
    identity = _login_capsize(client)
    assert identity.status_code == 200
    locked = decode_token(identity.json()["access_token"], "access")
    assert locked["sub"] == str(account_id)
    assert locked["dek_unlocked"] is False
    _assert_locked_access(client, identity.json(), account_id)


def _assert_locked_access(
    client: TestClient, tokens: dict, account_id: int
) -> None:
    """Check refresh preserves lock and encrypted data routes are blocked."""
    cache_set(account_id, b"synthetic cached DEK")
    refresh = decode_token(tokens["refresh_token"], "refresh")
    assert refresh["dek_unlocked"] is False
    status = client.get(
        "/api/v1/auth/capsize/identity/status",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert status.json()["dek_unlocked"] is False
    blocked = client.get(
        "/api/v1/auth/data-export",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert blocked.status_code == 423


def _assert_session_unlocked(client: TestClient, access_token: str) -> None:
    """Confirm the status endpoint sees the activated DEK cache."""
    response = client.get(
        "/api/v1/auth/capsize/identity/status",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert response.json()["dek_unlocked"] is True


def test_password_unlock_issues_unlocked_session(
    _registered: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Unlock reuses the existing envelope instead of replacing its DEK."""
    _mock_capsize_subject(monkeypatch, _registered["email"])
    client = _registered["client"]
    _link_identity(client, _registered)
    sso = _login_capsize(client).json()
    unlocked = client.post(
        "/api/v1/auth/capsize/unlock",
        headers={"Authorization": f"Bearer {sso['access_token']}"},
        json={"current_password": _PASSWORD},
    )
    assert unlocked.status_code == 200
    payload = decode_token(unlocked.json()["access_token"], "access")
    assert payload["dek_unlocked"] is True
    _assert_session_unlocked(client, unlocked.json()["access_token"])
