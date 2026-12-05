"""Local Node posture for random-chatbot completion pieces.

The creation event outbox keeps Redis on hosted and uses an
in-process queue under the inprocess task runner, and the
identity LLM call respects the offline master gate with a
typed, non-retryable failure instead of an egress attempt.
"""

from __future__ import annotations

import json

import pytest
from airunner_engine.conf import settings

from projects.uwuchat.server import uwu_creation_event_store as store
from projects.uwuchat.server.tasks.random_chatbot_identity import (
    IdentityGenerationUnavailable,
    invoke_identity_llm,
)


@pytest.fixture()
def gate(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Start hosted-shaped; tests opt into node env values."""
    for name in ("AIRUNNER_OFFLINE_MODE", "AIRUNNER_TASK_RUNNER",
                 "OPENROUTER_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    settings.invalidate()
    yield monkeypatch
    settings.invalidate()


class _FakeRedis:
    """List-backed stand-in for the hosted cache Redis client."""

    def __init__(self) -> None:
        self.items: list[str] = []
        self.expired: list[tuple[str, int]] = []

    def rpush(self, key: str, value: str) -> None:
        del key
        self.items.append(value)

    def expire(self, key: str, seconds: int) -> None:
        self.expired.append((key, seconds))

    def lpop(self, key: str) -> str | None:
        del key
        return self.items.pop(0) if self.items else None


def test_store_inprocess_round_trip(
    gate: pytest.MonkeyPatch,
) -> None:
    """Inprocess: append/drain in memory, Redis never touched."""
    gate.setenv("AIRUNNER_TASK_RUNNER", "inprocess")

    def _redis() -> None:
        raise AssertionError("Redis client built in inprocess mode")

    gate.setattr(store, "cache_redis", _redis)
    store.uwu_creation_events_drain()
    store.uwu_creation_events_append({"status": "ready", "n": 1})
    store.uwu_creation_events_append({"status": "failed", "n": 2})
    assert store.uwu_creation_events_drain(1) == [
        {"status": "ready", "n": 1}
    ]
    assert store.uwu_creation_events_drain() == [
        {"status": "failed", "n": 2}
    ]
    assert store.uwu_creation_events_drain() == []


def test_store_hosted_redis_unchanged(
    gate: pytest.MonkeyPatch,
) -> None:
    """Hosted: same Redis list, key, TTL refresh, LPOP drain."""
    fake = _FakeRedis()
    gate.setattr(store, "cache_redis", lambda: fake)
    store.uwu_creation_events_append({"status": "ready"})
    assert [json.loads(raw) for raw in fake.items] == [
        {"status": "ready"}
    ]
    assert fake.expired == [("uwu:creation:outbox", 300)]
    assert store.uwu_creation_events_drain() == [{"status": "ready"}]
    assert store.uwu_creation_events_drain() == []


def test_identity_offline_typed_unavailable(
    gate: pytest.MonkeyPatch,
) -> None:
    """Offline gate: typed failure before any provider call.

    The gate wins even when a key is present in the
    environment — no OpenRouter model is ever built.
    """
    gate.setenv("AIRUNNER_OFFLINE_MODE", "1")
    gate.setenv("OPENROUTER_API_KEY", "present-but-gated")

    def _model(**kwargs: object) -> None:
        raise AssertionError("provider model built while offline")

    gate.setattr(
        "airunner_engine.cloud.llm.model_builders"
        ".create_openrouter_model",
        _model,
    )
    with pytest.raises(IdentityGenerationUnavailable):
        invoke_identity_llm({"gender": "Female"})


def test_identity_hosted_missing_key_unchanged(
    gate: pytest.MonkeyPatch,
) -> None:
    """Gate off: a missing key keeps the prior RuntimeError."""
    del gate
    with pytest.raises(RuntimeError) as caught:
        invoke_identity_llm({"gender": "Female"})
    assert type(caught.value) is RuntimeError
    assert "OPENROUTER_API_KEY is not configured" in str(caught.value)
