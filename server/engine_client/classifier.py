"""Tool classification via the typed engine client.

The engine path is strictly opt-in: ``UWUCHAT_ENGINE_BASE_URL``
empty (the default) keeps the legacy classification path
byte-identical. When configured, a probed capability
refusal or any transport failure returns ``None`` so the
caller falls back to legacy instead of failing mid-request.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from projects.uwuchat.server.engine_client.capabilities import (
    supports_tool_classification,
)
from projects.uwuchat.server.engine_client.client import (
    EngineUnavailable,
)
from projects.uwuchat.server.engine_client.dialogue import (
    make_client,
)

logger = logging.getLogger(__name__)


def try_engine_classify(
    prompt: str,
    allowed_categories: list[str] | None = None,
    max_categories: int = 2,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Classify one prompt; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            tool_classify,
        )

        if not supports_tool_classification(client.capabilities()):
            return None
        raw = client.tool_classify(
            prompt,
            allowed_categories=allowed_categories,
            max_categories=max_categories,
        )
        if not raw:
            return None
        return tool_classify(raw)
    except EngineUnavailable as exc:
        logger.warning("Engine classify fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine classify fell back (%s)", type(exc).__name__)
        return None


def try_engine_classifier_train(
    examples: list[dict[str, Any]],
    model_id: str = "",
    max_features: int = 2000,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Train TF-IDF centroids; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            tool_classifier_train,
        )

        if not supports_tool_classification(client.capabilities()):
            return None
        raw = client.tool_classifier_train(
            examples, model_id=model_id, max_features=max_features
        )
        if not raw:
            return None
        return tool_classifier_train(raw)
    except EngineUnavailable as exc:
        logger.warning(
            "Engine classifier train fell back (%s)", type(exc).__name__
        )
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning(
            "Engine classifier train fell back (%s)", type(exc).__name__
        )
        return None


def try_engine_classifier_evaluate(
    examples: list[dict[str, Any]],
    model_id: str = "",
    max_mismatches: int = 10,
    threshold: float = 0.05,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Evaluate a stored classifier; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            tool_classifier_evaluate,
        )

        if not supports_tool_classification(client.capabilities()):
            return None
        raw = client.tool_classifier_evaluate(
            examples,
            model_id=model_id,
            max_mismatches=max_mismatches,
            threshold=threshold,
        )
        if not raw:
            return None
        return tool_classifier_evaluate(raw)
    except EngineUnavailable as exc:
        logger.warning(
            "Engine classifier eval fell back (%s)", type(exc).__name__
        )
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning(
            "Engine classifier eval fell back (%s)", type(exc).__name__
        )
        return None


def try_engine_classifier_score(
    prompt: str,
    model_id: str = "",
    max_categories: int = 2,
    allowed_categories: list[str] | None = None,
    threshold: float = 0.05,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Score one prompt with stored model; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        from projects.uwuchat.server.engine_client.shapes import (
            tool_classifier_score,
        )

        if not supports_tool_classification(client.capabilities()):
            return None
        raw = client.tool_classifier_score(
            prompt,
            model_id=model_id,
            max_categories=max_categories,
            allowed_categories=allowed_categories,
            threshold=threshold,
        )
        if not raw:
            return None
        return tool_classifier_score(raw)
    except EngineUnavailable as exc:
        logger.warning(
            "Engine classifier score fell back (%s)", type(exc).__name__
        )
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning(
            "Engine classifier score fell back (%s)", type(exc).__name__
        )
        return None


__all__ = [
    "try_engine_classify",
    "try_engine_classifier_evaluate",
    "try_engine_classifier_score",
    "try_engine_classifier_train",
]
