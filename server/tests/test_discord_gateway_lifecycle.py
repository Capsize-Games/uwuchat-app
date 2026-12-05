"""Unit tests for discord_gateway.lifecycle."""

from __future__ import annotations

import asyncio
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import pytest

from projects.uwuchat.server.discord_gateway import lifecycle as m


def _fake_session_scope(rows: list) -> object:
    @contextmanager
    def _scope():
        session = MagicMock()
        session.query.return_value.filter_by.return_value = rows
        yield session

    return _scope


def test_enabled_server_ids_filters_conversation_mode() -> None:
    rows = [MagicMock(id=1), MagicMock(id=2)]
    with patch.object(m, "public_session_scope", _fake_session_scope(rows)):
        ids = m._enabled_server_ids()

    assert ids == [1, 2]


@pytest.mark.asyncio
async def test_start_discord_gateways_creates_one_task_per_server() -> None:
    async def _noop(server_id: int) -> None:
        return None

    with (
        patch.object(m, "_enabled_server_ids", return_value=[1, 2]),
        patch.object(m, "_run_gateway", side_effect=_noop),
    ):
        tasks = m.start_discord_gateways()

    assert len(tasks) == 2
    for task in tasks:
        await task


def test_log_if_failed_ignores_cancelled_task() -> None:
    task = MagicMock()
    task.cancelled.return_value = True
    m._log_if_failed(task, server_id=1)
    task.exception.assert_not_called()


def test_log_if_failed_logs_real_exception() -> None:
    task = MagicMock()
    task.cancelled.return_value = False
    task.exception.return_value = RuntimeError("boom")
    with patch.object(m, "logger") as mock_logger:
        m._log_if_failed(task, server_id=1)
    mock_logger.error.assert_called_once()


@pytest.mark.asyncio
async def test_stop_discord_gateways_cancels_every_task() -> None:
    async def _blocks_forever() -> None:
        await asyncio.Event().wait()

    task = asyncio.create_task(_blocks_forever())
    await asyncio.sleep(0)
    await m.stop_discord_gateways([task])
    assert task.cancelled() or task.done()
