"""Tests that ``set_code_mode`` enqueues the GPU switch task.

The GPU switch is fire-and-forget (Decision C): ``set_code_mode``
must persist the code-mode state AND enqueue the task (via
dispatch) with the right argument, without blocking on the
multi-second daemon swap. All DB and broker interactions are
mocked — no real database or broker.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from projects.uwuchat.server import code_mode_service as mod
from projects.uwuchat.server.tasks.gpu_inference_tasks import (
    TASK_NAME,
)

_SEND_TASK = "airunner_engine.tasks.dispatch.send_task"


def _conversation(code_mode: bool = False) -> MagicMock:
    """Return a fake Conversation with the given code_mode state."""
    conv = MagicMock()
    conv.user_data = {"code_mode": code_mode}
    return conv


def test_set_code_mode_enqueues_switch_when_enabled() -> None:
    """Enabling code mode enqueues the GPU switch with enabled=True."""
    conv = _conversation(code_mode=False)
    with patch.object(
        mod.Conversation.objects, "get", return_value=conv,
    ), patch.object(
        mod.Conversation.objects, "update", return_value=True,
    ) as update, patch(
        _SEND_TASK,
    ) as send_task:
        enabled, _slug = mod.set_code_mode(7, True)

    assert enabled is True
    assert conv.user_data["code_mode"] is True
    update.assert_called_once()
    send_task.assert_called_once_with(TASK_NAME, args=[True])


def test_set_code_mode_enqueues_switch_when_disabled() -> None:
    """Disabling code mode enqueues the GPU switch with False."""
    conv = _conversation(code_mode=True)
    with patch.object(
        mod.Conversation.objects, "get", return_value=conv,
    ), patch.object(
        mod.Conversation.objects, "update", return_value=True,
    ), patch(
        _SEND_TASK,
    ) as send_task:
        enabled, _slug = mod.set_code_mode(7, False)

    assert enabled is False
    assert conv.user_data["code_mode"] is False
    send_task.assert_called_once_with(TASK_NAME, args=[False])


def test_set_code_mode_never_raises_on_broker_error() -> None:
    """A broker failure to enqueue must not break the toggle itself."""
    conv = _conversation(code_mode=False)
    with patch.object(
        mod.Conversation.objects, "get", return_value=conv,
    ), patch.object(
        mod.Conversation.objects, "update", return_value=True,
    ), patch(
        _SEND_TASK,
        side_effect=RuntimeError("broker down"),
    ):
        enabled, _slug = mod.set_code_mode(7, True)

    # The persisted state is correct even though enqueue failed.
    assert enabled is True
    assert conv.user_data["code_mode"] is True


def test_set_code_mode_invalid_slug_raises_before_enqueue() -> None:
    """An invalid slug raises ValueError and never enqueues."""
    with patch.object(
        mod.Conversation.objects, "get", return_value=_conversation(),
    ), patch(
        _SEND_TASK,
    ) as send_task, pytest.raises(ValueError):
        mod.set_code_mode(7, True, slug="not-a-mode")

    send_task.assert_not_called()
