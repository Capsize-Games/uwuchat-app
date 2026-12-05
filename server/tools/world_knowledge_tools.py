"""Read-only access to the local Capsize public research corpus.

Set ``CAPSIZE_KNOWLEDGE_GATEWAY_URL`` to the loopback or host address of the
knowledge gateway. The integration is intentionally read-only and scoped to
the system assistant.
"""

from __future__ import annotations

import os
from typing import Annotated, Any

import requests
from airunner_engine.llm.core.tool_registry import ToolCategory, tool
from airunner_engine.settings import AIRUNNER_LOG_LEVEL
from airunner_engine.utils.application import get_logger

logger = get_logger(__name__, AIRUNNER_LOG_LEVEL)

_DEFAULT_GATEWAY = "http://127.0.0.1:8790"
_TIMEOUT_SECONDS = 20.0
_MAX_K = 10


def _gateway_url() -> str:
    """Return the configured local knowledge gateway URL."""
    raw = os.environ.get("CAPSIZE_KNOWLEDGE_GATEWAY_URL", "")
    return (raw.strip() or _DEFAULT_GATEWAY).rstrip("/")


def _is_omnipotent() -> bool:
    """Limit the shared world corpus to the system assistant."""
    try:
        from airunner_engine.database.models.chatbot import Chatbot
        from airunner_engine.knowledge_context import get_knowledge_chatbot_id

        chatbot_id = get_knowledge_chatbot_id()
        if chatbot_id is None:
            return False
        bot = Chatbot.objects.get(chatbot_id)
        return bool(
            bot
            and getattr(bot, "is_system_bot", False)
            and getattr(bot, "omnipotent_knowledge", False)
        )
    except (ImportError, AttributeError, TypeError):
        return False


def _call_gateway(
    name: str,
    arguments: dict[str, Any],
    timeout: float = _TIMEOUT_SECONDS,
) -> Any:
    response = requests.post(
        f"{_gateway_url()}/tools/{name}",
        json=arguments,
        timeout=timeout,
    )
    response.raise_for_status()
    value = response.json()
    if not isinstance(value, dict) or "result" not in value:
        raise ValueError("knowledge gateway returned an invalid response")
    return value["result"]


def _format_hits(data: dict[str, Any]) -> str:
    hits = data.get("hits") or []
    if not hits:
        return "No matching public research sections found."
    blocks = []
    for index, hit in enumerate(hits, 1):
        title = hit.get("title") or "Untitled source"
        citation = hit.get("doi") or f"paper {hit.get('paper_id', '?')}"
        chunk_id = hit.get("chunk_id", hit.get("id", "?"))
        status = hit.get("review_status") or "unknown review status"
        if hit.get("is_retracted"):
            status = f"{status}; retracted"
        text = " ".join((hit.get("text") or "").split())
        blocks.append(
            f"[{index}] {title}\n"
            f"Citation: {citation}\n"
            f"Chunk: {chunk_id}; status: {status}\n{text}"
        )
    return "\n\n".join(blocks)


@tool(
    name="search_world_knowledge",
    category=ToolCategory.RESEARCH,
    description=(
        "Search the local public research corpus for evidence. Results include "
        "chunk identifiers and citation metadata. Use this before making a "
        "research claim; do not treat candidate connections as established facts."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=False,
    keywords=["research", "paper", "evidence", "study", "source", "cite"],
    input_examples=[{"query": "evidence about sleep and memory"}],
)
def search_world_knowledge(
    query: Annotated[str, "A research question or set of terms."],
    k: Annotated[int, "Number of results to return, from 1 to 10."] = 5,
) -> str:
    """Search the public corpus and preserve citation-bearing output."""
    if not _is_omnipotent():
        return "Public research retrieval is only available to the system assistant."
    if not query.strip():
        return "Provide a research question or search terms."
    try:
        data = _call_gateway(
            "search_world_knowledge",
            {"query": query.strip(), "limit": max(1, min(int(k), _MAX_K))},
        )
    except (requests.RequestException, ValueError) as exc:
        logger.warning("world knowledge gateway error: %s", exc)
        return "The public research corpus is not reachable right now."
    return _format_hits(data)


@tool(
    name="fetch_world_chunk",
    category=ToolCategory.RESEARCH,
    description=(
        "Fetch one cited chunk from the local public research corpus by its "
        "chunk id. Use this to inspect evidence behind a search result."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=True,
    keywords=["research", "paper", "evidence", "citation", "source"],
)
def fetch_world_chunk(
    chunk_id: Annotated[int, "The chunk id returned by search_world_knowledge."],
) -> str:
    """Fetch one public chunk for citation inspection."""
    if not _is_omnipotent():
        return "Public research retrieval is only available to the system assistant."
    try:
        data = _call_gateway("fetch_world_chunk", {"chunk_id": int(chunk_id)})
    except (requests.RequestException, ValueError) as exc:
        logger.warning("world knowledge chunk error: %s", exc)
        return "That research chunk is not available right now."
    return _format_hits({"hits": [data]})


@tool(
    name="search_my_projects",
    category=ToolCategory.KNOWLEDGE,
    description=(
        "Search explicitly indexed local project documentation. Use this "
        "to recall project goals, decisions, status, and implementation "
        "notes. Results identify their source documents."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=False,
    keywords=["project", "plan", "status", "decision", "documentation"],
    input_examples=[{"query": "what is the next step for the memory system?"}],
)
def search_my_projects(
    query: Annotated[str, "A question or terms from project documentation."],
    k: Annotated[int, "Number of documents to return, from 1 to 10."] = 5,
) -> str:
    """Search local project documentation through the gateway."""
    if not _is_omnipotent():
        return "Local project retrieval is only available to the system assistant."
    if not query.strip():
        return "Provide a project question or search terms."
    try:
        results = _call_gateway(
            "search_my_projects",
            {"query": query.strip(), "limit": max(1, min(int(k), _MAX_K))},
        )
    except (requests.RequestException, ValueError) as exc:
        logger.warning("project knowledge gateway error: %s", exc)
        return "The local project index is not reachable right now."
    if not results:
        return "No matching project documentation found."
    return "\n\n".join(
        f"[{item['source_id']}] {item['title']}\n{item['snippet']}"
        for item in results
    )


@tool(
    name="fetch_my_project_document",
    category=ToolCategory.KNOWLEDGE,
    description=(
        "Fetch one explicitly indexed local project document by the source "
        "id returned from search_my_projects."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=True,
    keywords=["project", "documentation", "plan", "source"],
)
def fetch_my_project_document(
    source_id: Annotated[str, "The source id returned by project search."],
) -> str:
    """Fetch one local project document without exposing its filesystem path."""
    if not _is_omnipotent():
        return "Local project retrieval is only available to the system assistant."
    try:
        document = _call_gateway(
            "fetch_my_project_document", {"source_id": source_id}
        )
    except (requests.RequestException, ValueError) as exc:
        logger.warning("project document gateway error: %s", exc)
        return "That project document is not available right now."
    return (
        f"{document.get('title', 'Project document')}\n"
        f"Source id: {document.get('source_id', source_id)}\n\n"
        f"{document.get('content', '')}"
    )
