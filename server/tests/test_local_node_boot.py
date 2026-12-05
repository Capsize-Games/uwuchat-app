"""Local Node boot proofs against the real application.

One module-scoped node boots on a fresh SQLite data directory
through the production ``LocalNode.build_app`` path and is
exercised over the wire exactly as the browser client speaks:
HTTP health and auth (D1 F01/F13), the events WebSocket with
its bootstrap push and WS-RPC dispatch (D1 T1/F02), one
SQLite-backed HTTP family (F16 quota), same-origin statics,
the offline master gate, and the in-process job runner
executing a real queued job inside the booted lifespan.
"""

from __future__ import annotations

import stat
import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from starlette.testclient import WebSocketTestSession

from projects.uwuchat.local_node.boot import LocalNode
from projects.uwuchat.local_node.config import resolve_config

_INDEX_MARKER = "LOCAL_NODE_TEST_INDEX"
_EMAIL = "owner@example.local"
_PASSWORD = "correct horse battery staple 42!"
_JOB_NAME = "tests.local_node_boot.record"


def _write_static_index(static_dir: Path) -> None:
    """Write a marker index.html into *static_dir*."""
    static_dir.mkdir(parents=True, exist_ok=True)
    (static_dir / "index.html").write_text(
        f"<html><body>{_INDEX_MARKER}</body></html>",
        encoding="utf-8",
    )


@pytest.fixture(scope="module")
def node(tmp_path_factory: pytest.TempPathFactory) -> Iterator:
    """Boot one Local Node on fresh data; restore env after."""
    data_dir = tmp_path_factory.mktemp("local-node-data")
    static_dir = tmp_path_factory.mktemp("local-node-static")
    _write_static_index(static_dir)
    config = resolve_config(
        data_dir=data_dir, static_dir=static_dir, environ={}
    )
    booted = LocalNode(config)
    booted.build_app()
    yield SimpleNamespace(node=booted, app=booted.app, config=config)
    booted.close()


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


def test_local_model_routes_reachable_in_real_boot(
    client: TestClient, owner: dict
) -> None:
    """Model settings API answers on the production boot path.

    Regression: the engine factory ends with a catch-all root
    mount, so routers appended after it were unreachable (404
    in a real boot) while standalone-mounted unit tests passed.
    """
    base = "/api/v1/uwuchat/local-model"
    assert client.get(base).status_code in {401, 403}
    response = client.get(base, headers=_bearer(owner))
    assert response.status_code == 200, response.text
    assert response.json()["provider"] == "none"


def test_health_over_http(client: TestClient) -> None:
    """F01: bare and versioned health answer 200 on SQLite."""
    for path in ("/health", "/api/v1/health"):
        response = client.get(path)
        assert response.status_code == 200, path
        assert response.json()["status"] == "healthy"


def test_static_index_served_same_origin(
    client: TestClient,
) -> None:
    """The built client index is served at the node origin."""
    for path in ("/", "/index.html"):
        response = client.get(path)
        assert response.status_code == 200, path
        assert "text/html" in response.headers["content-type"]
        assert _INDEX_MARKER in response.text


def test_unknown_api_path_is_json_404(
    client: TestClient, owner: dict
) -> None:
    """Statics must not mask unknown /api paths as index.html."""
    response = client.get(
        "/api/v1/nope-local-node", headers=_bearer(owner)
    )
    assert response.status_code == 404
    assert "application/json" in response.headers["content-type"]
    assert _INDEX_MARKER not in response.text



def test_auth_round_trip_single_tenant(
    client: TestClient, owner: dict
) -> None:
    """F13: register -> me -> login -> me, all on SQLite."""
    me = client.get("/api/v1/auth/me", headers=_bearer(owner))
    assert me.status_code == 200, me.text
    assert me.json()["email"] == _EMAIL
    login = client.post(
        "/api/v1/auth/login",
        json={"email": _EMAIL, "password": _PASSWORD},
    )
    assert login.status_code == 200, login.text
    again = client.get(
        "/api/v1/auth/me", headers=_bearer(login.json())
    )
    assert again.status_code == 200, again.text
    assert again.json()["id"] == me.json()["id"]


def _assert_bootstrap(socket: WebSocketTestSession) -> None:
    """Assert the first socket frame is a complete bootstrap."""
    first = socket.receive_json()
    assert first["type"] == "bootstrap"
    for field in (
        "application_settings",
        "language_settings",
        "chatbots",
        "project_setting",
    ):
        assert field in first["body"], field


def _assert_rpc_health(socket: WebSocketTestSession) -> None:
    """Assert one WS-RPC health request answers 200 healthy."""
    socket.send_json(
        {
            "type": "rpc",
            "id": "health-1",
            "method": "GET",
            "path": "/api/v1/health",
            "body": {},
        }
    )
    reply = socket.receive_json()
    assert reply["status"] == 200
    assert reply["body"]["status"] == "healthy"


def test_ws_bootstrap_and_rpc_health(
    client: TestClient, owner: dict
) -> None:
    """T1/F02: bootstrap fields arrive; WS-RPC health answers."""
    url = f"/api/v1/events?token={owner['access_token']}"
    with client.websocket_connect(url) as socket:
        _assert_bootstrap(socket)
        _assert_rpc_health(socket)


def test_quota_family_absent_on_local_node(
    client: TestClient, owner: dict
) -> None:
    """F16: the hosted quota endpoint is not served by a Local Node."""
    response = client.get(
        "/api/v1/usage/quota", headers=_bearer(owner)
    )
    assert response.status_code == 404, response.text


def test_offline_gate_observable_in_booted_process() -> None:
    """The master gate reads on and a gated flag reads off."""
    from airunner_engine.conf.env_flags import (
        flag_enabled,
        is_offline_mode,
    )
    from airunner_engine.tasks.dispatch import inprocess_enabled

    assert is_offline_mode() is True
    assert flag_enabled("AIRUNNER_GEOIP_ENABLED", True) is False
    assert flag_enabled("AIRUNNER_CATALOG_SYNC_ENABLED", True) is False
    assert inprocess_enabled() is True


def _wait_for(calls: list, seconds: float = 10.0) -> None:
    """Poll until the job handler ran (bounded)."""
    deadline = time.time() + seconds
    while time.time() < deadline and not calls:
        time.sleep(0.05)


def test_job_runner_runs_queued_job(
    client: TestClient, node: SimpleNamespace
) -> None:
    """The lifespan's in-process runner drains a real job."""
    from airunner_engine.tasks import dispatch, job_runner

    runner = getattr(node.app.state, "job_runner", None)
    assert runner is not None and runner.is_running()
    calls: list = []
    job_runner.register_handler(_JOB_NAME, lambda: calls.append(1))
    job_id = dispatch.send_task(_JOB_NAME)
    _wait_for(calls)
    assert calls == [1]
    row = dispatch.read_job(job_id)
    assert row is not None and row["status"] == "complete"


def test_database_file_is_owner_only(
    node: SimpleNamespace,
) -> None:
    """The node's SQLite file lands in the data dir at 0600."""
    db_path = node.config.db_path
    assert db_path.is_file()
    assert stat.S_IMODE(db_path.stat().st_mode) == 0o600
