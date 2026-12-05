"""Checkpointer persistence via the typed engine client.

The engine path is strictly opt-in: ``UWUCHAT_ENGINE_BASE_URL``
empty (the default) keeps the legacy LangGraph checkpointer
path byte-identical. When configured, a probed capability
refusal or any transport failure returns ``None`` so the
caller falls back to legacy instead of failing mid-request.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from projects.uwuchat.server.engine_client.capabilities import (
    supports_checkpoint,
)
from projects.uwuchat.server.engine_client.client import (
    EngineUnavailable,
)
from projects.uwuchat.server.engine_client.dialogue import (
    make_client,
)

logger = logging.getLogger(__name__)


def try_engine_checkpoint_save(
    thread_id: str,
    checkpoint: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Save one checkpoint; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            checkpoint_save,
        )

        if not supports_checkpoint(client.capabilities()):
            return None
        raw = client.checkpoint_save(thread_id, checkpoint, metadata)
        if not raw:
            return None
        return checkpoint_save(raw)
    except EngineUnavailable as exc:
        logger.warning("Engine checkpoint fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine checkpoint fell back (%s)", type(exc).__name__)
        return None


def try_engine_checkpoint_load(
    thread_id: str,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Load one checkpoint; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            checkpoint_load,
        )

        if not supports_checkpoint(client.capabilities()):
            return None
        raw = client.checkpoint_load(thread_id)
        if not raw:
            return None
        return checkpoint_load(raw)
    except EngineUnavailable as exc:
        logger.warning("Engine checkpoint fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine checkpoint fell back (%s)", type(exc).__name__)
        return None


def try_engine_checkpoint_delete(
    thread_id: str,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Delete one thread checkpoint; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            checkpoint_clear,
        )

        if not supports_checkpoint(client.capabilities()):
            return None
        raw = client.checkpoint_clear(thread_id)
        if not raw:
            return None
        return checkpoint_clear(raw)
    except EngineUnavailable as exc:
        logger.warning("Engine checkpoint fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine checkpoint fell back (%s)", type(exc).__name__)
        return None


def try_engine_checkpoint_list(
    thread_id: str = "",
    thread_prefix: str = "",
    limit: int = 50,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """List checkpoints; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            checkpoint_list,
        )

        if not supports_checkpoint(client.capabilities()):
            return None
        raw = client.checkpoint_list(thread_id, thread_prefix, limit)
        if not raw:
            return None
        return checkpoint_list(raw)
    except EngineUnavailable as exc:
        logger.warning("Engine checkpoint fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine checkpoint fell back (%s)", type(exc).__name__)
        return None


def try_engine_checkpoint_versions(
    thread_id: str,
    limit: int = 50,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Version history for one thread; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            checkpoint_versions,
        )

        if not supports_checkpoint(client.capabilities()):
            return None
        raw = client.checkpoint_versions(thread_id, limit)
        if not raw:
            return None
        return checkpoint_versions(raw)
    except EngineUnavailable as exc:
        logger.warning("Engine checkpoint fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine checkpoint fell back (%s)", type(exc).__name__)
        return None


def try_engine_checkpoint_messages_serialize(
    messages: list[dict[str, Any]],
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Serialize messages; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            checkpoint_messages,
        )

        if not supports_checkpoint(client.capabilities()):
            return None
        raw = client.checkpoint_messages_serialize(messages)
        if not raw:
            return None
        return checkpoint_messages(raw)
    except EngineUnavailable as exc:
        logger.warning("Engine checkpoint fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine checkpoint fell back (%s)", type(exc).__name__)
        return None


def try_engine_checkpoint_messages_deserialize(
    messages: list[dict[str, Any]],
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Deserialize messages; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            checkpoint_messages,
        )

        if not supports_checkpoint(client.capabilities()):
            return None
        raw = client.checkpoint_messages_deserialize(messages)
        if not raw:
            return None
        return checkpoint_messages(raw)
    except EngineUnavailable as exc:
        logger.warning("Engine checkpoint fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine checkpoint fell back (%s)", type(exc).__name__)
        return None


__all__ = [
    "try_engine_checkpoint_delete",
    "try_engine_checkpoint_list",
    "try_engine_checkpoint_load",
    "try_engine_checkpoint_messages_deserialize",
    "try_engine_checkpoint_messages_serialize",
    "try_engine_checkpoint_save",
    "try_engine_checkpoint_versions",
]
