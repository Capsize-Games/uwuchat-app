"""Streaming PII restore via the typed engine client.

The engine path is strictly opt-in: ``UWUCHAT_ENGINE_BASE_URL``
empty (the default) keeps the legacy fork path byte-identical.
When configured, a probed capability refusal or any transport
failure returns ``None`` so the caller falls back to legacy
instead of failing mid-request.

Callers send the whole streamed chunk sequence plus the
placeholder to original vault in one call, so the engine can
buffer across chunk boundaries (a placeholder split across
chunks is never emitted half-restored).
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from projects.uwuchat.server.engine_client.capabilities import (
    supports_stream_pii,
)
from projects.uwuchat.server.engine_client.client import (
    EngineUnavailable,
)
from projects.uwuchat.server.engine_client.dialogue import (
    make_client,
)

logger = logging.getLogger(__name__)


def try_engine_stream_pii(
    chunks: list[str] | None = None,
    vault: dict[str, str] | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Restore vault placeholders; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            stream_pii,
        )

        if not supports_stream_pii(client.capabilities()):
            return None
        raw = client.stream_pii(chunks, vault)
        if not raw:
            return None
        return stream_pii(raw)
    except EngineUnavailable as exc:
        logger.warning(
            "Engine stream PII fell back (%s)", type(exc).__name__
        )
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning(
            "Engine stream PII fell back (%s)", type(exc).__name__
        )
        return None


__all__ = [
    "try_engine_stream_pii",
]
