"""Voice-matched, safety-gated, memory-informed replies via
capsize-persona - called directly with a fixed `persona_name`, not
per-tenant (this is Joe's one admin bot, not a per-chatbot concept -
see `_persona_voice.py`'s docstring in `airunner_engine.world` for
why that module is the wrong shape to reuse here).
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass

import aiohttp

from extensions.persona.server.provider import PersonaProvider
from projects.uwuchat_hosted.server.capsize_identity.persona_identity import (
    resolve_discord_persona_name,
)
from projects.uwuchat.server.models.discord_gateway_message_log import (
    MessageLogStatus,
)

logger = logging.getLogger(__name__)

_DEFAULT_PERSONA_NAME = "jarvis"


@dataclass(frozen=True)
class RoomIdentity:
    """Where a message came from - platform-agnostic room metadata.

    Mirrors capsize-persona's own `RoomIdentity` schema. `room_key` is
    also sent as `conversation_key` (capsize-persona's older, still-
    required field) so a legacy caller pattern keeps working; here the
    two are always the same value.
    """

    platform: str
    room_type: str
    room_key: str
    room_display_name: str | None
    speaker_id: str


@dataclass(frozen=True)
class GatewayReplyResult:
    """The outcome of `get_safe_reply`."""

    text: str | None
    status: str
    safety_score: float | None
    attempts: int


def _persona_name() -> str:
    configured = os.environ.get(
        "AIRUNNER_DISCORD_GATEWAY_PERSONA_NAME", _DEFAULT_PERSONA_NAME
    )
    return resolve_discord_persona_name(configured)


async def get_safe_reply(
    room: RoomIdentity,
    message: str,
    author: str,
    speaker_name: str,
    source_is_private: bool,
) -> GatewayReplyResult:
    """Ask capsize-persona for a reply, degrading to `failed` on error."""
    provider = PersonaProvider()
    try:
        data = await provider.reply(
            _persona_name(),
            room.room_key,
            message,
            author,
            speaker_name,
            source_is_private,
            platform=room.platform,
            room_type=room.room_type,
            room_key=room.room_key,
            room_display_name=room.room_display_name,
            speaker_id=room.speaker_id,
        )
    except aiohttp.ClientError as exc:
        logger.warning("Persona service reply failed: %s", exc)
        return GatewayReplyResult(None, MessageLogStatus.FAILED, None, 0)
    return GatewayReplyResult(
        text=data["reply_text"],
        status=data["status"],
        safety_score=data["safety_score"],
        attempts=data["attempts"],
    )


async def get_should_interject(
    room: RoomIdentity, message: str, author: str
) -> bool:
    """Ask capsize-persona whether to interject, defaulting to False.

    Fails toward silence: a classifier-service outage should never be
    the reason the bot starts replying to every message in a channel.
    """
    provider = PersonaProvider()
    try:
        return await provider.should_interject(
            _persona_name(),
            room.room_key,
            message,
            author,
            platform=room.platform,
            room_type=room.room_type,
            room_key=room.room_key,
            room_display_name=room.room_display_name,
            speaker_id=room.speaker_id,
        )
    except aiohttp.ClientError as exc:
        logger.warning("Persona service should-interject failed: %s", exc)
        return False
