"""Shared helpers for the A3 client-keys Local Node tests."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from httpx import Response

from extensions.auth.server.models import Account
from extensions.auth.server.storage import public_session
from projects.uwuchat.local_node.boot import LocalNode
from projects.uwuchat.local_node.config import resolve_config
from projects.uwuchat.server.models.client_key_envelope import (
    ClientKeyEnvelope,
)

PASSWORD = "correct horse battery staple 42!"
NEW_PASSWORD = "Tr0ub4dor&3 battery staple"
UNLOCK = "a separate unlock secret 123"
NEW_UNLOCK = "a replacement unlock secret 456"
RECOVERY = "recovery secret written on paper 789"
BASE = "/api/v1/auth/capsize/client-keys"
UNLOCK_PATH = "/api/v1/auth/capsize/unlock"


def write_index(static_dir: Path) -> None:
    """Write the minimal index the static mount requires."""
    static_dir.mkdir(parents=True, exist_ok=True)
    (static_dir / "index.html").write_text(
        "<html><body>CLIENT_KEYS_TEST_INDEX</body></html>",
        encoding="utf-8",
    )


def boot_node(
    factory: pytest.TempPathFactory, label: str
) -> Iterator[SimpleNamespace]:
    """Boot one Local Node on fresh data; close it afterwards."""
    data_dir = factory.mktemp(f"{label}-data")
    static_dir = factory.mktemp(f"{label}-static")
    write_index(static_dir)
    config = resolve_config(
        data_dir=data_dir, static_dir=static_dir, environ={}
    )
    booted = LocalNode(config)
    booted.build_app()
    yield SimpleNamespace(node=booted, app=booted.app, config=config)
    booted.close()


@contextmanager
def node_client(node: SimpleNamespace) -> Iterator[TestClient]:
    """Yield a TestClient inside the booted app's lifespan."""
    with TestClient(node.app) as test_client:
        yield test_client


def bearer(tokens: dict) -> dict[str, str]:
    """Return the Authorization header for one token pair."""
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def register(client: TestClient, email: str) -> dict:
    """Register one account; return its token pair."""
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "tos_agreed": True,
            "age_confirmed": True,
            "entertainment_confirmed": True,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def account_id_of(client: TestClient, tokens: dict) -> int:
    """Resolve one account's id via /me."""
    me = client.get("/api/v1/auth/me", headers=bearer(tokens))
    assert me.status_code == 200, me.text
    return int(me.json()["id"])


def migrate_body(password: str = PASSWORD) -> dict:
    """Build one migration request body."""
    return {
        "current_password": password,
        "unlock_secret": UNLOCK,
        "recovery_secret": RECOVERY,
    }


def migrate(client: TestClient, tokens: dict) -> dict:
    """Run a successful A3 migration; return unlocked tokens."""
    response = client.post(
        f"{BASE}/migrate", headers=bearer(tokens), json=migrate_body()
    )
    assert response.status_code == 200, response.text
    return response.json()


def unlock(client: TestClient, tokens: dict, secret: str) -> Response:
    """POST one unlock attempt with *secret*."""
    return client.post(
        UNLOCK_PATH,
        headers=bearer(tokens),
        json={"current_password": secret},
    )


def envelope_row(account_id: int) -> ClientKeyEnvelope | None:
    """Read the A3 envelope row for one account, if any."""
    with public_session() as session:
        row = (
            session.query(ClientKeyEnvelope)
            .filter_by(account_id=account_id)
            .first()
        )
        if row is not None:
            session.expunge(row)
        return row


def password_wrap(account_id: int) -> str | None:
    """Read the legacy password-wrapped DEK for one account."""
    with public_session() as session:
        return (
            session.query(Account.wrapped_dek)
            .filter_by(id=account_id)
            .scalar()
        )
