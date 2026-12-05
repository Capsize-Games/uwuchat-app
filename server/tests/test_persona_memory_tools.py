"""Unit tests for persona_remember_fact / persona_recall_facts.

Scoping must never be influenced by an LLM-suppliable argument - these
tests exist mainly to pin that down, not just to check happy-path
output.
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp

from projects.uwuchat.server.tools import persona_memory_tools as m

AGENT = SimpleNamespace(
    chatbot=SimpleNamespace(
        id=5, identity_core="A helpful robot.", bot_personality="Warm."
    ),
    user=SimpleNamespace(id=9),
)


def _response_error(status: int) -> aiohttp.ClientResponseError:
    return aiohttp.ClientResponseError(
        request_info=MagicMock(), history=(), status=status
    )


def test_scope_keys_returns_none_without_agent() -> None:
    assert m._scope_keys(None) is None


@patch.object(m, "get_account_id", return_value=3)
def test_scope_keys_namespaces_by_account_chatbot_user(
    _mock_account: MagicMock,
) -> None:
    assert m._scope_keys(AGENT) == (
        "uwuchat-3-5",
        "uwuchat:3:5:9",
    )


@patch.object(m, "get_account_id", return_value=None)
def test_scope_keys_returns_none_without_account(
    _mock_account: MagicMock,
) -> None:
    assert m._scope_keys(AGENT) is None


def test_remember_fact_declines_without_agent() -> None:
    assert "session" in m.persona_remember_fact(fact="likes tea", agent=None)


@patch.object(m, "get_account_id", return_value=3)
@patch.object(m, "PersonaProvider")
def test_remember_fact_ensures_persona_then_stores(
    mock_provider_cls: MagicMock, _mock_account: MagicMock
) -> None:
    provider = mock_provider_cls.return_value
    provider.ensure_persona = AsyncMock()
    provider.remember = AsyncMock()

    result = m.persona_remember_fact(fact="likes tea", agent=AGENT)

    assert result == "Remembered."
    provider.ensure_persona.assert_awaited_once()
    ensure_args = provider.ensure_persona.await_args.args
    assert ensure_args[0] == "uwuchat-3-5"
    provider.remember.assert_awaited_once_with(
        "uwuchat-3-5", "uwuchat:3:5:9", "likes tea"
    )


def test_recall_facts_declines_without_agent() -> None:
    assert "session" in m.persona_recall_facts(agent=None)


@patch.object(m, "get_account_id", return_value=3)
@patch.object(m, "PersonaProvider")
def test_recall_facts_formats_stored_facts(
    mock_provider_cls: MagicMock, _mock_account: MagicMock
) -> None:
    provider = mock_provider_cls.return_value
    provider.recall = AsyncMock(
        return_value=[{"fact_text": "likes tea"}, {"fact_text": "in NYC"}]
    )

    result = m.persona_recall_facts(agent=AGENT)

    assert result == "- likes tea\n- in NYC"


@patch.object(m, "get_account_id", return_value=3)
@patch.object(m, "PersonaProvider")
def test_recall_facts_handles_no_persona_yet(
    mock_provider_cls: MagicMock, _mock_account: MagicMock
) -> None:
    provider = mock_provider_cls.return_value
    provider.recall = AsyncMock(side_effect=_response_error(404))

    result = m.persona_recall_facts(agent=AGENT)

    assert result == "No facts remembered yet."
