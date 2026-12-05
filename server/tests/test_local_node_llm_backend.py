"""Local Node chat with a user-configured LLM backend.

One module-scoped node boots with
``UWUCHAT_LOCAL_NODE_LLM_BASE_URL`` pointing at a real stub
OpenAI-compatible HTTP server on loopback (JSON + SSE
shapes). F03 must stream frames end to end, F05 character
generation must answer, and F06 must list the configured
model — the positive counterpart of test_local_node_llm.py.
The OpenRouter BYOK path shares this protocol and is
proven against the same stub in test_direct_llm_client.py;
no real key exists here.
"""

from __future__ import annotations

import os
import time
from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from airunner_engine.tests.llm_stub_server import start_stub
from fastapi.testclient import TestClient

from projects.uwuchat.local_node.boot import LocalNode
from projects.uwuchat.local_node.config import resolve_config
from projects.uwuchat.local_node.llm_backend import (
    resolve_llm_backend,
)

_EMAIL = "llm-backend@example.local"
_PASSWORD = "correct horse battery staple 42!"
_MODEL = "stub-model"


@pytest.fixture(scope="module")
def stub() -> Iterator[SimpleNamespace]:
    """Run the stub LLM server on an ephemeral loopback port."""
    started = start_stub()
    yield started
    started.server.shutdown()


@pytest.fixture(scope="module")
def node(
    tmp_path_factory: pytest.TempPathFactory,
    stub: SimpleNamespace,
) -> Iterator:
    """Boot one Local Node wired to the stub backend."""
    env_keys = {
        "UWUCHAT_LOCAL_NODE_LLM_BASE_URL": stub.base_url,
        "UWUCHAT_LOCAL_NODE_LLM_MODEL": _MODEL,
    }
    previous = {k: os.environ.get(k) for k in env_keys}
    os.environ.update(env_keys)
    config = resolve_config(
        data_dir=tmp_path_factory.mktemp("llm-backend-data"),
        environ={},
    )
    booted = LocalNode(config)
    booted.build_app()
    try:
        yield SimpleNamespace(node=booted, app=booted.app)
    finally:
        booted.close()
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


@pytest.fixture(scope="module")
def client(node: SimpleNamespace) -> Iterator[TestClient]:
    """Yield a TestClient inside the booted app lifespan."""
    with TestClient(node.app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def owner(client: TestClient) -> dict:
    """Register the node owner once; return its tokens."""
    from extensions.auth.server.limiter import limiter

    limiter.reset()  # shared 5/min budget; tier-switching pattern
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
            sock.send_json({"type": "rpc", "id": f"b{seq}",
                            "method": method, "path": path,
                            "body": body})
            frame = sock.receive_json()
            while frame.get("id") != f"b{seq}":
                frame = sock.receive_json()
            replies.append(frame)
    return replies


@pytest.fixture(scope="module")
def bot(client: TestClient, owner: dict) -> int:
    """Create one chatbot through the F08 resource API."""
    (reply,) = _rpc(client, owner, [(
        "POST", "/api/v1/settings/resources/Chatbot",
        {"values": {"name": "llm-backend-bot",
                    "botname": "LLM Backend Probe"}})])
    assert reply["status"] == 200, reply
    return int(reply["body"]["record"]["id"])


def _stream_reply(
    client: TestClient, owner: dict, bot: int, prompt: str
) -> str:
    """Send one F03 chat message; return the joined chunks."""
    url = f"/api/v1/llm/stream?token={owner['access_token']}"
    text = ""
    with client.websocket_connect(url) as sock:
        sock.send_json({
            "type": "chat",
            "messages": [{"role": "user", "content": prompt}],
            "chatbot_id": bot,
        })
        for _ in range(12):
            frame = sock.receive_json()
            if frame.get("type") == "chunk":
                text += str(frame.get("content", ""))
            if frame.get("done"):
                break
    return text


def test_resolve_backend_precedence() -> None:
    """Resolution: base URL, then OpenRouter key, then Ollama."""
    assert resolve_llm_backend({}) is None
    local = resolve_llm_backend(
        {"UWUCHAT_LOCAL_NODE_LLM_BASE_URL": "http://127.0.0.1:9/v1"}
    )
    assert local is not None and local.provider == "openai"
    keyed = resolve_llm_backend(
        {"UWUCHAT_LOCAL_NODE_OPENROUTER_API_KEY": "sk-fake"}
    )
    assert keyed is not None and keyed.provider == "openrouter"
    assert keyed.api_key == "sk-fake"
    both = resolve_llm_backend(
        {
            "UWUCHAT_LOCAL_NODE_LLM_BASE_URL": "http://127.0.0.1:9/v1",
            "UWUCHAT_LOCAL_NODE_OPENROUTER_API_KEY": "sk-fake",
        }
    )
    assert both is not None and both.provider == "openai"


def test_node_stream_delivers_stub_frames(
    client: TestClient, owner: dict, bot: int,
) -> None:
    """F03: the booted node streams the stub reply as frames."""
    assert _stream_reply(client, owner, bot, "node ping") == (
        "stub reply"
    )


def test_node_stream_slow_first_token_within_bound(
    client: TestClient, owner: dict, bot: int,
    stub: SimpleNamespace,
) -> None:
    """A 1s first token survives the 30s Wave 14 bound."""
    stub.server.delay = 1.0
    try:
        start = time.monotonic()
        text = _stream_reply(client, owner, bot, "slow hi")
        elapsed = time.monotonic() - start
    finally:
        stub.server.delay = 0.0
    assert text == "stub reply"
    assert 1.0 <= elapsed < 30.0


def test_node_generate_character_answers(
    client: TestClient, owner: dict,
) -> None:
    """F05: character generation answers from the stub."""
    calls = [
        ("POST", "/api/v1/llm/generate-character",
         {"species": "human", "gender": "female", "vibe": "calm",
          "quirk": "collects maps", "affinity": "tea",
          "age_era": "modern"}),
        ("POST", "/api/v1/llm/generate-uwu-identity",
         {"gender": "female", "personality_type": "gentle"}),
    ]
    replies = _rpc(client, owner, calls)
    assert replies[0]["status"] == 200, replies[0]
    assert replies[0]["body"]["name"] == "Stubby"
    assert replies[1]["status"] == 200, replies[1]
    assert replies[1]["body"]["name"] == "Stubby"


def test_node_model_list_reflects_backend(
    client: TestClient, owner: dict,
) -> None:
    """F06: the model list shows the configured backend."""
    (reply,) = _rpc(
        client, owner, [("GET", "/api/v1/llm/models", {})]
    )
    assert reply["status"] == 200, reply
    body = reply["body"]
    assert body["models"][0]["model_id"] == _MODEL
    assert body["models"][0]["provider"] == "openai"
    assert body["default"] == _MODEL
