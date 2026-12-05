"""Unit tests for discord_gateway.token - mocked SocialProvider, no
live capsize-social instance needed.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from projects.uwuchat.server.discord_gateway.token import (
    fetch_gateway_token,
)


@pytest.mark.asyncio
async def test_fetch_gateway_token_delegates_to_social_provider() -> None:
    mock_provider = AsyncMock()
    mock_provider.get_discord_gateway_token.return_value = "secret-tok"
    with patch(
        "projects.uwuchat.server.discord_gateway.token.SocialProvider",
        return_value=mock_provider,
    ):
        result = await fetch_gateway_token(1)

    assert result == "secret-tok"
    mock_provider.get_discord_gateway_token.assert_awaited_once_with(1)
