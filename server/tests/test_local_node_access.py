"""Local Node Wave 14 proofs: F25 images, F21 code mode.

Harness seeds only (no product-behavior change). F25 places a
PNG through the real ``store_png`` writer, then reads it back on
the node app authed, unauthed, and as another account. F21
seeds only ``Account.is_superuser`` — the exact field
``code_mode_rpc._require_superuser`` checks — and executes the
client's GET/PUT/GET spellings. ``AIRUNNER_BASE_PATH`` froze at
first settings import in this process, so the cached image-root
derivations are pointed at the node data dir boot itself set.
"""

from __future__ import annotations

import base64
import os
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from projects.uwuchat.local_node.boot import LocalNode
from projects.uwuchat.local_node.config import resolve_config

_EMAIL = "wave14-access@example.local"
_PASSWORD = "correct horse battery staple 42!"
_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8"
    "Xw8AAwMCAO+ip1sAAAAASUVORK5CYII="
)


@pytest.fixture(scope="module")
def node(tmp_path_factory: pytest.TempPathFactory) -> Iterator:
    """Boot one Local Node on fresh data for the module."""
    static_dir = tmp_path_factory.mktemp("wave14-acc-static")
    (static_dir / "index.html").write_text(
        "<html><body>W14A</body></html>", encoding="utf-8")
    config = resolve_config(
        data_dir=tmp_path_factory.mktemp("wave14-acc-data"),
        static_dir=static_dir, environ={})
    booted = LocalNode(config)
    booted.build_app()
    yield SimpleNamespace(node=booted, app=booted.app, config=config)
    booted.close()


@pytest.fixture(scope="module")
def client(node: SimpleNamespace) -> Iterator[TestClient]:
    """Yield a TestClient inside the booted app lifespan."""
    with TestClient(node.app) as test_client:
        yield test_client


def _register(client: TestClient, email: str) -> dict:
    """Register one account; return its token pair."""
    from extensions.auth.server.limiter import limiter

    limiter.reset()  # shared 5/min budget; tier-switching pattern
    resp = client.post("/api/v1/auth/register", json={
        "email": email, "password": _PASSWORD, "tos_agreed": True,
        "age_confirmed": True, "entertainment_confirmed": True})
    assert resp.status_code == 201, resp.text
    return resp.json()


@pytest.fixture(scope="module")
def owner(client: TestClient) -> dict:
    """Register the Wave 14 owner once for the module."""
    return _register(client, _EMAIL)


def _bearer(owner: dict) -> dict[str, str]:
    """Return the owner's Authorization header."""
    return {"Authorization": f"Bearer {owner['access_token']}"}


def _account_id(client: TestClient, owner: dict) -> int:
    """Return the owner's account id from the auth API."""
    me = client.get("/api/v1/auth/me", headers=_bearer(owner))
    assert me.status_code == 200, me.text
    return int(me.json()["id"])


def _rpc_one(client: TestClient, owner: dict, method: str,
             path: str, body: dict) -> dict:
    """Run one RPC call over a fresh events socket."""
    url = f"/api/v1/events?token={owner['access_token']}"
    with client.websocket_connect(url) as sock:
        assert sock.receive_json()["type"] == "bootstrap"
        sock.send_json({"type": "rpc", "id": "w14", "method": method,
                        "path": path, "body": body})
        frame = sock.receive_json()
        while frame.get("id") != "w14":
            frame = sock.receive_json()
    return frame


def test_generated_image_served_to_owner_only(
    node: SimpleNamespace, client: TestClient, owner: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """F25: stored PNG serves authed 200, unauthed 401, other 404."""
    import airunner_engine.settings as settings_mod

    from projects.uwuchat.server import generated_image_routes
    from projects.uwuchat.server.tools.image_tools._store import (
        store_png,
    )

    data_dir = Path(node.config.data_dir)
    assert os.environ["AIRUNNER_BASE_PATH"] == str(data_dir)
    monkeypatch.setattr(
        settings_mod, "AIRUNNER_BASE_PATH", str(data_dir))
    monkeypatch.setattr(
        generated_image_routes, "_IMAGES_BASE",
        data_dir / "art" / "other" / "images")
    date, name = store_png(_account_id(client, owner), 7, _PNG)
    assert name.startswith("chat_7_") and name.endswith(".png")
    url = f"/api/v1/uwuchat/images/{date}/{name}"
    got = client.get(url, headers=_bearer(owner))
    assert got.status_code == 200, got.text
    assert got.headers["content-type"].startswith("image/png")
    assert got.content == _PNG
    assert client.get(url).status_code == 401
    other = _register(client, "wave14-other@example.local")
    theirs = client.get(url, headers=_bearer(other))
    assert theirs.status_code == 404


def test_code_mode_positive_after_superuser_seed(
    client: TestClient, owner: dict,
) -> None:
    """F21: seeding is_superuser turns the clean 403 into 200s."""
    from extensions.auth.server.models import Account

    created = _rpc_one(
        client, owner, "POST", "/api/v1/llm/conversations", {})
    assert created["status"] == 200, created
    path = ("/api/v1/uwuchat/code-mode/"
            f"{created['body']['conversation_id']}")
    denied = _rpc_one(client, owner, "GET", path, {})
    assert denied["status"] == 403, denied
    account_id = _account_id(client, owner)
    assert Account.objects.update(account_id, is_superuser=True)
    assert Account.objects.get(account_id).is_superuser is True
    before = _rpc_one(client, owner, "GET", path, {})
    assert before["body"] == {"enabled": False, "mode": "code"}
    put = _rpc_one(client, owner, "PUT", path,
                   {"enabled": True, "mode": "architect"})
    assert put["body"] == {"enabled": True, "mode": "architect"}
    after = _rpc_one(client, owner, "GET", path, {})
    assert after["body"] == {"enabled": True, "mode": "architect"}
