"""LLM tools wrapping capsize-persona's memory, scoped to the current
chatbot + tenant so neither the LLM nor a crafted user message can
read or write another tenant's or another chatbot's memory.

Identity (persona_name, conversation_key) is always derived from
request-resolved context (`agent.chatbot`, `agent.user`,
`get_account_id()`) - never from an LLM-suppliable argument. See the
"Wire uwuchat's chat pipeline to the persona tools" plan for why.
"""

from __future__ import annotations

from typing import Annotated, Any

import aiohttp
from airunner_engine.data.tenant import get_account_id
from airunner_engine.llm.core.tool_registry import ToolCategory, tool

from extensions.persona.server.provider import PersonaProvider, run_async
from projects.uwuchat_hosted.server.capsize_identity.persona_identity import (
    canonical_persona_name,
)

_UNSCOPED_ERROR = (
    "I couldn't reach my memory - something's off with my session. "
    "Can we try again?"
)


def _scope_keys(agent: Any) -> tuple[str, str] | None:
    chatbot = getattr(agent, "chatbot", None) if agent else None
    user = getattr(agent, "user", None) if agent else None
    account_id = get_account_id()
    chatbot_id = getattr(chatbot, "id", None)
    user_id = getattr(user, "id", None)
    if not chatbot_id or not user_id or not account_id:
        return None
    persona_name = canonical_persona_name(account_id, chatbot_id)
    conversation_key = f"uwuchat:{account_id}:{chatbot_id}:{user_id}"
    return persona_name, conversation_key


def _chatbot_voice(agent: Any) -> tuple[str, list[str]]:
    """Seed a new persona from the chatbot's own identity, not a
    meaningless placeholder - see `ensure_persona`'s docstring.
    """
    chatbot = getattr(agent, "chatbot", None) if agent else None
    identity = getattr(chatbot, "identity_core", None) or ""
    personality = getattr(chatbot, "bot_personality", None) or ""
    style_guide = (
        f"{identity}\n\n{personality}".strip()
        or "A friendly conversational assistant."
    )
    return style_guide, [style_guide[:200]]


@tool(
    name="persona_remember_fact",
    category=ToolCategory.KNOWLEDGE,
    description=(
        "Remember a durable fact about this conversation, shared with "
        "this chatbot's persona across every service it talks through "
        "(not just uwuchat)."
    ),
    return_direct=False,
    requires_agent=True,
    defer_loading=True,
    keywords=["remember", "memory", "persona", "fact"],
    input_examples=[{"fact": "prefers to be called Al"}],
)
def persona_remember_fact(
    fact: Annotated[str, "The durable fact to remember."],
    agent: Any = None,
) -> str:
    """Store a fact in the chatbot's shared cross-service memory."""
    scope = _scope_keys(agent)
    if scope is None:
        return _UNSCOPED_ERROR
    persona_name, conversation_key = scope
    provider = PersonaProvider()
    style_guide, exemplars = _chatbot_voice(agent)
    run_async(
        provider.ensure_persona(persona_name, style_guide, exemplars)
    )
    run_async(provider.remember(persona_name, conversation_key, fact))
    return "Remembered."


@tool(
    name="persona_recall_facts",
    category=ToolCategory.KNOWLEDGE,
    description=(
        "List the durable facts remembered about this conversation, "
        "shared across every service this chatbot's persona talks "
        "through (not just uwuchat)."
    ),
    return_direct=False,
    requires_agent=True,
    defer_loading=True,
    keywords=["recall", "memory", "persona", "fact"],
)
def persona_recall_facts(agent: Any = None) -> str:
    """List facts remembered about this conversation."""
    scope = _scope_keys(agent)
    if scope is None:
        return _UNSCOPED_ERROR
    persona_name, conversation_key = scope
    provider = PersonaProvider()
    try:
        facts = run_async(provider.recall(persona_name, conversation_key))
    except aiohttp.ClientResponseError as exc:
        if exc.status != 404:
            raise
        return "No facts remembered yet."
    if not facts:
        return "No facts remembered yet."
    return "\n".join(f"- {f['fact_text']}" for f in facts)
