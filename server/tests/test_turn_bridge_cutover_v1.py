"""Slice tests for the turn-bridge engine cutover (P3).

The cutover module must try the typed engine client first and
return None (legacy fork) on any miss: flag off, no user
message, empty engine results, engine errors, non-conversational
actions, and the system-bot vocabulary gate. Happy, sad, and
bad inputs are covered without touching the network.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from projects.uwuchat.server import turn_bridge_cutover as cutover


def _owner(**overrides: Any) -> SimpleNamespace:
    """Return a minimal owner namespace for the cutover hook."""
    chatbot = SimpleNamespace(
        id=1,
        name="Test",
        is_system_bot=False,
        world_state={"active_concern": "dentist"},
        voice_samples=[{"text": "see you soon"}],
    )
    owner = SimpleNamespace(
        chatbot=chatbot,
        _current_prompt="dentist tuesday",
        _conversation_id=7,
        _workflow_manager=None,
    )
    for key, value in overrides.items():
        setattr(owner, key, value)
    return owner


def _action() -> Any:
    """Return one conversational action member."""
    from airunner_engine.llm.managers.prompt_builder.prompt_builder import (
        CONVERSATIONAL_ACTIONS,
    )

    return next(iter(CONVERSATIONAL_ACTIONS))


def _result() -> dict[str, Any]:
    """Return one engine retrieve document with bridge state."""
    return {
        "results": [
            {
                "turn_id": "t1",
                "role": "user",
                "content": "dentist appointment tuesday",
                "score": 1.2,
                "concern": "dentist",
                "voice": "see you soon",
                "events": [
                    {"type": "item_found", "text": "you found keys"}
                ],
            }
        ],
        "total_turns": 1,
        "thread_key": "conv:7",
        "mode": "semantic",
    }


def test_bridge_happy_engine_text(monkeypatch) -> None:
    """Engine results format with state and event lines."""
    monkeypatch.setattr(
        cutover, "try_engine_turn_retrieve", lambda *a, **k: _result()
    )
    monkeypatch.setattr(
        cutover,
        "try_engine_turn_accumulate",
        lambda *a, **k: {"turn_id": "t2"},
    )
    text = cutover.bridge_part_via_engine(_owner(), _action())
    assert text is not None
    assert "dentist appointment tuesday" in text
    assert "You've been thinking about: dentist" in text
    assert "see you soon" in text
    assert "you found keys" in text
    assert "[Right now]" in text
    assert "[Since you were last here]" in text


def test_bridge_sad_engine_off(monkeypatch) -> None:
    """Engine None means legacy (None returned, never a raise)."""
    monkeypatch.setattr(
        cutover, "try_engine_turn_retrieve", lambda *a, **k: None
    )
    assert (
        cutover.bridge_part_via_engine(_owner(), _action()) is None
    )


def test_bridge_sad_empty_results(monkeypatch) -> None:
    """Empty engine results mean legacy."""
    monkeypatch.setattr(
        cutover,
        "try_engine_turn_retrieve",
        lambda *a, **k: {"results": [], "mode": "semantic"},
    )
    assert (
        cutover.bridge_part_via_engine(_owner(), _action()) is None
    )


def test_bridge_sad_no_user_message() -> None:
    """No user message on the owner means legacy, no engine call."""
    owner = _owner(_current_prompt="")
    assert cutover.bridge_part_via_engine(owner, _action()) is None


def test_bridge_sad_no_conversation_id() -> None:
    """No conversation key means legacy (never the default thread)."""
    owner = _owner(_conversation_id=None)
    assert cutover.bridge_part_via_engine(owner, _action()) is None


def test_bridge_bad_engine_raises(monkeypatch) -> None:
    """Engine exceptions degrade to legacy, never propagate."""

    def _boom(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("engine down")

    monkeypatch.setattr(cutover, "try_engine_turn_retrieve", _boom)
    assert (
        cutover.bridge_part_via_engine(_owner(), _action()) is None
    )


def test_bridge_bad_non_conversational_action() -> None:
    """Non-conversational actions never reach the engine."""
    assert (
        cutover.bridge_part_via_engine(
            _owner(), "NOT_AN_ACTION_SENTINEL"
        )
        is None
    )


def test_bridge_bad_system_bot_vocab_gate(monkeypatch) -> None:
    """System bot: unrelated semantic block drops, state stays.

    Mirrors the fork: the vocabulary gate drops only the tail /
    semantic blocks; [Right now] state and events are ungated.
    """
    monkeypatch.setattr(
        cutover, "try_engine_turn_retrieve", lambda *a, **k: _result()
    )
    owner = _owner(_current_prompt="quantum physics homework")
    owner.chatbot.is_system_bot = True
    text = cutover.bridge_part_via_engine(owner, _action())
    assert text is not None
    assert "dentist appointment tuesday" not in text
    assert "You've been thinking about: dentist" in text
    assert "you found keys" in text


def test_cutover_falls_back_to_fork(monkeypatch) -> None:
    """Framework hook: missing project module keeps legacy."""

    def _no_module(name: str) -> None:
        return None

    monkeypatch.setattr(
        "airunner_engine.llm.managers.prompt_builder.parts."
        "_project_module",
        _no_module,
    )
    from airunner_engine.llm.managers.prompt_builder import (
        per_turn_context as ctx,
    )

    monkeypatch.setattr(
        ctx, "_bridge_part", lambda owner, action: "legacy"
    )
    assert ctx._bridge_part_cutover(_owner(), _action()) == "legacy"


__all__ = [
    "test_bridge_bad_engine_raises",
    "test_bridge_bad_non_conversational_action",
    "test_bridge_bad_system_bot_vocab_gate",
    "test_bridge_happy_engine_text",
    "test_bridge_sad_empty_results",
    "test_bridge_sad_engine_off",
    "test_bridge_sad_no_conversation_id",
    "test_bridge_sad_no_user_message",
    "test_cutover_falls_back_to_fork",
]
