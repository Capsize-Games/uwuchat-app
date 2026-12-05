"""The gateway-connected conversational bot.

One `discord.Client` per `DiscordGatewayServer` row with
`conversation_mode` enabled at process startup. Ported from
social-manager's `discord_bot.ConversationClient`, using
`public_session_scope()` in place of a local `sessionmaker` - see
`_persona_voice.py`'s neighbor module docstring in
`airunner_engine.world` for why persona invocation here is a fixed
`persona_name`, not per-tenant.

Ambient posture: a DM always gets a direct reply. A channel message
in an opted-in channel is always logged, but only replied to when an
explicit @mention/reply-to-bot forces it, or capsize-persona's
classifier decides to interject - "the bot can interject just like a
real human, respond like a real human, or stay silent like a real
human," not just react to being addressed.
"""

from __future__ import annotations

import logging

import discord
from airunner_engine.database.session import public_session_scope

from projects.uwuchat.server.discord_gateway.audit_log import log_attempt
from projects.uwuchat.server.discord_gateway.channels import (
    channel_opted_in,
)
from projects.uwuchat.server.discord_gateway.persona import (
    GatewayReplyResult,
    RoomIdentity,
    get_safe_reply,
    get_should_interject,
)
from projects.uwuchat.server.discord_gateway.trigger import (
    is_private_channel,
    is_triggered,
    reply_target,
)
from projects.uwuchat.server.models.discord_gateway_message_log import (
    MessageLogStatus,
)
from projects.uwuchat.server.models.discord_gateway_server import (
    DiscordGatewayServer,
)

logger = logging.getLogger(__name__)


def _room_identity(message: discord.Message) -> RoomIdentity:
    """Build the room this message belongs to - a channel, or a DM."""
    author_id = str(message.author.id)
    if message.guild is None:
        return RoomIdentity(
            platform="discord",
            room_type="dm",
            room_key=f"dm:{author_id}",
            room_display_name=None,
            speaker_id=author_id,
        )
    channel_name = getattr(message.channel, "name", None)
    return RoomIdentity(
        platform="discord",
        room_type="channel",
        room_key=f"{message.guild.id}:{message.channel.id}",
        room_display_name=channel_name,
        speaker_id=author_id,
    )


class GatewayConversationClient(discord.Client):
    """One gateway connection for one `DiscordGatewayServer` row."""

    def __init__(self, server_id: int) -> None:
        """Bind to `server_id`'s row; does not connect yet."""
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents)
        self.server_id = server_id

    async def on_ready(self) -> None:
        """Log a successful gateway connection."""
        logger.info(
            "Discord gateway connected for server %s as %s",
            self.server_id,
            self.user,
        )

    async def on_message(self, message: discord.Message) -> None:
        """Route to the DM or ambient-channel handling path."""
        if message.author.bot or self.user is None:
            return
        if message.guild is None:
            await self._handle_dm(message)
        else:
            await self._handle_channel(message)

    async def _handle_dm(self, message: discord.Message) -> None:
        """A DM always gets a direct reply - no classifier, no gate."""
        await self._reply(message, forced=True)

    async def _handle_channel(self, message: discord.Message) -> None:
        """Ingest every message in an opted-in channel; classify, or
        force a reply on an explicit @mention/reply-to-bot.
        """
        with public_session_scope() as session:
            if not channel_opted_in(
                session, self.server_id, message.channel.id
            ):
                return
            server = session.get(DiscordGatewayServer, self.server_id)
            allowed = server is not None and server.conversation_mode
        if not allowed:
            return
        mentioned = [u.id for u in message.mentions]
        forced = is_triggered(
            self.user.id, mentioned, reply_target(message)
        )
        await self._reply(message, forced=forced)

    def _speaker_name(self) -> str:
        # This bot's own Discord account name - not Joe - the actual
        # name it should answer as here.
        return self.user.name if self.user else "assistant"

    async def _should_reply(
        self, room: RoomIdentity, message: discord.Message, forced: bool
    ) -> bool:
        if forced:
            return True
        return await get_should_interject(
            room, message.content, str(message.author)
        )

    async def _fetch_reply(
        self, room: RoomIdentity, message: discord.Message
    ) -> tuple[str, GatewayReplyResult]:
        author = str(message.author)
        private = is_private_channel(message.channel)
        async with message.channel.typing():
            result = await get_safe_reply(
                room, message.content, author, self._speaker_name(), private
            )
        return author, result

    async def _send_or_suppress(
        self, message: discord.Message, result: GatewayReplyResult
    ) -> GatewayReplyResult:
        if result.status != MessageLogStatus.SENT:
            return result
        # Re-check the kill switch right before sending, in its own
        # short-lived session: it may have been flipped off while
        # generation was still running.
        with public_session_scope() as session:
            server = session.get(DiscordGatewayServer, self.server_id)
            still_on = server is not None and server.conversation_mode
        if not still_on:
            return GatewayReplyResult(
                result.text,
                MessageLogStatus.SUPPRESSED,
                result.safety_score,
                result.attempts,
            )
        await message.reply(result.text or "")
        return result

    async def _log_not_triggered(
        self, message: discord.Message, author: str
    ) -> None:
        log_attempt(
            self.server_id,
            message.channel.id,
            author,
            message.content,
            GatewayReplyResult(None, MessageLogStatus.NOT_TRIGGERED, None, 0),
        )

    async def _reply(self, message: discord.Message, forced: bool) -> None:
        room = _room_identity(message)
        author = str(message.author)
        if not await self._should_reply(room, message, forced):
            await self._log_not_triggered(message, author)
            return
        author, result = await self._fetch_reply(room, message)
        result = await self._send_or_suppress(message, result)
        log_attempt(
            self.server_id,
            message.channel.id,
            author,
            message.content,
            result,
        )
