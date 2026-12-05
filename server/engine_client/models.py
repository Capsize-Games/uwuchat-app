"""Model-management reads via the typed engine client.

The engine path is strictly opt-in: ``UWUCHAT_ENGINE_BASE_URL``
empty (the default) keeps the legacy path byte-identical.
Only read-only catalog calls get ``try_`` wrappers here.
Load/unload stay explicit :class:`EngineClient` methods with
no environment wrapper: mutating engine state must never
happen as a side effect of a read-only fallback probe.
"""

from __future__ import annotations

import logging

from projects.uwuchat.server.engine_client.capabilities import (
    supports_model_management,
)
from projects.uwuchat.server.engine_client.client import (
    EngineUnavailable,
)
from projects.uwuchat.server.engine_client.dialogue import (
    make_client,
)

logger = logging.getLogger(__name__)


def list_engine_llm_models(
    environ: dict[str, str] | None = None,
) -> list[str] | None:
    """List engine LLM model ids; ``None`` means legacy/unknown."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        if not supports_model_management(client.capabilities()):
            return None
        return client.llm_models()
    except EngineUnavailable as exc:
        logger.warning("Engine LLM models fell back (%s)",
                       type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine LLM models fell back (%s)",
                       type(exc).__name__)
        return None


__all__ = [
    "list_engine_llm_models",
]
