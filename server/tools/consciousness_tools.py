"""search_consciousness_papers — retrieve from the gradient corpus.

The corpus (Curlee 2026 "The Consciousness Gradient" + referenced
open-access papers: IIT 4.0, Tononi 2004, Chalmers 1995/2016, Levin
2019, Fields & Levin 2022, Fair 2009) is served by the
``gradient_interpreter`` HTTP sidecar — a separate local process, NOT
this container's LLM/embedding stack. This tool calls that sidecar's
``/api/search`` and returns citation-bearing excerpts for DIALOGUE to
answer from.

Scoped to the UwU system bot only (mirrors ``search_email_knowledge``).

Reachability: the sidecar runs on the host (or a sibling container),
never inside this container. Point ``GRADIENT_SIDECAR_URL`` at it —
e.g. ``http://host.docker.internal:8792`` when running under Docker
Compose with ``extra_hosts: ["host.docker.internal:host-gateway"]``.
"""

from __future__ import annotations

import os
from typing import Annotated

import requests
from airunner_engine.llm.core.tool_registry import ToolCategory, tool
from airunner_engine.settings import AIRUNNER_LOG_LEVEL
from airunner_engine.utils.application import get_logger

logger = get_logger(__name__, AIRUNNER_LOG_LEVEL)

_SIDECAR_DEFAULT_URL = "http://127.0.0.1:8792"
_SIDECAR_TIMEOUT = 30.0
_MAX_EXCERPT_CHARS = 900
_MAX_K = 8
_MIN_K = 1


def _sidecar_url() -> str:
    """Return the gradient sidecar base URL (env or default)."""
    raw = os.environ.get("GRADIENT_SIDECAR_URL", "").strip()
    return raw.rstrip("/") or _SIDECAR_DEFAULT_URL


def _is_omnipotent() -> bool:
    """True when the current chatbot is the system bot.

    Mirrors the framework's search_conversations/email helpers: this
    corpus is a general-knowledge resource owned by the system
    assistant, not by roleplay/companion chatbots.
    """
    try:
        from airunner_engine.database.models.chatbot import Chatbot
        from airunner_engine.knowledge_context import (
            get_knowledge_chatbot_id,
        )

        chatbot_id = get_knowledge_chatbot_id()
        if chatbot_id is None:
            return False
        bot = Chatbot.objects.get(chatbot_id)
        if bot is None:
            return False
        return bool(
            getattr(bot, "is_system_bot", False)
            and getattr(bot, "omnipotent_knowledge", False)
        )
    except Exception:
        return False


def _query_sidecar(query: str, k: int) -> dict:
    """POST one search to the gradient sidecar, returning JSON."""
    resp = requests.post(
        f"{_sidecar_url()}/api/search",
        json={"text": query, "k": k, "sources": []},
        timeout=_SIDECAR_TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()


def _truncate_excerpt(text: str) -> str:
    """Trim *text* to a sane token budget, ending on a word boundary."""
    if len(text) <= _MAX_EXCERPT_CHARS:
        return text
    cut = text[:_MAX_EXCERPT_CHARS].rsplit(" ", 1)[0]
    return f"{cut}…"


def _format_hits(data: dict) -> str:
    """Format sidecar hits into citation-bearing blocks."""
    hits = data.get("hits") or []
    if not hits:
        return "No matching sections found in the consciousness corpus."

    blocks = []
    for i, hit in enumerate(hits, 1):
        citation = hit.get("citation") or hit.get("id") or "?"
        source = hit.get("source_label") or hit.get("source") or "?"
        raw_text = (hit.get("text") or "").strip().replace("\n", " ")
        excerpt = _truncate_excerpt(raw_text)
        blocks.append(f"[{i}] {citation}\nSource: {source}\n{excerpt}")
    return "\n\n".join(blocks)


@tool(
    name="search_consciousness_papers",
    category=ToolCategory.RESEARCH,
    description=(
        "Search the consciousness corpus — Curlee 2026 'The"
        " Consciousness Gradient' plus referenced papers (IIT 4.0,"
        " Tononi 2004, Chalmers on panpsychism and the combination"
        " problem, Levin on the self). Use this when the user asks"
        " about qualia, consciousness, dual-aspect monism,"
        " panpsychism, integrated information theory (phi), the"
        " combination problem, free will vs determinism, substrate"
        " independence, or related philosophy of mind. Returns"
        " grounded excerpts, each with a paper citation."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=False,
    keywords=[
        "consciousness", "qualia", "dual-aspect", "panpsychism",
        "combination problem", "phi", "integrated information",
        "the consciousness gradient", "curlee", "free will",
        "determinism", "philosophy of mind", "chalmers", "tononi",
        "iit", "levin", "substrate independence", "hard problem",
    ],
    input_examples=[
        {"query": "what is the combination problem for panpsychism?"},
        {"query": "does Curlee argue consciousness is identical to qualia?"},
        {"query": "free will and determinism"},
    ],
)
def search_consciousness_papers(
    query: Annotated[
        str,
        "What to look up in the consciousness corpus — a question,"
        " claim, or term (e.g. 'combination problem', 'substrate"
        " independence', 'is consciousness identical to qualia?').",
    ],
    k: Annotated[
        int, "Number of excerpts to return (1-8; default 5)."
    ] = 5,
) -> str:
    """Query the gradient sidecar; return citation-headed excerpts."""
    if not query or not query.strip():
        return "Provide a query about the consciousness corpus to search."
    if not _is_omnipotent():
        return (
            "Consciousness-paper retrieval is only available to the"
            " system assistant, not this chatbot."
        )

    k_clamped = max(_MIN_K, min(int(k), _MAX_K))
    try:
        data = _query_sidecar(query.strip(), k_clamped)
    except Exception as exc:
        logger.warning(
            "search_consciousness_papers sidecar error: %s", exc
        )
        return (
            "The consciousness paper corpus is not reachable right"
            " now. Try again shortly."
        )
    return _format_hits(data)
