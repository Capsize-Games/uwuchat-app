"""Unit tests for discord_gateway.channels."""

from __future__ import annotations

from unittest.mock import MagicMock

from projects.uwuchat.server.discord_gateway.channels import (
    channel_opted_in,
)


def _session_returning(row: object | None) -> MagicMock:
    session = MagicMock()
    session.query.return_value.filter_by.return_value.first.return_value = (
        row
    )
    return session


def test_channel_opted_in_true_when_row_exists() -> None:
    session = _session_returning(MagicMock())
    assert channel_opted_in(session, 1, 99) is True


def test_channel_opted_in_false_when_no_row() -> None:
    session = _session_returning(None)
    assert channel_opted_in(session, 1, 99) is False
