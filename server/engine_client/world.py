"""World-tick scheduling via the typed engine client.

The engine path is strictly opt-in: ``UWUCHAT_ENGINE_BASE_URL``
empty (the default) keeps the legacy fork path byte-identical.
When configured, a probed capability refusal or any transport
failure returns ``None`` so the caller falls back to legacy
instead of failing mid-request.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from projects.uwuchat.server.engine_client.capabilities import (
    supports_world_tick,
)
from projects.uwuchat.server.engine_client.client import (
    EngineUnavailable,
)
from projects.uwuchat.server.engine_client.dialogue import (
    make_client,
)

logger = logging.getLogger(__name__)


def try_engine_world_tick(
    chatbots: list[dict[str, Any]] | None = None,
    tick_seconds: float | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Advance one world tick; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            world_tick,
        )

        if not supports_world_tick(client.capabilities()):
            return None
        raw = client.world_tick(
            chatbots, tick_seconds=tick_seconds
        )
        if not raw:
            return None
        return world_tick(raw)
    except EngineUnavailable as exc:
        logger.warning(
            "Engine world tick fell back (%s)", type(exc).__name__
        )
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning(
            "Engine world tick fell back (%s)", type(exc).__name__
        )
        return None


def try_engine_world_status(
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Report world-tick state; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            world_status,
        )

        if not supports_world_tick(client.capabilities()):
            return None
        raw = client.world_status()
        if not raw:
            return None
        return world_status(raw)
    except EngineUnavailable as exc:
        logger.warning(
            "Engine world status fell back (%s)",
            type(exc).__name__,
        )
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning(
            "Engine world status fell back (%s)",
            type(exc).__name__,
        )
        return None


def try_engine_world_schedule(
    chatbot_id: int,
    tier: str = "active",
    schedule_id: str = "",
    interval_seconds: float | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Register one scheduled update; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            world_schedule,
        )

        if not supports_world_tick(client.capabilities()):
            return None
        raw = client.world_schedule(
            chatbot_id,
            tier=tier,
            schedule_id=schedule_id,
            interval_seconds=interval_seconds,
        )
        if not raw:
            return None
        return world_schedule(raw)
    except EngineUnavailable as exc:
        logger.warning(
            "Engine world schedule fell back (%s)",
            type(exc).__name__,
        )
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning(
            "Engine world schedule fell back (%s)",
            type(exc).__name__,
        )
        return None


__all__ = [
    "try_engine_world_schedule",
    "try_engine_world_status",
    "try_engine_world_tick",
]
