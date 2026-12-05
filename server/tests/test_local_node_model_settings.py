"""Local Node AI model settings: save, gate, probe, privacy.

Lightweight by design: a small FastAPI app mounts the real
router with the auth dependency overridden, and a throwaway
HTTP server speaks Ollama's ``/api/tags`` shape on loopback.
A "restart" here is a fresh load/app over the same data dir,
which is exactly what a rebooted node does at boot.
"""

from __future__ import annotations

import json
import stat
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import Response

from extensions.auth.server.dependencies import require_auth
from projects.uwuchat.local_node import model_routes
from projects.uwuchat.local_node.config import resolve_config
from projects.uwuchat.local_node.llm_backend import (
    resolve_llm_backend,
)
from projects.uwuchat.local_node.model_settings import (
    ModelSettings,
    load_settings,
    save_settings,
    settings_path,
)

_SECRET = "sk-or-test-secret-123"


class _TagsHandler(BaseHTTPRequestHandler):
    """Serve one Ollama-shaped /api/tags reply."""

    def do_GET(self) -> None:
        """Answer /api/tags with two model names."""
        body = json.dumps(
            {"models": [{"name": "m-a"}, {"name": "m-b"}]}
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        """Stay quiet during the test run."""


@pytest.fixture()
def tags_url() -> Iterator[str]:
    """Run the tags stub on an ephemeral loopback port."""
    server = HTTPServer(("127.0.0.1", 0), _TagsHandler)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        thread.join(timeout=5)


def _make_client(tmp_path: Path, local: bool = True) -> TestClient:
    """Build a small app with the real model router mounted."""
    app = FastAPI()
    app.include_router(
        model_routes.router, prefix="/api/v1/uwuchat/local-model"
    )
    app.dependency_overrides[require_auth] = lambda: 1
    if local:
        app.state.local_node_config = resolve_config(
            data_dir=tmp_path, environ={}
        )
    return TestClient(app)


@pytest.fixture(autouse=True)
def _offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Engage the offline gate and clear model env values."""
    monkeypatch.setenv("AIRUNNER_OFFLINE_MODE", "1")
    for name in (
        "UWUCHAT_LOCAL_NODE_LLM_BASE_URL",
        "UWUCHAT_LOCAL_NODE_OPENROUTER_API_KEY",
        "UWUCHAT_LOCAL_NODE_OLLAMA_BASE_URL",
    ):
        monkeypatch.delenv(name, raising=False)


def test_settings_survive_reload_and_stay_owner_only(
    tmp_path: Path,
) -> None:
    """Saved choice reloads from disk with mode 0600."""
    saved = ModelSettings(
        provider="openrouter", model="m", api_key=_SECRET
    )
    save_settings(tmp_path, saved)
    assert load_settings(tmp_path) == saved
    mode = stat.S_IMODE(settings_path(tmp_path).stat().st_mode)
    assert mode == 0o600


def test_env_choice_overrides_saved_choice() -> None:
    """An env chat-model choice wins over the saved one."""
    saved = ModelSettings(
        provider="openrouter", model="saved", api_key="sk-saved"
    )
    env = {"UWUCHAT_LOCAL_NODE_LLM_BASE_URL": "http://127.0.0.1:9/v1"}
    picked = resolve_llm_backend(env, saved)
    assert picked is not None and picked.provider == "openai"
    from_saved = resolve_llm_backend({}, saved)
    assert from_saved is not None
    assert from_saved.provider == "openrouter"
    assert from_saved.model == "saved"


def test_saved_key_is_never_sent_back(tmp_path: Path) -> None:
    """GET/PUT replies carry has_api_key, never the key text."""
    client = _make_client(tmp_path)
    put = client.put(
        "/api/v1/uwuchat/local-model",
        json={
            "provider": "openrouter",
            "model": "m",
            "base_url": "",
            "api_key": _SECRET,
        },
    )
    assert put.status_code == 200, put.text
    got = client.get("/api/v1/uwuchat/local-model")
    assert got.status_code == 200, got.text
    for reply in (put, got):
        assert _SECRET not in reply.text
        assert reply.json()["has_api_key"] is True
        assert reply.json()["configured"] is True
    assert load_settings(tmp_path).api_key == _SECRET


def test_public_address_without_key_is_rejected(
    tmp_path: Path,
) -> None:
    """A public Ollama address with no key fails the gate."""
    client = _make_client(tmp_path)
    resp = client.put(
        "/api/v1/uwuchat/local-model",
        json={
            "provider": "ollama",
            "model": "m",
            "base_url": "https://example.com:11434",
            "api_key": "",
        },
    )
    assert resp.status_code == 400, resp.text
    assert resp.json()["detail"]["code"] == "address_needs_key"


def test_routes_are_404_without_the_local_gate(
    tmp_path: Path,
) -> None:
    """A hosted-style app (no node config) has no settings."""
    client = _make_client(tmp_path, local=False)
    assert client.get("/api/v1/uwuchat/local-model").status_code == 404


def _probe(client: TestClient, base_url: str) -> Response:
    """Post one probe request and return the reply."""
    return client.post(
        "/api/v1/uwuchat/local-model/probe-ollama",
        json={"base_url": base_url},
    )


def test_probe_lists_models_and_rejects_public(
    tmp_path: Path, tags_url: str
) -> None:
    """Probe lists local models; public addresses are refused."""
    client = _make_client(tmp_path)
    ok = _probe(client, tags_url)
    assert ok.status_code == 200, ok.text
    assert ok.json() == {
        "ok": True, "code": "", "models": ["m-a", "m-b"]
    }
    public = _probe(client, "https://example.com:11434")
    assert public.status_code == 400, public.text
    assert public.json()["detail"]["code"] == "address_not_local"


def test_probe_reports_no_reply_for_missing_ollama(
    tmp_path: Path,
) -> None:
    """Nothing answering locally is a typed no_reply result."""
    missing = _probe(_make_client(tmp_path), "http://127.0.0.1:1")
    assert missing.json() == {
        "ok": False, "code": "no_reply", "models": []
    }


def _fake_ws(tmp_path: Path) -> object:
    """Build a fake socket whose app looks like a local node."""
    from types import SimpleNamespace

    state = SimpleNamespace(
        local_node_config=resolve_config(
            data_dir=tmp_path, environ={}
        ),
        runtime_registry=None,
        local_node_llm=None,
    )
    return SimpleNamespace(app=SimpleNamespace(state=state))


def test_rpc_mirror_saves_without_echoing_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The WS-RPC mirror saves the choice, key never returned."""
    import asyncio

    from airunner_engine.api import ws_tenant

    monkeypatch.setattr(
        ws_tenant, "resolve_ws_tenant",
        lambda ws: (None, 1),
    )
    from projects.uwuchat.local_node import model_rpc

    reply = asyncio.run(model_rpc._rpc_put(
        {"provider": "openrouter", "model": "m",
         "base_url": "", "api_key": _SECRET},
        ws=_fake_ws(tmp_path),
    ))
    assert reply["status"] == 200, reply
    assert _SECRET not in json.dumps(reply)
    assert reply["body"]["has_api_key"] is True
    assert load_settings(tmp_path).api_key == _SECRET
