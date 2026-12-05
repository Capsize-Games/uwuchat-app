"""Model save checks: key kept, dead Ollama not saved."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from extensions.auth.server.dependencies import require_auth
from projects.uwuchat.local_node import model_routes
from projects.uwuchat.local_node.config import resolve_config
from projects.uwuchat.local_node.model_settings import (
    load_settings,
)

_SECRET = "[REDACTED]"
_BASE = "/api/v1/uwuchat/local-model"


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


def _client(tmp_path: Path) -> TestClient:
    """Build a small app with the real model router mounted."""
    app = FastAPI()
    app.include_router(model_routes.router, prefix=_BASE)
    app.dependency_overrides[require_auth] = lambda: 1
    app.state.local_node_config = resolve_config(
        data_dir=tmp_path, environ={}
    )
    return TestClient(app)


def _save_openrouter(client: TestClient) -> None:
    """Save the online choice with the test key."""
    resp = client.put(_BASE, json={
        "provider": "openrouter", "model": "m",
        "base_url": "", "api_key": _SECRET,
    })
    assert resp.status_code == 200, resp.text


def test_switching_provider_keeps_saved_key(
    tmp_path: Path, tags_url: str
) -> None:
    """Switching choice without a key keeps the saved key."""
    client = _client(tmp_path)
    _save_openrouter(client)
    switched = client.put(_BASE, json={
        "provider": "ollama", "model": "m-a",
        "base_url": tags_url,
    })
    assert switched.status_code == 200, switched.text
    assert switched.json()["has_api_key"] is True
    assert load_settings(tmp_path).api_key == _SECRET
    off = client.put(_BASE, json={
        "provider": "none", "model": "", "base_url": "",
    })
    assert off.status_code == 200, off.text
    assert load_settings(tmp_path).api_key == _SECRET


def test_blank_key_on_successful_save_keeps_saved_key(
    tmp_path: Path, tags_url: str
) -> None:
    """An empty-string key means keep, never delete, the key."""
    client = _client(tmp_path)
    _save_openrouter(client)
    blanked = client.put(_BASE, json={
        "provider": "ollama", "model": "m-a",
        "base_url": tags_url, "api_key": "",
    })
    assert blanked.status_code == 200, blanked.text
    assert blanked.json()["has_api_key"] is True
    assert load_settings(tmp_path).api_key == _SECRET


def test_dead_ollama_address_is_not_saved(tmp_path: Path) -> None:
    """A dead Ollama address fails and keeps prior settings."""
    client = _client(tmp_path)
    _save_openrouter(client)
    before = load_settings(tmp_path)
    resp = client.put(_BASE, json={
        "provider": "ollama", "model": "m-a",
        "base_url": "http://127.0.0.1:1",
    })
    assert resp.status_code == 400, resp.text
    detail = resp.json()["detail"]
    assert detail["code"] == "ollama_unreachable"
    assert "Could not reach Ollama at that address" in (
        detail["message"]
    )
    assert load_settings(tmp_path) == before


def test_live_ollama_save_picks_first_model(
    tmp_path: Path, tags_url: str
) -> None:
    """A live Ollama save with no model picks its first one."""
    resp = _client(tmp_path).put(_BASE, json={
        "provider": "ollama", "model": "",
        "base_url": tags_url,
    })
    assert resp.status_code == 200, resp.text
    assert resp.json()["model"] == "m-a"
    assert resp.json()["configured"] is True
