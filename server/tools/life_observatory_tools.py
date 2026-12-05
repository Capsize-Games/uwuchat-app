"""Read-only UwUChat tools for the private life observatory.

The local knowledge gateway owns policy and storage. These tools only expose
the allow-listed read and draft-generation operations to the system assistant.
"""

from __future__ import annotations

import json
from typing import Annotated, Any

import requests
from airunner_engine.llm.core.tool_registry import ToolCategory, tool
from airunner_engine.settings import AIRUNNER_LOG_LEVEL
from airunner_engine.utils.application import get_logger

from projects.uwuchat.server.private_context_policy import (
    private_inference_enabled,
)
from projects.uwuchat.server.tools.world_knowledge_tools import (
    _call_gateway,
    _is_omnipotent,
)

logger = get_logger(__name__, AIRUNNER_LOG_LEVEL)


def _private_access_denied() -> str:
    return (
        "Private life-observatory retrieval is only available to the system "
        "assistant in explicitly enabled local-inference mode."
    )


def _call(name: str, arguments: dict[str, Any], failure: str) -> str:
    if not _is_omnipotent() or not private_inference_enabled():
        return _private_access_denied()
    try:
        value = _call_gateway(name, arguments)
    except (requests.RequestException, ValueError) as exc:
        logger.warning("life observatory gateway error: %s", exc)
        return failure
    return json.dumps(value, indent=2, default=str)


@tool(
    name="get_life_timeline",
    category=ToolCategory.KNOWLEDGE,
    description=(
        "Read private, provenance-bearing life-timeline events for an optional "
        "date range. Treat event summaries as observations or derived metrics "
        "according to their status; do not invent missing life events."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=False,
    keywords=["timeline", "life", "milestone", "journal", "history"],
)
def get_life_timeline(
    start: Annotated[str, "Optional inclusive ISO date, such as 2026-01-01."] = "",
    end: Annotated[str, "Optional inclusive ISO date, such as 2026-01-31."] = "",
    event_types: Annotated[
        str,
        "Optional comma-separated event types, such as milestone,learning.",
    ] = "",
    k: Annotated[int, "Maximum number of events to return, from 1 to 100."] = 50,
) -> str:
    """Return private timeline events without exposing database paths."""
    kinds = [item.strip() for item in event_types.split(",") if item.strip()]
    return _call(
        "get_life_timeline",
        {
            "start": start.strip() or None,
            "end": end.strip() or None,
            "event_types": kinds or None,
            "limit": max(1, min(int(k), 100)),
        },
        "The private life timeline is not reachable right now.",
    )


@tool(
    name="search_life_timeline",
    category=ToolCategory.KNOWLEDGE,
    description=(
        "Search private timeline event titles, summaries, and tags. Use this "
        "for targeted recall before asking for a broader period."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=True,
    keywords=["timeline", "memory", "milestone", "project", "history"],
)
def search_life_timeline(
    query: Annotated[str, "Terms to search in private timeline events."],
    k: Annotated[int, "Maximum number of events to return, from 1 to 50."] = 10,
) -> str:
    """Search private timeline events."""
    if not query.strip():
        return "Provide timeline search terms."
    return _call(
        "search_life_timeline",
        {"query": query.strip(), "limit": max(1, min(int(k), 50))},
        "The private life timeline is not reachable right now.",
    )


@tool(
    name="get_daily_activity",
    category=ToolCategory.KNOWLEDGE,
    description=(
        "Return chart-ready daily event counts and metric totals for a private "
        "date range, such as daily code activity."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=True,
    keywords=["activity", "chart", "commits", "timeline", "trend"],
)
def get_daily_activity(
    start: Annotated[str, "Inclusive ISO start date."],
    end: Annotated[str, "Inclusive ISO end date."],
    event_type: Annotated[str, "Optional event type filter."] = "",
) -> str:
    """Return daily private activity data."""
    return _call(
        "get_daily_activity",
        {"start": start, "end": end, "event_type": event_type.strip() or None},
        "Daily private activity is not reachable right now.",
    )


@tool(
    name="compare_life_periods",
    category=ToolCategory.KNOWLEDGE,
    description=(
        "Compare descriptive private timeline counts between two periods. "
        "The result does not establish causality."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=True,
    keywords=["compare", "timeline", "period", "trend", "milestone"],
)
def compare_life_periods(
    first_start: Annotated[str, "First inclusive ISO start date."],
    first_end: Annotated[str, "First inclusive ISO end date."],
    second_start: Annotated[str, "Second inclusive ISO start date."],
    second_end: Annotated[str, "Second inclusive ISO end date."],
) -> str:
    """Return a descriptive, non-causal period comparison."""
    return _call(
        "compare_life_periods",
        {
            "first_start": first_start,
            "first_end": first_end,
            "second_start": second_start,
            "second_end": second_end,
        },
        "Private period comparison is not reachable right now.",
    )


@tool(
    name="generate_journal_draft",
    category=ToolCategory.KNOWLEDGE,
    description=(
        "Generate a private, source-preserving journal draft from recorded "
        "timeline events. This is draft material, not an established narrative."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=True,
    keywords=["journal", "timeline", "reflection", "daily", "weekly"],
)
def generate_journal_draft(
    start: Annotated[str, "Inclusive ISO start date."],
    end: Annotated[str, "Inclusive ISO end date."],
) -> str:
    """Generate a private deterministic journal draft."""
    return _call(
        "generate_journal_draft",
        {"start": start, "end": end},
        "A private journal draft could not be generated right now.",
    )


@tool(
    name="list_journal_entries",
    category=ToolCategory.KNOWLEDGE,
    description="List recent private automated journal drafts for review.",
    return_direct=False,
    requires_api=False,
    defer_loading=True,
    keywords=["journal", "draft", "memory", "review"],
)
def list_journal_entries(
    k: Annotated[int, "Maximum number of drafts to return, from 1 to 20."] = 10,
) -> str:
    """List private journal drafts."""
    return _call(
        "list_journal_entries",
        {"limit": max(1, min(int(k), 20))},
        "Private journal drafts are not reachable right now.",
    )


@tool(
    name="search_source_metadata",
    category=ToolCategory.KNOWLEDGE,
    description=(
        "Search normalized metadata for explicitly cataloged local sources. "
        "This returns descriptors, not source contents."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=True,
    keywords=["metadata", "files", "creations", "timeline", "catalog"],
)
def search_source_metadata(
    query: Annotated[str, "A filename, type, label, or metadata term."],
    k: Annotated[int, "Maximum number of metadata records to return."] = 20,
    scope: Annotated[str, "Optional privacy scope filter."] = "",
) -> str:
    """Search private source metadata without returning file contents."""
    if not query.strip():
        return "Provide a metadata search term."
    return _call(
        "search_source_metadata",
        {
            "query": query.strip(),
            "limit": max(1, min(int(k), 100)),
            "scope": scope.strip() or None,
        },
        "The local metadata catalog is not reachable right now.",
    )


@tool(
    name="search_personal_knowledge",
    category=ToolCategory.KNOWLEDGE,
    description=(
        "Search approved, provenance-bearing personal knowledge records. "
        "Retracted records are excluded; do not treat absence as proof that "
        "an event or fact never existed."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=True,
    keywords=["memory", "knowledge", "facts", "timeline", "recall"],
)
def search_personal_knowledge(
    query: Annotated[str, "Terms to search in approved personal records."],
    k: Annotated[int, "Maximum number of records to return, from 1 to 50."] = 10,
    scope: Annotated[str, "Optional privacy scope filter."] = "",
) -> str:
    """Search approved personal records through the local gateway."""
    if not query.strip():
        return "Provide personal-knowledge search terms."
    return _call(
        "search_personal_knowledge",
        {
            "query": query.strip(),
            "limit": max(1, min(int(k), 50)),
            "scope": scope.strip() or None,
        },
        "Personal knowledge is not reachable right now.",
    )


@tool(
    name="search_private_creation_knowledge",
    category=ToolCategory.KNOWLEDGE,
    description=(
        "Search parsed private creative artifacts through the explicitly "
        "enabled local connector. Use only when the user asks about their "
        "own creations; this is not general personal-memory search."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=True,
    keywords=["creations", "writing", "art", "story", "design"],
)
def search_private_creation_knowledge(
    query: Annotated[str, "Terms from a private creative artifact."],
    k: Annotated[int, "Maximum number of creation records to return."] = 10,
) -> str:
    """Search explicitly enabled, local private-creation records."""
    if not query.strip():
        return "Provide creation-search terms."
    return _call(
        "search_private_creation_knowledge",
        {"query": query.strip(), "limit": max(1, min(int(k), 50))},
        "Private creation knowledge is not reachable or is disabled.",
    )


@tool(
    name="search_private_health_knowledge",
    category=ToolCategory.KNOWLEDGE,
    description=(
        "Search sanitized private-health findings through the explicitly "
        "enabled local connector for cited research review. This is not a "
        "diagnostic or treatment tool; do not replace clinical advice."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=True,
    keywords=["health", "genetics", "research", "findings", "citations"],
)
def search_private_health_knowledge(
    query: Annotated[str, "Terms from a sanitized private-health finding."],
    k: Annotated[int, "Maximum number of findings to return."] = 10,
) -> str:
    """Search explicitly enabled local sanitized health findings."""
    if not query.strip():
        return "Provide health-research terms."
    return _call(
        "search_private_health_knowledge",
        {"query": query.strip(), "limit": max(1, min(int(k), 50))},
        "Private health research is not reachable or is disabled.",
    )


@tool(
    name="list_private_knowledge_changes",
    category=ToolCategory.KNOWLEDGE,
    description=(
        "Read the cursor-based private-self knowledge change feed for an "
        "explicitly authorized local synchronization consumer. The feed "
        "includes corrections and retractions; it is not automatic prompt "
        "context or blended AgentMemory."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=True,
    keywords=["memory", "sync", "retraction", "changes", "cursor"],
)
def list_private_knowledge_changes(
    cursor: Annotated[int, "Replay cursor returned by the previous call."] = 0,
    k: Annotated[int, "Maximum number of changes to return, from 1 to 100."] = 50,
) -> str:
    """Read the explicitly enabled private-self synchronization feed."""
    if cursor < 0:
        return "The private knowledge change-feed cursor must not be negative."
    return _call(
        "list_private_knowledge_changes",
        {
            "cursor": int(cursor),
            "limit": max(1, min(int(k), 100)),
        },
        "The private knowledge change feed is not reachable or is disabled.",
    )


@tool(
    name="propose_personal_memory",
    category=ToolCategory.KNOWLEDGE,
    description=(
        "Submit a candidate personal memory for operator review. This creates "
        "a pending proposal only; it does not make the memory durable."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=True,
    keywords=["memory", "remember", "proposal", "fact", "recall"],
)
def propose_personal_memory(
    content: Annotated[str, "The candidate fact or observation to review."],
    subject: Annotated[str, "The subject identifier, usually person:joe."] = "person:joe",
    source: Annotated[str, "A source label such as conversation:current."] = "uwuchat:conversation",
) -> str:
    """Create a reviewable memory proposal without bypassing approval."""
    if not content.strip():
        return "Provide the candidate memory content."
    if not subject.strip() or not source.strip():
        return "A subject and source label are required."
    return _call(
        "propose_personal_memory",
        {
            "content": content.strip(),
            "subject": subject.strip(),
            "source": source.strip(),
        },
        "A personal-memory proposal could not be created right now.",
    )
