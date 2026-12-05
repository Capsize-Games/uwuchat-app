"""Unit tests for the dev-mode harness registry and adapters.

No database: registry dispatch, the not-yet-available contract
for Muse/Codex, capability flags, and the headlesscode
adapter's delegation to ``headlesscode_client``.
"""

from __future__ import annotations

import pytest

from projects.uwuchat.server import headlesscode_client
from projects.uwuchat.server.harnesses import (
    HarnessError,
    NotYetAvailableError,
    get_harness,
    list_harnesses,
    supports_pause,
)
from projects.uwuchat.server.harnesses.base import Harness
from projects.uwuchat.server.harnesses.headlesscode import (
    HeadlesscodeHarness,
)


def test_registry_lists_all_three_harnesses() -> None:
    """The dropdown source lists headlesscode, muse, and codex."""
    entries = {entry["id"]: entry for entry in list_harnesses()}
    assert set(entries) == {"headlesscode", "muse", "codex"}
    assert entries["headlesscode"]["available"] is True
    assert entries["headlesscode"]["supports_pause"] is True
    assert entries["muse"]["available"] is False
    assert entries["muse"]["supports_pause"] is False
    assert entries["codex"]["available"] is False
    assert entries["codex"]["supports_pause"] is False


def test_get_harness_defaults_to_headlesscode() -> None:
    """A blank harness id resolves to the headlesscode adapter."""
    assert isinstance(get_harness(None), HeadlesscodeHarness)
    assert isinstance(get_harness(""), HeadlesscodeHarness)
    assert isinstance(get_harness("headlesscode"), HeadlesscodeHarness)


def test_get_harness_rejects_unknown_ids() -> None:
    """Unknown ids are a 400, never a silent fallback."""
    with pytest.raises(HarnessError) as excinfo:
        get_harness("cursor")
    assert excinfo.value.status == 400


def test_adapters_satisfy_the_harness_protocol() -> None:
    """Every registry entry structurally implements Harness."""
    for entry in list_harnesses():
        assert isinstance(get_harness(entry["id"]), Harness)


def test_supports_pause_helper() -> None:
    """supports_pause mirrors the registry; unknown is False."""
    assert supports_pause("headlesscode") is True
    assert supports_pause("muse") is False
    assert supports_pause("codex") is False
    assert supports_pause("nope") is False
    assert supports_pause(None) is False


@pytest.mark.asyncio
@pytest.mark.parametrize("harness_id", ["muse", "codex"])
async def test_unavailable_harness_start_refuses(
    harness_id: str,
) -> None:
    """Muse/Codex start raises NotYetAvailable naming host-agent."""
    harness = get_harness(harness_id)
    with pytest.raises(NotYetAvailableError) as excinfo:
        await harness.start("/ws", "do work", None)
    assert excinfo.value.status == 501
    assert "host-agent follow-up" in excinfo.value.message


@pytest.mark.asyncio
async def test_unavailable_harness_control_refuses() -> None:
    """Every other operation on Muse refuses the same way."""
    harness = get_harness("muse")
    with pytest.raises(NotYetAvailableError):
        await harness.pause("s1", "/ws")
    with pytest.raises(NotYetAvailableError):
        await harness.stop("s1", "/ws")
    with pytest.raises(NotYetAvailableError):
        await harness.events("s1", "/ws", 0)


@pytest.mark.asyncio
async def test_headlesscode_harness_start_delegates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Start forwards repo/task/mode to the dashboard client."""
    calls: dict = {}

    async def fake_start(repo: str, task: str, mode=None) -> dict:
        calls.update(repo=repo, task=task, mode=mode)
        return {"sessionId": "hc-1", "mode": "code"}

    monkeypatch.setattr(
        headlesscode_client, "start_session", fake_start,
    )
    started = await HeadlesscodeHarness().start(
        "/ws", "fix bug", "code",
    )
    assert started.session_id == "hc-1"
    assert started.mode == "code"
    assert calls == {"repo": "/ws", "task": "fix bug", "mode": "code"}


@pytest.mark.asyncio
async def test_headlesscode_harness_controls_delegate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pause/resume/stop/events/send hit the matching client fns."""
    seen: list[str] = []

    def _fake(name: str):
        async def call(*args: object) -> dict:
            seen.append(name)
            return {"ok": True}

        return call

    for name in (
        "pause_session", "resume_session", "stop_session",
        "message_session", "get_session_events",
    ):
        monkeypatch.setattr(
            headlesscode_client, name, _fake(name),
        )
    harness = HeadlesscodeHarness()
    await harness.pause("s1", "/ws")
    await harness.resume("s1", "/ws")
    await harness.stop("s1", "/ws")
    await harness.send("s1", "/ws", "hello")
    await harness.events("s1", "/ws", 3)
    assert seen == [
        "pause_session", "resume_session", "stop_session",
        "message_session", "get_session_events",
    ]
