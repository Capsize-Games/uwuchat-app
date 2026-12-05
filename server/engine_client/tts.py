"""TTS routing via the typed engine client.

The engine path is strictly opt-in: ``UWUCHAT_ENGINE_BASE_URL``
empty (the default) keeps the legacy path byte-identical.
When configured, a probed capability refusal or any transport
failure returns ``None`` so the caller falls back to legacy
instead of failing mid-request. Audio crosses the boundary
as base64 text; the engine serves raw WAV bytes.
"""

from __future__ import annotations

import logging

from projects.uwuchat.server.engine_client.capabilities import (
    supports_tts,
)
from projects.uwuchat.server.engine_client.client import (
    EngineUnavailable,
)
from projects.uwuchat.server.engine_client.dialogue import (
    make_client,
)

logger = logging.getLogger(__name__)


def try_engine_synthesis(
    text: str,
    voice: str = "",
    environ: dict[str, str] | None = None,
) -> str | None:
    """Try one TTS synthesis; ``None`` means legacy.

    Returns audio bytes as base64 text on success.
    """
    client = make_client(environ)
    if client is None:
        return None
    try:
        if not supports_tts(client.capabilities()):
            return None
        audio = client.synthesize(text, voice)
        return audio if audio else None
    except EngineUnavailable as exc:
        logger.warning("Engine TTS fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine TTS fell back (%s)", type(exc).__name__)
        return None


def list_engine_tts_voices(
    model_type: str = "",
    environ: dict[str, str] | None = None,
) -> list[str] | None:
    """List engine TTS voice ids; ``None`` means legacy/unknown."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        if not supports_tts(client.capabilities()):
            return None
        return client.tts_voices(model_type)
    except EngineUnavailable as exc:
        logger.warning("Engine TTS voices fell back (%s)",
                       type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine TTS voices fell back (%s)",
                       type(exc).__name__)
        return None


__all__ = [
    "list_engine_tts_voices",
    "try_engine_synthesis",
]
