"""DIALOGUE routing via the typed engine client.

The engine path is strictly opt-in: ``UWUCHAT_ENGINE_BASE_URL``
empty (the default) keeps the legacy ``DirectLLMClient`` path
byte-identical. When configured, a probed capability refusal
or any transport failure returns ``None`` so the caller falls
back to legacy instead of failing mid-conversation.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping
from typing import Any

from projects.uwuchat.server.engine_client.capabilities import (
    supports_dialogue,
)
from projects.uwuchat.server.engine_client.client import (
    EngineClient,
    EngineUnavailable,
)

logger = logging.getLogger(__name__)

ENGINE_BASE_URL_ENV = "UWUCHAT_ENGINE_BASE_URL"
ENGINE_API_KEY_ENV = "UWUCHAT_ENGINE_API_KEY"


def engine_dialogue_enabled(
    environ: Mapping[str, str] | None = None,
) -> bool:
    """Return whether an engine base URL is configured."""
    env = os.environ if environ is None else environ
    return bool(str(env.get(ENGINE_BASE_URL_ENV, "")).strip())


def make_client(
    environ: Mapping[str, str] | None = None,
) -> EngineClient | None:
    """Build the engine client, or ``None`` when disabled."""
    env = os.environ if environ is None else environ
    base_url = str(env.get(ENGINE_BASE_URL_ENV, "")).strip()
    if not base_url:
        return None
    key = str(env.get(ENGINE_API_KEY_ENV, "")).strip()
    return EngineClient(base_url=base_url, api_key=key)


def try_engine_completion(
    messages: list[dict[str, str]],
    model: str = "",
    environ: Mapping[str, str] | None = None,
) -> str | None:
    """Try one DIALOGUE completion; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        if not supports_dialogue(client.capabilities()):
            return None
        return client.completion(messages, model)
    except EngineUnavailable as exc:
        logger.warning("Engine dialogue fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break chat on engine path
        logger.warning("Engine dialogue fell back (%s)", type(exc).__name__)
        return None


def try_engine_dialogue(
    messages: list[dict[str, str]] | None = None,
    prompt: str = "",
    model: str = "",
    environ: Mapping[str, str] | None = None,
) -> str | None:
    """Try one single-turn dialogue; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            dialogue_text,
        )

        if not supports_dialogue(client.capabilities()):
            return None
        data = client.dialogue(
            messages=messages, prompt=prompt, model=model
        )
        text = dialogue_text(data)
        return text if text else None
    except EngineUnavailable as exc:
        logger.warning("Engine dialogue fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break chat on engine path
        logger.warning("Engine dialogue fell back (%s)", type(exc).__name__)
        return None


__all__ = [
    "ENGINE_API_KEY_ENV",
    "ENGINE_BASE_URL_ENV",
    "engine_dialogue_enabled",
    "make_client",
    "try_engine_completion",
    "try_engine_dialogue",
]
