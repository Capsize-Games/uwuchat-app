"""Your-data HTTP proofs on one booted Local Node.

The node boots on fresh data and registers its owner. The
info route names the data folder, the backup route sends
the same archive ``create_backup`` writes for the command
line, and the restore route puts that archive back: an
account created after the backup is gone afterwards, and
the backed-up owner still signs in.
"""

from __future__ import annotations

import io
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from projects.uwuchat.local_node.boot import LocalNode
from projects.uwuchat.local_node.config import resolve_config

_EMAIL = "owner@example.local"
_SECOND = "second@example.local"
_PASSWORD = "correct horse battery staple 42!"
_BASE = "/api/v1/uwuchat/local-data"


@pytest.fixture(scope="module")
def node(tmp_path_factory: pytest.TempPathFactory) -> Iterator:
    """Boot one Local Node on fresh data; close it after."""
    data_dir = tmp_path_factory.mktemp("local-data")
    static_dir = tmp_path_factory.mktemp("local-data-static")
    (static_dir / "index.html").write_text(
        "<html><body>OP</body></html>", encoding="utf-8"
    )
    config = resolve_config(
        data_dir=data_dir, static_dir=static_dir, environ={}
    )
    booted = LocalNode(config)
    booted.build_app()
    yield SimpleNamespace(node=booted, config=config)
    booted.close()


@pytest.fixture(scope="module")
def client(node: SimpleNamespace) -> Iterator[TestClient]:
    """Yield a TestClient inside the booted app's lifespan."""
    with TestClient(node.node.app) as test_client:
        yield test_client


def _reset_limiter() -> None:
    """Clear the auth rate limiter between sign-up calls."""
    from extensions.auth.server.limiter import limiter

    limiter.reset()


def _register(
    client: TestClient, email: str
) -> dict[str, str]:
    """Register one account; return its auth header."""
    _reset_limiter()
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": _PASSWORD,
            "tos_agreed": True,
            "age_confirmed": True,
            "entertainment_confirmed": True,
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def owner(client: TestClient) -> dict[str, str]:
    """Register the node owner once for the module."""
    return _register(client, _EMAIL)


def _login(client: TestClient, email: str) -> int:
    """Return the status code for one sign-in attempt."""
    _reset_limiter()
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": _PASSWORD},
    )
    return resp.status_code


def test_info_needs_sign_in(client: TestClient) -> None:
    """The data folder is never shown to a signed-out caller."""
    assert client.get(f"{_BASE}/info").status_code == 401
    assert client.get(f"{_BASE}/backup").status_code == 401


def test_info_shows_data_folder(
    client: TestClient,
    owner: dict[str, str],
    node: SimpleNamespace,
) -> None:
    """Info names the folder this node was booted with."""
    resp = client.get(f"{_BASE}/info", headers=owner)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert Path(body["data_dir"]) == Path(node.config.data_dir)
    assert body["log_path"] is None


def _post_restore(
    client: TestClient,
    headers: dict[str, str],
    content: bytes,
) -> httpx.Response:
    """POST one backup file to the restore route."""
    files = {
        "upload": (
            "uwuchat-backup.tar",
            io.BytesIO(content),
            "application/x-tar",
        )
    }
    return client.post(
        f"{_BASE}/restore", headers=headers, files=files
    )


def test_backup_restore_round_trip(
    client: TestClient, owner: dict[str, str]
) -> None:
    """A backup taken over HTTP restores the owner account."""
    backup = client.get(f"{_BASE}/backup", headers=owner)
    assert backup.status_code == 200, backup.text
    assert len(backup.content) > 0
    _register(client, _SECOND)
    assert _login(client, _SECOND) == 200
    restored = _post_restore(client, owner, backup.content)
    assert restored.status_code == 200, restored.text
    assert restored.json()["restored"] is True
    assert _login(client, _EMAIL) == 200
    assert _login(client, _SECOND) != 200


def test_gate_hides_routes_when_not_local(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without a Local Node boot, the gate answers 404."""
    from fastapi import FastAPI, HTTPException, Request

    from projects.uwuchat.server.routes.local_data_routes import (
        _local_config,
    )

    monkeypatch.setenv("AIRUNNER_OFFLINE_MODE", "0")
    scope = {"type": "http", "method": "GET", "path": "/",
             "headers": [], "app": FastAPI()}
    with pytest.raises(HTTPException) as raised:
        _local_config(Request(scope))
    assert raised.value.status_code == 404


def test_updates_note_says_where_and_how_to_stop() -> None:
    """UPDATES.md names where, how to stop, and the folder."""
    from projects.uwuchat.local_node.packaging_content import (
        UPDATES_TEXT,
    )

    assert "disabled" in UPDATES_TEXT.lower()
    assert "same place you got this copy" in UPDATES_TEXT
    assert "hold Ctrl, and press C" in UPDATES_TEXT
    folder = UPDATES_TEXT.index("your UwUChat\n" + "data folder")
    raw = UPDATES_TEXT.index("~/.local/share/uwuchat/data")
    assert folder < raw


def test_footer_version_comes_from_the_client() -> None:
    """The footer version is the client file's, not the engine's."""
    import json

    client = Path(__file__).resolve().parents[2] / "client"
    package = json.loads(
        (client / "package.json").read_text(encoding="utf-8")
    )
    assert package["version"] == "0.1.0"
    hook = (client / "hooks" / "useAppVersion.ts").read_text(
        encoding="utf-8"
    )
    assert 'from "../package.json"' in hook
    assert "/api/v1/health" not in hook
    assert "AIRUNNER_VERSION" not in hook or "never" in hook


def test_restore_refuses_a_bad_file(
    client: TestClient, owner: dict[str, str]
) -> None:
    """A file that is not a backup changes nothing."""
    resp = _post_restore(
        client, owner, b"this is not a backup"
    )
    assert resp.status_code == 400, resp.text
    assert _login(client, _EMAIL) == 200
