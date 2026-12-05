"""Per-turn bridge via the typed engine client.

The engine path is strictly opt-in: ``UWUCHAT_ENGINE_BASE_URL``
empty (the default) keeps the legacy bridge path
byte-identical. When configured, a probed capability
refusal or any transport failure returns ``None`` so the
caller falls back to legacy instead of failing mid-request.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from projects.uwuchat.server.engine_client.capabilities import (
    supports_turn_bridge,
)
from projects.uwuchat.server.engine_client.client import (
    EngineUnavailable,
)
from projects.uwuchat.server.engine_client.dialogue import (
    make_client,
)

logger = logging.getLogger(__name__)


def try_engine_turn_accumulate(
    role: str,
    content: str,
    thread_id: str = "",
    conversation_id: int | None = None,
    metadata: dict[str, Any] | None = None,
    concern: str | None = None,
    voice: str | None = None,
    events: list[dict[str, Any]] | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Append one turn; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            turn_accumulate,
        )

        if not supports_turn_bridge(client.capabilities()):
            return None
        raw = client.turn_accumulate(
            role,
            content,
            thread_id=thread_id,
            conversation_id=conversation_id,
            metadata=metadata,
            concern=concern,
            voice=voice,
            events=events,
        )
        if not raw:
            return None
        return turn_accumulate(raw)
    except EngineUnavailable as exc:
        logger.warning("Engine turn fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine turn fell back (%s)", type(exc).__name__)
        return None


def try_engine_turn_retrieve(
    query: str,
    thread_id: str = "",
    conversation_id: int | None = None,
    limit: int = 3,
    mode: str = "lexical",
    min_score: float = 0.0,
    include_bridge_state: bool = False,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Retrieve ranked turns; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            turn_retrieve,
        )

        if not supports_turn_bridge(client.capabilities()):
            return None
        raw = client.turn_retrieve(
            query,
            thread_id=thread_id,
            conversation_id=conversation_id,
            limit=limit,
            mode=mode,
            min_score=min_score,
            include_bridge_state=include_bridge_state,
        )
        if not raw:
            return None
        return turn_retrieve(raw)
    except EngineUnavailable as exc:
        logger.warning("Engine turn fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine turn fell back (%s)", type(exc).__name__)
        return None


__all__ = [
    "try_engine_turn_accumulate",
    "try_engine_turn_retrieve",
]
