"""Hosted-profile extension proofs against the real application.

Mirror of the local-node boot proofs, but booted WITH the hosted
profile enabled (``projects.uwuchat_hosted.config`` appended to
``AIRUNNER_EXTENSIONS``): the hosted-only families must be served
here — the exact inverse of the local-node absence assertions
(``test_quota_family_absent_on_local_node``,
``test_http_families`` capsize 404s).

Unsecured paths assert non-404 (a mounted route answers 200/401/403
depending on auth; an absent family answers 404 after auth passes,
or 401 before it — never confused with the local-node expectations).
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from projects.uwuchat.local_node.boot import LocalNode
from projects.uwuchat.local_node.config import resolve_config

_INDEX_MARKER = "HOSTED_PROFILE_TEST_INDEX"
_EMAIL = "hosted-owner@example.local"
_PASSWORD = "correct horse battery staple 42!"

_HOSTED_EXTENSIONS = (
    "extensions.auth.config,"
    "projects.uwuchat.config,"
    "projects.uwuchat_hosted.config"
)


def _write_static_index(static_dir: Path) -> None:
    """Write a marker index.html into *static_dir*."""
    static_dir.mkdir(parents=True, exist_ok=True)
    (static_dir / "index.html").write_text(
        f"<html><body>{_INDEX_MARKER}</body></html>",
        encoding="utf-8",
    )


@pytest.fixture(scope="module")
def node(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[SimpleNamespace]:
    """Boot one node with the hosted profile on fresh data."""
    previous = os.environ.get("AIRUNNER_EXTENSIONS")
    os.environ["AIRUNNER_EXTENSIONS"] = _HOSTED_EXTENSIONS
    try:
        data_dir = tmp_path_factory.mktemp("hosted-profile-data")
        static_dir = tmp_path_factory.mktemp("hosted-profile-static")
        _write_static_index(static_dir)
        config = resolve_config(
            data_dir=data_dir, static_dir=static_dir, environ={}
        )
        booted = LocalNode(config)
        booted.build_app()
        yield SimpleNamespace(
            node=booted, app=booted.app, config=config
        )
        booted.close()
    finally:
        if previous is None:
            os.environ.pop("AIRUNNER_EXTENSIONS", None)
        else:
            os.environ["AIRUNNER_EXTENSIONS"] = previous


@pytest.fixture(scope="module")
def client(node: SimpleNamespace) -> Iterator[TestClient]:
    """Yield a TestClient inside the booted app's lifespan."""
    with TestClient(node.app) as test_client:
        yield test_client


def _register(client: TestClient) -> dict:
    """Register the single local owner; return the token pair."""
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": _EMAIL,
            "password": _PASSWORD,
            "tos_agreed": True,
            "age_confirmed": True,
            "entertainment_confirmed": True,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture(scope="module")
def owner(client: TestClient) -> dict:
    """Register the owner once for the whole module."""
    return _register(client)


def _bearer(tokens: dict) -> dict[str, str]:
    """Return the Authorization header for one token pair."""
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def test_capsize_family_present_on_hosted_profile(
    client: TestClient,
) -> None:
    """Capsize identity routes exist only with the hosted profile."""
    config = client.get("/api/v1/auth/capsize/config")
    assert config.status_code != 404, config.text
    login = client.post(
        "/api/v1/auth/capsize/login", json={"access_token": "invalid"}
    )
    # Rejected, which proves the route — and therefore the hosted
    # extension — is mounted and live. 401 means the token failed
    # validation; 503 means no OIDC issuer is configured in this
    # environment (token_verifier requires CAPSIZE_OIDC_ISSUER/_JWKS_URL
    # before it even looks at the token). A missing route would 404.
    assert login.status_code in (401, 503), login.text


def test_quota_family_present_on_hosted_profile(
    client: TestClient, owner: dict
) -> None:
    """The reporting-only quota endpoint exists with the profile."""
    response = client.get(
        "/api/v1/usage/quota", headers=_bearer(owner)
    )
    assert response.status_code != 404, response.text


def test_code_credits_family_present_on_hosted_profile(
    client: TestClient, owner: dict
) -> None:
    """Code-credit routes exist (gated: 200 for staff, else 403/401)."""
    response = client.get(
        "/api/v1/uwuchat/code-credits/1",
        headers=_bearer(owner),
    )
    assert response.status_code != 404, response.text
