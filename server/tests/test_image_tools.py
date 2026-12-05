"""Tests for generate_chat_image (daemon-HTTP art runtime, stubbed).

The real tool package is imported; the Desktop daemon is faked at the
httpx boundary and the conversation store is stubbed in the package
namespace. Rewritten in #370: the previous file targeted an
envelope/IPC design that was never implemented.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

import projects.uwuchat.server.tools.image_tools as tools
from projects.uwuchat.server.tools.image_tools import _art
from projects.uwuchat.server.tools.image_tools._store import image_entry

from .image_tool_daemon_fakes import FAKE_PNG, serve_daemon


@pytest.fixture
def daemon(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Serve the daemon API from memory; return state and client."""
    return serve_daemon(monkeypatch)


def _record(
    calls: dict[str, Any], key: str, value: Any, result: Any
) -> Any:
    """Record a stub call and return its canned result."""
    calls[key] = value
    return result


@pytest.fixture
def stubs(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Stub conversation resolution and persistence."""
    calls: dict[str, Any] = {}
    monkeypatch.setattr(tools, "current_conversation_id", lambda _c: 11)
    monkeypatch.setattr(
        tools, "store_png",
        lambda a, c, p: _record(
            calls, "store", (a, c, p), ("2026-10-11", "fox.png")),
    )
    monkeypatch.setattr(
        tools, "append_image_entry",
        lambda c, e, h=None: _record(calls, "append", (c, e, h), True),
    )
    return calls


@pytest.fixture
def render(
    stubs: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> dict[str, Any]:
    """Additionally stub the PNG render for package-level tests."""
    monkeypatch.setattr(
        tools, "generate_png",
        lambda p, n, w, h, s=9: _record(
            stubs, "render", (p, n, w, h, s), FAKE_PNG),
    )
    return stubs


def _agent() -> SimpleNamespace:
    """Return an agent stub carrying user and chatbot ids."""
    return SimpleNamespace(
        user=SimpleNamespace(id=5), chatbot=SimpleNamespace(id=9)
    )


def test_missing_agent_context_returns_message(
    render: dict[str, Any],
) -> None:
    """No usable agent yields the session-context message."""
    result = tools.generate_chat_image("a fox", agent=None)
    assert "session context" in result
    assert "render" not in render


def test_empty_prompt_asks_for_description(
    render: dict[str, Any],
) -> None:
    """A blank prompt asks for a description without rendering."""
    result = tools.generate_chat_image("   ", agent=_agent())
    assert "need a description" in result
    assert "render" not in render


def test_missing_conversation_skips_generation(
    render: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """No current conversation skips the daemon call."""
    monkeypatch.setattr(tools, "current_conversation_id", lambda _c: None)
    result = tools.generate_chat_image("a fox", agent=_agent())
    assert "current conversation" in result
    assert "render" not in render


def test_dimensions_are_normalized(render: dict[str, Any]) -> None:
    """Out-of-range sizes clamp to the 256-2048 grid of 64."""
    tools.generate_chat_image("a fox", agent=_agent(), width=5000, height=10)
    _prompt, _neg, width, height, _steps = render["render"]
    assert (width, height) == (2048, 256)


def test_success_attaches_and_narrates(render: dict[str, Any]) -> None:
    """The happy path stores, appends, and narrates the image."""
    result = tools.generate_chat_image("a fox", agent=_agent())
    assert "Generated a 1024x1024 image" in result
    _account, conv_id, png = render["store"]
    assert conv_id == 11
    assert png == FAKE_PNG
    _cid, entry, _history = render["append"]
    assert entry["generated_image_id"] == "2026-10-11/fox.png"
    assert "a fox" in entry["content"]


def test_generation_failure_is_friendly(
    render: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A render exception becomes a safe message, not a raise."""

    def boom(*args: Any, **kwargs: Any) -> bytes:
        raise RuntimeError("daemon exploded")

    monkeypatch.setattr(tools, "generate_png", boom)
    result = tools.generate_chat_image("a fox", agent=_agent())
    assert result.startswith("Error:")
    assert "store" not in render


def test_store_failure_returns_failed_message(
    render: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A persistence exception maps to the daemon-down message."""

    def broken(*args: Any, **kwargs: Any) -> tuple[str, str]:
        raise OSError("disk gone")

    monkeypatch.setattr(tools, "store_png", broken)
    result = tools.generate_chat_image("a fox", agent=_agent())
    assert result == tools._FAILED_MESSAGE


def test_attach_failure_returns_message(
    render: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A rejected append maps to the attach-failed message."""

    def refused(*args: Any, **kwargs: Any) -> bool:
        return False

    monkeypatch.setattr(tools, "append_image_entry", refused)
    result = tools.generate_chat_image("a fox", agent=_agent())
    assert result == tools._ATTACH_FAILED_MESSAGE


def test_account_falls_back_to_user_id(render: dict[str, Any]) -> None:
    """Without a tenant context the PNG stores under the user id."""
    tools.generate_chat_image("a fox", agent=_agent())
    account_id, _conv, _png = render["store"]
    assert account_id == 5


def test_entry_shape() -> None:
    """The real entry builder carries the render facts inline."""
    entry = image_entry("2026-10-11", "fox.png", "a fox", 1024, 768)
    assert entry["role"] == "assistant"
    assert entry["generated_image_id"] == "2026-10-11/fox.png"
    assert "a fox" in entry["content"]
    assert "1024" in entry["content"] and "768" in entry["content"]


def test_first_available_model_is_used(
    daemon: dict[str, Any], stubs: dict[str, Any]
) -> None:
    """Without a preference the daemon's first model goes in the job."""
    png = _art.generate_png("a fox", "", 1024, 1024)
    assert png == FAKE_PNG
    client = daemon["client"]
    assert client.posts[0]["json"]["model"] == "/m/z.safetensors"


def test_preferred_env_model_is_used(
    daemon: dict[str, Any],
    stubs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AIRUNNER_ART_MODEL selects by id, path, or name."""
    daemon["state"]["models"] = [
        {"id": "/m/a.safetensors", "name": "A"},
        {"id": "/m/b.safetensors", "name": "B"},
    ]
    monkeypatch.setenv("AIRUNNER_ART_MODEL", "B")
    _art.generate_png("a fox", "", 1024, 1024)
    client = daemon["client"]
    assert client.posts[0]["json"]["model"] == "/m/b.safetensors"


def test_no_model_available_returns_message(
    daemon: dict[str, Any], stubs: dict[str, Any]
) -> None:
    """An empty daemon catalogue maps to the no-model message."""
    daemon["state"]["models"] = []
    result = tools.generate_chat_image("a fox", agent=_agent())
    assert "no available text-to-image model" in result
    assert "store" not in stubs


def test_failed_job_returns_message(
    daemon: dict[str, Any], stubs: dict[str, Any]
) -> None:
    """A failed daemon job maps to a safe message, not a raise."""
    daemon["state"]["statuses"] = ["failed"]
    result = tools.generate_chat_image("a fox", agent=_agent())
    assert result.startswith("Error:")
    assert "store" not in stubs
