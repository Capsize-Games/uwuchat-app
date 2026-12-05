"""Cheap-stage tool execution via the typed engine client.

The engine path is strictly opt-in: ``UWUCHAT_ENGINE_BASE_URL``
empty (the default) keeps the legacy ``ToolManager`` path
byte-identical. When configured, a probed capability refusal
or any transport failure returns ``None`` so the caller falls
back to legacy instead of failing mid-conversation.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from projects.uwuchat.server.engine_client.capabilities import (
    supports_tool_execution,
)
from projects.uwuchat.server.engine_client.client import (
    EngineUnavailable,
)
from projects.uwuchat.server.engine_client.dialogue import (
    make_client,
)

logger = logging.getLogger(__name__)


def try_engine_tool_execute(
    prompt: str,
    categories: list[str] | None = None,
    bound_tools: list[str] | None = None,
    conversation_id: int | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Run the cheap-stage tool loop; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            tool_result,
        )

        if not supports_tool_execution(client.capabilities()):
            return None
        raw = client.tool_execute(
            prompt,
            categories=categories,
            bound_tools=bound_tools,
            conversation_id=conversation_id,
        )
        if not raw:
            return None
        return tool_result(raw)
    except EngineUnavailable as exc:
        logger.warning("Engine tool fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break chat on engine path
        logger.warning("Engine tool fell back (%s)", type(exc).__name__)
        return None


def list_engine_tool_categories(
    environ: Mapping[str, str] | None = None,
) -> dict[str, list[str]] | None:
    """List engine tool categories; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            categories,
        )

        if not supports_tool_execution(client.capabilities()):
            return None
        return categories(client.tool_categories())
    except EngineUnavailable as exc:
        logger.warning("Engine tools fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break chat on engine path
        logger.warning("Engine tools fell back (%s)", type(exc).__name__)
        return None


__all__ = [
    "list_engine_tool_categories",
    "try_engine_tool_execute",
]
