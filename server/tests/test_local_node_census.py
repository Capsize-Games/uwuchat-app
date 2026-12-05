"""Local Node W13 census regressions (D1 families, SQLite).

One module-scoped node boots fresh (boot-test style); every
WORKS / HOSTED-DISABLED-CLEAN family is called with the
browser client's own spellings (WS-RPC or Bearer HTTP).
"""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from projects.uwuchat.local_node.boot import LocalNode
from projects.uwuchat.local_node.config import resolve_config

_INDEX = "W13_CENSUS_INDEX"
_EMAIL = "census@example.local"
_PASSWORD = "correct horse battery staple 42!"
_PNG = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8"
    "Xw8AAwMCAO+ip1sAAAAASUVORK5CYII="
)


@pytest.fixture(scope="module")
def node(tmp_path_factory: pytest.TempPathFactory) -> Iterator:
    """Boot one Local Node on fresh data for the module."""
    static_dir = tmp_path_factory.mktemp("census-static")
    (static_dir / "index.html").write_text(
        f"<html><body>{_INDEX}</body></html>", encoding="utf-8")
    config = resolve_config(
        data_dir=tmp_path_factory.mktemp("census-data"),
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


@pytest.fixture(scope="module")
def owner(client: TestClient) -> dict:
    """Register the census owner once; return its tokens."""
    resp = client.post("/api/v1/auth/register", json={
        "email": _EMAIL, "password": _PASSWORD, "tos_agreed": True,
        "age_confirmed": True, "entertainment_confirmed": True})
    assert resp.status_code == 201, resp.text
    return resp.json()


def _bearer(owner: dict) -> dict[str, str]:
    """Return the owner's Authorization header."""
    return {"Authorization": f"Bearer {owner['access_token']}"}


def _rpc(client: TestClient, owner: dict,
         calls: list[tuple[str, str, dict]]) -> list[dict]:
    """Run RPC calls over one events socket; return replies."""
    replies: list[dict] = []
    url = f"/api/v1/events?token={owner['access_token']}"
    with client.websocket_connect(url) as sock:
        assert sock.receive_json()["type"] == "bootstrap"
        for seq, (method, path, body) in enumerate(calls):
            sock.send_json({"type": "rpc", "id": f"c{seq}",
                            "method": method, "path": path,
                            "body": body})
            frame = sock.receive_json()
            while frame.get("id") != f"c{seq}":
                frame = sock.receive_json()
            replies.append(frame)
    return replies


@pytest.fixture(scope="module")
def bot(client: TestClient, owner: dict) -> int:
    """Create one chatbot through the F08 resource API."""
    (reply,) = _rpc(client, owner, [(
        "POST", "/api/v1/settings/resources/Chatbot",
        {"values": {"name": "w13-census-bot",
                    "botname": "Census Probe"}})])
    assert reply["status"] == 200, reply
    return int(reply["body"]["record"]["id"])


def test_schema_includes_lazy_models(node: SimpleNamespace) -> None:
    """Lazily imported models still get SQLite tables."""
    tables = set(sa.inspect(node.node.engine).get_table_names())
    assert {"push_subscriptions", "posts"} <= tables


def test_spa_fallback_and_api_404(client: TestClient, owner: dict) -> None:
    """Client routes serve the shell; /api misses stay JSON."""
    page = client.get("/register")
    assert page.status_code == 200 and _INDEX in page.text
    miss = client.get("/api/v1/nope-census",
                      headers=_bearer(owner))
    assert miss.status_code == 404
    assert "application/json" in miss.headers["content-type"]


def test_core_rpc_families(client: TestClient,
                           owner: dict, bot: int) -> None:
    """F04/F06/F07/F08/F18/F22/F31/F34 answer 200 over RPC."""
    calls = [
        ("GET", "/api/v1/daemon/hardware", {}),
        ("GET", "/api/v1/llm/models", {}),
        ("GET", "/api/v1/llm/settings-presets", {}),
        ("GET", "/api/v1/art/bootstrap", {}),
        ("GET", ("/api/v1/settings/resources/User/singleton"
                 "?create_if_missing=true"), {}),
        ("POST", "/api/v1/llm/conversations", {}),
        ("GET", "/api/v1/llm/conversations?limit=50", {}),
        ("GET", f"/api/v1/llm/thread?chatbot_id={bot}", {}),
        ("GET", f"/api/v1/chatbots/{bot}/status", {}),
        ("GET", "/api/v1/uwuchat/headlesscode/projects", {}),
        ("GET", "/api/v1/email/status/1", {}),
        ("GET", "/api/v1/knowledge-base/documents", {}),
        ("POST", "/api/v1/knowledge-base/documents/index-all",
         {"force": False}),
    ]
    replies = _rpc(client, owner, calls)
    for (_, path, _), reply in zip(calls, replies, strict=True):
        assert reply["status"] == 200, (path, reply)


def test_productivity_and_greeting_rpc(
    client: TestClient, owner: dict, bot: int) -> None:
    """F20 panels and the F05 greeting answer over RPC."""
    calls = [
        ("GET", ("/api/v1/uwuchat/calendar?from_date=2026-11-01"
                 "&to_date=2026-11-30"), {}),
        ("GET", "/api/v1/uwuchat/journal?limit=30&offset=0", {}),
        ("GET", "/api/v1/uwuchat/productivity", {}),
        ("POST", "/api/v1/llm/uwu-greeting",
         {"chatbot_id": bot, "greeting": "census greeting"}),
        ("POST", "/api/v1/user/profile-image",
         {"type": "avatar", "image": _PNG}),
    ]
    replies = _rpc(client, owner, calls)
    assert [r["status"] for r in replies] == [200] * 5
    assert replies[0]["body"] == {"events": []}
    assert replies[1]["body"] == {"entries": [], "total": 0}
    assert replies[2]["body"] == {"goals": [], "tasks": []}
    assert replies[4]["body"]["avatar_image"] == _PNG


def test_privacy_push_and_offline_gates(
    client: TestClient, owner: dict) -> None:
    """F09 round-trips; F12 stores; F11 refuses egress."""
    calls = [
        ("GET", "/api/v1/settings/privacy", {}),
        ("PUT", "/api/v1/settings/privacy",
         {"services": {"openmeteo": True, "bogus": True}}),
        ("POST", "/api/v1/push/subscribe",
         {"endpoint": "https://example.invalid/p/census",
          "keys": {"p256dh": "k", "auth": "a"},
          "account_id": 1}),
        ("POST", "/api/v1/geocode/city",
         {"city": "Denver", "country": "US"}),
        ("GET", "/api/v1/uwuchat/code-mode/1", {}),
    ]
    replies = _rpc(client, owner, calls)
    services = replies[0]["body"]["services"]
    assert {"huggingface", "openmeteo", "openrouter"} <= set(
        services)
    assert all(v is False for v in services.values())
    assert replies[1]["status"] == 200
    from airunner_engine.config.local_settings_store import get_bool_setting
    assert get_bool_setting("privacy/allow_openmeteo") is True
    assert replies[2]["body"] == {"subscribed": True}
    assert replies[3]["status"] == 503
    assert replies[3]["body"] == {
        "error": "Geocoding unavailable offline"}
    assert replies[4]["status"] == 403


def test_http_families(client: TestClient, owner: dict, bot: int) -> None:
    """F14/F17 disabled shapes; F19/F25 over HTTP."""
    hdr = _bearer(owner)
    config = client.get("/api/v1/auth/capsize/config")
    assert config.status_code == 404
    login = client.post("/api/v1/auth/capsize/login",
                        json={"access_token": "invalid"})
    # No capsize route is served locally; the path is middleware-public
    # but unserved, so it falls through to the static-file layer, which
    # answers 404 for GET (missing file) and 405 for POST (method
    # rejected before lookup). Either way no auth endpoint exists here.
    assert login.status_code == 405
    caps = client.get("/api/v1/auth/oauth/capabilities",
                      headers=hdr)
    assert caps.status_code == 200
    assert set(caps.json()) == {"google", "twitch"}
    chars = client.get("/api/v1/uwuchat/portable/characters",
                       headers=hdr)
    assert chars.status_code == 200
    pid = chars.json()["characters"][0]["portable_id"]
    bundle = client.get(
        f"/api/v1/uwuchat/portable/characters/{pid}/bundle",
        headers=hdr)
    assert bundle.status_code == 200
    assert bundle.json()["format"] == "uwuchat.character"
    img = client.get(
        "/api/v1/uwuchat/images/20261101/"
        "chat_00000000-0000-0000-0000-000000000000.png",
        headers=hdr)
    assert img.status_code == 404


def test_recovery_key_full_flow(client: TestClient) -> None:
    """F15: create key, reset with it, log in anew."""
    reg = client.post("/api/v1/auth/register", json={
        "email": "census-recovery@example.local",
        "password": _PASSWORD, "tos_agreed": True,
        "age_confirmed": True, "entertainment_confirmed": True})
    assert reg.status_code == 201, reg.text
    hdr = _bearer(reg.json())
    made = client.post("/api/v1/auth/recovery-key", headers=hdr,
                       json={"current_password": _PASSWORD})
    assert made.status_code == 201, made.text
    reset = client.post(
        "/api/v1/auth/password-reset/recovery", json={
            "email": "census-recovery@example.local",
            "recovery_key": made.json()["recovery_key"],
            "new_password": "fresh census password 99!"})
    assert reset.status_code == 200, reset.text
    relogin = client.post("/api/v1/auth/login", json={
        "email": "census-recovery@example.local",
        "password": "fresh census password 99!"})
    assert relogin.status_code == 200, relogin.text


def test_tts_socket_typed_error(client: TestClient, owner: dict) -> None:
    """F37: TTS accepts with a token and errors in-band."""
    url = f"/api/v1/tts/ws?token={owner['access_token']}"
    with client.websocket_connect(url) as sock:
        sock.send_json({"type": "synthesize",
                        "text": "census", "speed": 1.0})
        frame = sock.receive_json()
    assert frame["type"] == "error"
    assert frame["message"]
