"""Unit tests for discord_gateway.persona - mocked PersonaProvider, no
live capsize-persona instance needed.
"""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, patch

import aiohttp
import pytest

from projects.uwuchat.server.discord_gateway import persona as persona_module
from projects.uwuchat.server.discord_gateway.persona import (
    RoomIdentity,
    _persona_name,
    get_safe_reply,
    get_should_interject,
)
from projects.uwuchat.server.models.discord_gateway_message_log import (
    MessageLogStatus,
)

_ROOM = RoomIdentity(
    platform="discord",
    room_type="channel",
    room_key="1:9",
    room_display_name="general",
    speaker_id="9",
)


def test_persona_name_defaults_to_jarvis() -> None:
    with patch.dict(os.environ, {}, clear=False):
        os.environ.pop("AIRUNNER_DISCORD_GATEWAY_PERSONA_NAME", None)
        with patch.object(
            persona_module, "resolve_discord_persona_name",
            side_effect=lambda name: name,
        ):
            assert _persona_name() == "jarvis"


def test_persona_name_reads_env_override() -> None:
    with patch.dict(
        os.environ, {"AIRUNNER_DISCORD_GATEWAY_PERSONA_NAME": "custom"}
    ), patch.object(
        persona_module, "resolve_discord_persona_name",
        side_effect=lambda name: name,
    ):
        assert _persona_name() == "custom"


@pytest.mark.asyncio
async def test_get_safe_reply_returns_result_on_success() -> None:
    mock_provider = AsyncMock()
    mock_provider.reply.return_value = {
        "reply_text": "hi there",
        "status": MessageLogStatus.SENT,
        "safety_score": 0.1,
        "attempts": 1,
    }
    with patch(
        "projects.uwuchat.server.discord_gateway.persona.PersonaProvider",
        return_value=mock_provider,
    ), patch.object(
        persona_module, "resolve_discord_persona_name",
        side_effect=lambda name: name,
    ):
        result = await get_safe_reply(_ROOM, "hi", "bob", "capsize", False)

    assert result.text == "hi there"
    assert result.status == MessageLogStatus.SENT
    mock_provider.reply.assert_awaited_once_with(
        "jarvis",
        "1:9",
        "hi",
        "bob",
        "capsize",
        False,
        platform="discord",
        room_type="channel",
        room_key="1:9",
        room_display_name="general",
        speaker_id="9",
    )


@pytest.mark.asyncio
async def test_get_safe_reply_degrades_to_failed_on_client_error() -> None:
    mock_provider = AsyncMock()
    mock_provider.reply.side_effect = aiohttp.ClientConnectionError("down")
    with patch(
        "projects.uwuchat.server.discord_gateway.persona.PersonaProvider",
        return_value=mock_provider,
    ), patch.object(
        persona_module, "resolve_discord_persona_name",
        side_effect=lambda name: name,
    ):
        result = await get_safe_reply(_ROOM, "hi", "bob", "capsize", False)

    assert result.text is None
    assert result.status == MessageLogStatus.FAILED
    assert result.attempts == 0


@pytest.mark.asyncio
async def test_get_should_interject_returns_provider_result() -> None:
    mock_provider = AsyncMock()
    mock_provider.should_interject.return_value = True
    with patch(
        "projects.uwuchat.server.discord_gateway.persona.PersonaProvider",
        return_value=mock_provider,
    ), patch.object(
        persona_module, "resolve_discord_persona_name",
        side_effect=lambda name: name,
    ):
        result = await get_should_interject(_ROOM, "hi", "bob")

    assert result is True
    mock_provider.should_interject.assert_awaited_once_with(
        "jarvis",
        "1:9",
        "hi",
        "bob",
        platform="discord",
        room_type="channel",
        room_key="1:9",
        room_display_name="general",
        speaker_id="9",
    )


@pytest.mark.asyncio
async def test_get_should_interject_defaults_to_false_on_client_error() -> None:
    mock_provider = AsyncMock()
    mock_provider.should_interject.side_effect = aiohttp.ClientConnectionError(
        "down"
    )
    with patch(
        "projects.uwuchat.server.discord_gateway.persona.PersonaProvider",
        return_value=mock_provider,
    ), patch.object(
        persona_module, "resolve_discord_persona_name",
        side_effect=lambda name: name,
    ):
        result = await get_should_interject(_ROOM, "hi", "bob")

    assert result is False
