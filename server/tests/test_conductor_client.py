"""Unit tests for the Conductor pipeline HTTP client.

Covers the submit payload contract (repo_path, source "uwuchat",
title, board_card_id, idempotency_key-as-change-id), the status
read, and the CONDUCTOR_URL resolution. No database.
"""

from __future__ import annotations

import json

import httpx
import pytest

import projects.uwuchat.server.conductor_client as cc


class _FakeConductor:
    """MockTransport-backed fake recording the last request."""

    def __init__(self) -> None:
        self.method = ""
        self.url = ""
        self.body: str | None = None

    def handler(self, request: httpx.Request) -> httpx.Response:
        """Serve the fake Conductor routes and record the request."""
        self.method = request.method
        self.url = str(request.url)
        self.body = (
            request.content.decode("utf-8")
            if request.content else None
        )
        if request.method == "POST":
            return httpx.Response(201, json={
                "change_id": "test-idempotency-key",
                "state": "QUEUED",
            })
        return httpx.Response(200, json={
            "change_id": "test-idempotency-key",
            "state": "VERIFY_LOCAL",
        })


@pytest.fixture()
def fake_conductor(
    monkeypatch: pytest.MonkeyPatch,
) -> _FakeConductor:
    """Point the client's httpx.AsyncClient at a fake Conductor."""
    fake = _FakeConductor()
    monkeypatch.setenv("CONDUCTOR_URL", "http://127.0.0.1:8190")
    real_client = httpx.AsyncClient

    def _client(*args: object, **kwargs: object) -> httpx.AsyncClient:
        return real_client(
            *args,
            transport=httpx.MockTransport(fake.handler),
            **kwargs,
        )

    monkeypatch.setattr(httpx, "AsyncClient", _client)
    return fake


def test_build_submit_payload_shape() -> None:
    """The payload matches Conductor's SubmitBody contract."""
    payload = cc.build_submit_payload(
        "/srv/acme", "Fix the thing", "card-1", "test-idempotency-key",
    )
    assert payload == {
        "repo_path": "/srv/acme",
        "source": "uwuchat",
        "title": "Fix the thing",
        "idempotency_key": "test-idempotency-key",
        "board_card_id": "card-1",
    }


def test_build_submit_payload_omits_absent_card() -> None:
    """No board card linked -> the field is omitted entirely."""
    payload = cc.build_submit_payload(
        "/srv/acme", "Fix the thing", None, "test-idempotency-key",
    )
    assert "board_card_id" not in payload


def test_conductor_url_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without CONDUCTOR_URL the client targets 127.0.0.1:8190."""
    monkeypatch.delenv("CONDUCTOR_URL", raising=False)
    assert cc.conductor_url() == "http://127.0.0.1:8190"


@pytest.mark.asyncio
async def test_submit_changeset_posts_payload(
    fake_conductor: _FakeConductor,
) -> None:
    """Submit POSTs the exact contract body and returns the change."""
    result = await cc.submit_changeset(
        "/srv/acme", "Fix the thing", "card-1", "test-idempotency-key",
    )
    assert fake_conductor.method == "POST"
    assert fake_conductor.url == "http://127.0.0.1:8190/changesets"
    assert json.loads(fake_conductor.body or "{}") == {
        "repo_path": "/srv/acme",
        "source": "uwuchat",
        "title": "Fix the thing",
        "idempotency_key": "test-idempotency-key",
        "board_card_id": "card-1",
    }
    assert result["change_id"] == "test-idempotency-key"


@pytest.mark.asyncio
async def test_get_changeset_reads_state(
    fake_conductor: _FakeConductor,
) -> None:
    """Status reads GET /changesets/{id}."""
    result = await cc.get_changeset("test-idempotency-key")
    assert fake_conductor.method == "GET"
    assert fake_conductor.url == (
        "http://127.0.0.1:8190/changesets/test-idempotency-key"
    )
    assert result["state"] == "VERIFY_LOCAL"
