"""STT routing via the typed engine client.

The engine path is strictly opt-in: ``UWUCHAT_ENGINE_BASE_URL``
empty (the default) keeps the legacy path byte-identical.
When configured, a probed capability refusal or any transport
failure returns ``None`` so the caller falls back to legacy
instead of failing mid-request.
"""

from __future__ import annotations

import logging

from projects.uwuchat.server.engine_client.capabilities import (
    supports_stt,
)
from projects.uwuchat.server.engine_client.client import (
    EngineUnavailable,
)
from projects.uwuchat.server.engine_client.dialogue import (
    make_client,
)

logger = logging.getLogger(__name__)


def try_engine_transcription(
    audio_b64: str,
    environ: dict[str, str] | None = None,
    filename: str = "audio.wav",
    content_type: str = "audio/wav",
) -> str | None:
    """Try one STT transcription; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        if not supports_stt(client.capabilities()):
            return None
        text = client.transcribe(audio_b64, filename, content_type)
        return text if text else None
    except EngineUnavailable as exc:
        logger.warning("Engine STT fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine STT fell back (%s)", type(exc).__name__)
        return None


def list_engine_stt_models(
    environ: dict[str, str] | None = None,
) -> list[str] | None:
    """List engine STT models; ``None`` means legacy/unknown."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.capabilities import (
            supports_model_management,
        )

        caps = client.capabilities()
        if not supports_stt(caps) and not supports_model_management(
            caps
        ):
            return None
        return client.stt_models()
    except EngineUnavailable as exc:
        logger.warning("Engine STT models fell back (%s)",
                       type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine STT models fell back (%s)",
                       type(exc).__name__)
        return None


__all__ = [
    "list_engine_stt_models",
    "try_engine_transcription",
]
