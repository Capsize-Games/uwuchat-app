"""Unit tests for post_to_bluesky / send_discord_message.

Real-world side effects on Joe's own named accounts - these tests pin
down the admin-only gate and label matching using a mocked
``SocialProvider``. They never exercise a real HTTP call.
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from projects.uwuchat.server.tools import social_action_tools as m

ADMIN_AGENT = SimpleNamespace(user=SimpleNamespace(is_superuser=True))
NON_ADMIN_AGENT = SimpleNamespace(user=SimpleNamespace(is_superuser=False))

_ACCOUNTS = [
    {"id": 1, "label": "Main"},
    {"id": 2, "label": "Alt"},
]
_SERVERS = [{"id": 7, "label": "capsize"}]


def test_match_label_returns_sole_account_when_label_omitted() -> None:
    assert m._match_label(_ACCOUNTS, None) == _ACCOUNTS[0]


def test_match_label_matches_exact_label() -> None:
    assert m._match_label(_ACCOUNTS, "Alt") == _ACCOUNTS[1]


def test_match_label_returns_none_when_no_match() -> None:
    assert m._match_label(_ACCOUNTS, "Nope") is None


def test_match_label_returns_none_for_empty_list() -> None:
    assert m._match_label([], None) is None


def test_post_to_bluesky_declines_for_non_superuser() -> None:
    result = m.post_to_bluesky(text="hi", agent=NON_ADMIN_AGENT)
    assert "admin-only" in result


def test_post_to_bluesky_declines_without_agent() -> None:
    result = m.post_to_bluesky(text="hi", agent=None)
    assert "admin-only" in result


@patch.object(m, "SocialProvider")
def test_post_to_bluesky_declines_when_no_account_configured(
    mock_provider_cls: MagicMock,
) -> None:
    provider = mock_provider_cls.return_value
    provider.list_bluesky_accounts = AsyncMock(return_value=[])

    result = m.post_to_bluesky(text="hi", agent=ADMIN_AGENT)

    assert "No matching Bluesky account" in result
    provider.post_bluesky.assert_not_called()


@patch.object(m, "SocialProvider")
def test_post_to_bluesky_posts_to_matched_account(
    mock_provider_cls: MagicMock,
) -> None:
    provider = mock_provider_cls.return_value
    provider.list_bluesky_accounts = AsyncMock(return_value=_ACCOUNTS)
    provider.post_bluesky = AsyncMock()

    result = m.post_to_bluesky(
        text="hello", account_label="Alt", agent=ADMIN_AGENT
    )

    assert "Alt" in result
    provider.post_bluesky.assert_awaited_once_with(2, "hello")


def test_send_discord_message_declines_for_non_superuser() -> None:
    result = m.send_discord_message(text="hi", agent=NON_ADMIN_AGENT)
    assert "admin-only" in result


@patch.object(m, "SocialProvider")
def test_send_discord_message_declines_when_no_server_configured(
    mock_provider_cls: MagicMock,
) -> None:
    provider = mock_provider_cls.return_value
    provider.list_discord_servers = AsyncMock(return_value=[])

    result = m.send_discord_message(text="hi", agent=ADMIN_AGENT)

    assert "No matching Discord server" in result
    provider.send_discord_message.assert_not_called()


@patch.object(m, "SocialProvider")
def test_send_discord_message_sends_to_matched_server(
    mock_provider_cls: MagicMock,
) -> None:
    provider = mock_provider_cls.return_value
    provider.list_discord_servers = AsyncMock(return_value=_SERVERS)
    provider.send_discord_message = AsyncMock()

    result = m.send_discord_message(
        text="hello", channel_id="99", agent=ADMIN_AGENT
    )

    assert "capsize" in result
    provider.send_discord_message.assert_awaited_once_with(
        7, "hello", "99"
    )
