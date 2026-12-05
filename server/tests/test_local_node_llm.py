"""Local Node LLM failure surfaces (W13 census F03/F05).

One module-scoped node boots fresh (boot-test style) with no
local LLM backend answering. The chat stream and character
generators must fail clean — typed frames/statuses, bounded
waits — in the client's own call spellings.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from projects.uwuchat.local_node.boot import LocalNode
from projects.uwuchat.local_node.config import resolve_config

_EMAIL = "llm-node@example.local"
_PASSWORD = "correct horse battery staple 42!"


@pytest.fixture(scope="module")
def node(tmp_path_factory: pytest.TempPathFactory) -> Iterator:
    """Boot one Local Node on fresh data for the module."""
    config = resolve_config(
        data_dir=tmp_path_factory.mktemp("llm-node-data"),
        environ={},
    )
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
    """Register the node owner once; return its tokens."""
    resp = client.post("/api/v1/auth/register", json={
        "email": _EMAIL, "password": _PASSWORD, "tos_agreed": True,
        "age_confirmed": True, "entertainment_confirmed": True})
    assert resp.status_code == 201, resp.text
    return resp.json()


def _rpc(client: TestClient, owner: dict,
         calls: list[tuple[str, str, dict]]) -> list[dict]:
    """Run RPC calls over one events socket; return replies."""
    replies: list[dict] = []
    url = f"/api/v1/events?token={owner['access_token']}"
    with client.websocket_connect(url) as sock:
        assert sock.receive_json()["type"] == "bootstrap"
        for seq, (method, path, body) in enumerate(calls):
            sock.send_json({"type": "rpc", "id": f"n{seq}",
                            "method": method, "path": path,
                            "body": body})
            frame = sock.receive_json()
            while frame.get("id") != f"n{seq}":
                frame = sock.receive_json()
            replies.append(frame)
    return replies


@pytest.fixture(scope="module")
def bot(client: TestClient, owner: dict) -> int:
    """Create one chatbot through the F08 resource API."""
    (reply,) = _rpc(client, owner, [(
        "POST", "/api/v1/settings/resources/Chatbot",
        {"values": {"name": "llm-node-bot",
                    "botname": "LLM Node Probe"}})])
    assert reply["status"] == 200, reply
    return int(reply["body"]["record"]["id"])


def test_llm_stream_node_error_frame(
    client: TestClient, owner: dict, bot: int,
) -> None:
    """F03: no local backend answers a typed error, bounded."""
    url = f"/api/v1/llm/stream?token={owner['access_token']}"
    start = time.monotonic()
    frame: dict = {}
    with client.websocket_connect(url) as sock:
        sock.send_json({
            "type": "chat",
            "messages": [{"role": "user", "content": "node ping"}],
            "chatbot_id": bot,
        })
        for _ in range(4):
            frame = sock.receive_json()
            if frame.get("type") == "error":
                break
    assert time.monotonic() - start < 35.0
    assert frame.get("type") == "error"
    assert frame.get("done") is True
    assert frame.get("content")


def test_generate_node_typed_errors(
    client: TestClient, owner: dict,
) -> None:
    """F05: generators answer typed 503; random ack stays fast."""
    calls = [
        ("POST", "/api/v1/llm/generate-character",
         {"species": "human", "gender": "female", "vibe": "calm",
          "quirk": "collects maps", "affinity": "tea",
          "age_era": "modern"}),
        ("POST", "/api/v1/llm/generate-uwu-identity",
         {"gender": "female", "personality_type": "gentle"}),
        ("POST", "/api/v1/llm/create-random-chatbot", {}),
    ]
    start = time.monotonic()
    replies = _rpc(client, owner, calls)
    assert time.monotonic() - start < 35.0
    assert replies[0]["status"] == 503, replies[0]
    assert replies[0]["body"] == {"error": "LLM runtime unavailable"}
    assert replies[1]["status"] == 503, replies[1]
    assert replies[1]["body"] == {"error": "LLM runtime unavailable"}
    assert replies[2]["status"] == 200, replies[2]
    assert replies[2]["body"]["creation_status"] == "generating"
