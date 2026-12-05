"""Unit tests for discord_gateway.trigger - pure functions, no live
gateway needed.
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import discord

from projects.uwuchat.server.discord_gateway.trigger import (
    is_private_channel,
    is_triggered,
    reply_target,
)


def test_is_triggered_on_mention() -> None:
    assert is_triggered(bot_user_id=1, mentioned_ids=[1, 2], reply_to_id=None)


def test_is_triggered_on_reply() -> None:
    assert is_triggered(bot_user_id=1, mentioned_ids=[], reply_to_id=1)


def test_not_triggered_otherwise() -> None:
    assert not is_triggered(bot_user_id=1, mentioned_ids=[2], reply_to_id=3)


def test_reply_target_none_without_reference() -> None:
    message = SimpleNamespace(reference=None)
    assert reply_target(message) is None  # type: ignore[arg-type]


def test_reply_target_from_resolved_reference() -> None:
    resolved = MagicMock(spec=discord.Message)
    resolved.author.id = 42
    message = SimpleNamespace(
        reference=SimpleNamespace(resolved=resolved)
    )
    assert reply_target(message) == 42  # type: ignore[arg-type]


def test_is_private_channel_true_for_dm() -> None:
    dm = MagicMock(spec=[])
    assert is_private_channel(dm) is True


def test_is_private_channel_false_when_everyone_can_view() -> None:
    channel = MagicMock(spec=discord.TextChannel)
    everyone = MagicMock()
    channel.guild.default_role = everyone
    channel.permissions_for.return_value = SimpleNamespace(
        view_channel=True
    )
    assert is_private_channel(channel) is False


def test_is_private_channel_true_when_everyone_cannot_view() -> None:
    channel = MagicMock(spec=discord.TextChannel)
    everyone = MagicMock()
    channel.guild.default_role = everyone
    channel.permissions_for.return_value = SimpleNamespace(
        view_channel=False
    )
    assert is_private_channel(channel) is True
