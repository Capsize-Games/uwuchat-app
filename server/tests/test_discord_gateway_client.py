"""Unit tests for discord_gateway.client - mocked discord.Message and
DB session, no live gateway needed.
"""

from __future__ import annotations

from contextlib import contextmanager
from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

import pytest

from projects.uwuchat.server.discord_gateway import client as m
from projects.uwuchat.server.discord_gateway.persona import (
    GatewayReplyResult,
)
from projects.uwuchat.server.models.discord_gateway_message_log import (
    MessageLogStatus,
)


def _session_scope_with(server: object | None, opted_in: bool) -> object:
    @contextmanager
    def _scope():
        session = MagicMock()
        query = session.query.return_value.filter_by.return_value
        query.first.return_value = MagicMock() if opted_in else None
        session.get.return_value = server
        yield session

    return _scope


@pytest.fixture
def bot():
    """A bot instance with `.user` overridden - `discord.Client.user`
    is a read-only property, so it can't be set directly on the
    instance; patched at the class level for this fixture's scope
    instead.
    """
    instance = m.GatewayConversationClient.__new__(
        m.GatewayConversationClient
    )
    instance.server_id = 1
    fake_user = MagicMock(id=1, name="capsize")
    with patch.object(
        m.GatewayConversationClient,
        "user",
        new_callable=PropertyMock,
        return_value=fake_user,
    ):
        yield instance


def _channel_message(guild_id: int = 5, channel_id: int = 99) -> MagicMock:
    message = MagicMock()
    message.channel = MagicMock(id=channel_id, name="general")
    message.guild = MagicMock(id=guild_id)
    message.author = MagicMock(id=7, bot=False)
    message.mentions = []
    message.reference = None
    return message


def _dm_message() -> MagicMock:
    message = MagicMock()
    message.channel = MagicMock(id=42)
    message.guild = None
    message.author = MagicMock(id=7, bot=False)
    message.mentions = []
    message.reference = None
    return message


def test_room_identity_for_channel_message() -> None:
    message = _channel_message(guild_id=5, channel_id=99)

    room = m._room_identity(message)

    assert room.platform == "discord"
    assert room.room_type == "channel"
    assert room.room_key == "5:99"
    assert room.speaker_id == "7"


def test_room_identity_for_dm() -> None:
    message = _dm_message()

    room = m._room_identity(message)

    assert room.room_type == "dm"
    assert room.room_key == "dm:7"


@pytest.mark.asyncio
async def test_on_message_ignores_bot_authors(bot) -> None:
    message = _channel_message()
    message.author.bot = True
    with (
        patch.object(bot, "_handle_dm", new=AsyncMock()) as mock_dm,
        patch.object(bot, "_handle_channel", new=AsyncMock()) as mock_ch,
    ):
        await bot.on_message(message)

    mock_dm.assert_not_awaited()
    mock_ch.assert_not_awaited()


@pytest.mark.asyncio
async def test_on_message_routes_dm_to_handle_dm(bot) -> None:
    message = _dm_message()
    with (
        patch.object(bot, "_handle_dm", new=AsyncMock()) as mock_dm,
        patch.object(bot, "_handle_channel", new=AsyncMock()) as mock_ch,
    ):
        await bot.on_message(message)

    mock_dm.assert_awaited_once_with(message)
    mock_ch.assert_not_awaited()


@pytest.mark.asyncio
async def test_on_message_routes_channel_to_handle_channel(bot) -> None:
    message = _channel_message()
    with (
        patch.object(bot, "_handle_dm", new=AsyncMock()) as mock_dm,
        patch.object(bot, "_handle_channel", new=AsyncMock()) as mock_ch,
    ):
        await bot.on_message(message)

    mock_ch.assert_awaited_once_with(message)
    mock_dm.assert_not_awaited()


@pytest.mark.asyncio
async def test_handle_dm_always_forces_a_reply(bot) -> None:
    message = _dm_message()
    with patch.object(bot, "_reply", new=AsyncMock()) as mock_reply:
        await bot._handle_dm(message)

    mock_reply.assert_awaited_once_with(message, forced=True)


@pytest.mark.asyncio
async def test_handle_channel_noop_when_not_opted_in(bot) -> None:
    message = _channel_message()
    with (
        patch.object(
            m, "public_session_scope", _session_scope_with(None, False)
        ),
        patch.object(bot, "_reply", new=AsyncMock()) as mock_reply,
    ):
        await bot._handle_channel(message)

    mock_reply.assert_not_awaited()


@pytest.mark.asyncio
async def test_handle_channel_noop_when_conversation_mode_off(bot) -> None:
    message = _channel_message()
    server = MagicMock(conversation_mode=False)
    with (
        patch.object(
            m, "public_session_scope", _session_scope_with(server, True)
        ),
        patch.object(bot, "_reply", new=AsyncMock()) as mock_reply,
    ):
        await bot._handle_channel(message)

    mock_reply.assert_not_awaited()


@pytest.mark.asyncio
async def test_handle_channel_not_forced_when_no_mention(bot) -> None:
    message = _channel_message()
    server = MagicMock(conversation_mode=True)
    with (
        patch.object(
            m, "public_session_scope", _session_scope_with(server, True)
        ),
        patch.object(bot, "_reply", new=AsyncMock()) as mock_reply,
    ):
        await bot._handle_channel(message)

    mock_reply.assert_awaited_once_with(message, forced=False)


@pytest.mark.asyncio
async def test_handle_channel_forced_on_mention(bot) -> None:
    message = _channel_message()
    message.mentions = [bot.user]
    server = MagicMock(conversation_mode=True)
    with (
        patch.object(
            m, "public_session_scope", _session_scope_with(server, True)
        ),
        patch.object(bot, "_reply", new=AsyncMock()) as mock_reply,
    ):
        await bot._handle_channel(message)

    mock_reply.assert_awaited_once_with(message, forced=True)


@pytest.mark.asyncio
async def test_reply_skips_classifier_when_forced(bot) -> None:
    message = _channel_message()
    with (
        patch.object(
            m, "get_should_interject", new=AsyncMock()
        ) as mock_classify,
        patch.object(
            bot, "_fetch_reply", new=AsyncMock(
                return_value=("bob", GatewayReplyResult(
                    "hi", MessageLogStatus.SENT, 0.0, 1
                ))
            ),
        ),
        patch.object(
            bot, "_send_or_suppress", new=AsyncMock(
                return_value=GatewayReplyResult(
                    "hi", MessageLogStatus.SENT, 0.0, 1
                )
            ),
        ),
        patch.object(m, "log_attempt"),
    ):
        await bot._reply(message, forced=True)

    mock_classify.assert_not_awaited()


@pytest.mark.asyncio
async def test_reply_logs_not_triggered_when_classifier_says_silent(bot) -> None:
    message = _channel_message()
    with (
        patch.object(
            m, "get_should_interject", new=AsyncMock(return_value=False)
        ),
        patch.object(bot, "_fetch_reply", new=AsyncMock()) as mock_fetch,
        patch.object(m, "log_attempt") as mock_log,
    ):
        await bot._reply(message, forced=False)

    mock_fetch.assert_not_awaited()
    mock_log.assert_called_once()
    logged_result = mock_log.call_args.args[4]
    assert logged_result.status == MessageLogStatus.NOT_TRIGGERED


@pytest.mark.asyncio
async def test_reply_generates_when_classifier_says_interject(bot) -> None:
    message = _channel_message()
    with (
        patch.object(
            m, "get_should_interject", new=AsyncMock(return_value=True)
        ),
        patch.object(
            bot, "_fetch_reply", new=AsyncMock(
                return_value=("bob", GatewayReplyResult(
                    "hi", MessageLogStatus.SENT, 0.0, 1
                ))
            ),
        ) as mock_fetch,
        patch.object(
            bot, "_send_or_suppress", new=AsyncMock(
                return_value=GatewayReplyResult(
                    "hi", MessageLogStatus.SENT, 0.0, 1
                )
            ),
        ),
        patch.object(m, "log_attempt"),
    ):
        await bot._reply(message, forced=False)

    mock_fetch.assert_awaited_once()


@pytest.mark.asyncio
async def test_send_or_suppress_sends_when_kill_switch_on(bot) -> None:
    message = MagicMock()
    message.reply = AsyncMock()
    result = GatewayReplyResult("hi", MessageLogStatus.SENT, 0.1, 1)
    server = MagicMock(conversation_mode=True)
    with patch.object(
        m, "public_session_scope", _session_scope_with(server, True)
    ):
        outcome = await bot._send_or_suppress(message, result)

    message.reply.assert_awaited_once_with("hi")
    assert outcome.status == MessageLogStatus.SENT


@pytest.mark.asyncio
async def test_send_or_suppress_suppresses_when_kill_switch_off(bot) -> None:
    message = MagicMock()
    message.reply = AsyncMock()
    result = GatewayReplyResult("hi", MessageLogStatus.SENT, 0.1, 1)
    server = MagicMock(conversation_mode=False)
    with patch.object(
        m, "public_session_scope", _session_scope_with(server, True)
    ):
        outcome = await bot._send_or_suppress(message, result)

    message.reply.assert_not_awaited()
    assert outcome.status == MessageLogStatus.SUPPRESSED
    assert outcome.text == "hi"


@pytest.mark.asyncio
async def test_send_or_suppress_passes_through_non_sent_status(bot) -> None:
    message = MagicMock()
    message.reply = AsyncMock()
    result = GatewayReplyResult(None, MessageLogStatus.FAILED, None, 3)

    outcome = await bot._send_or_suppress(message, result)

    message.reply.assert_not_awaited()
    assert outcome is result
