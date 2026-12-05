"""Art routing via the typed engine client.

The engine path is strictly opt-in: ``UWUCHAT_ENGINE_BASE_URL``
empty (the default) keeps the legacy path byte-identical.
When configured, a probed capability refusal or any transport
failure returns ``None`` so the caller falls back to legacy
instead of failing mid-request. Jobs stay poll-based: start
returns a job id, status/result read it back. Wave 2 adds
full-param generate plus PNG validation via
``POST /art/png/validate``.
"""

from __future__ import annotations

import base64
import logging
import time
from collections.abc import Mapping
from typing import Any

from projects.uwuchat.server.engine_client.capabilities import (
    supports_art,
    supports_art_validation,
)
from projects.uwuchat.server.engine_client.client import (
    EngineUnavailable,
)
from projects.uwuchat.server.engine_client.dialogue import (
    make_client,
)

logger = logging.getLogger(__name__)


def start_engine_art_job(
    prompt: str,
    model: str = "",
    environ: dict[str, str] | None = None,
) -> str | None:
    """Start one engine art job; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        if not supports_art(client.capabilities()):
            return None
        job_id = client.art_generate(prompt, model)
        return job_id if job_id else None
    except EngineUnavailable as exc:
        logger.warning("Engine art fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine art fell back (%s)", type(exc).__name__)
        return None


def engine_art_status(
    job_id: str,
    environ: dict[str, str] | None = None,
) -> dict[str, Any] | None:
    """Read one engine art job status; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        if not supports_art(client.capabilities()):
            return None
        return client.art_status(job_id)
    except EngineUnavailable as exc:
        logger.warning("Engine art status fell back (%s)",
                       type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine art status fell back (%s)",
                       type(exc).__name__)
        return None


def start_engine_art_job_full(
    prompt: str,
    negative_prompt: str = "",
    width: int = 1024,
    height: int = 1024,
    steps: int = 9,
    cfg_scale: float = 0.0,
    seed: int | None = None,
    checkpoint: str = "",
    scheduler: str = "",
    environ: Mapping[str, str] | None = None,
) -> str | None:
    """Start one full-param engine art job; ``None`` = legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        if not supports_art(client.capabilities()):
            return None
        job_id = client.art_generate_full(
            prompt,
            negative_prompt=negative_prompt,
            width=width,
            height=height,
            steps=steps,
            cfg_scale=cfg_scale,
            seed=seed,
            checkpoint=checkpoint,
            scheduler=scheduler,
        )
        return job_id if job_id else None
    except EngineUnavailable as exc:
        logger.warning("Engine art fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine art fell back (%s)", type(exc).__name__)
        return None


def engine_validate_png(
    png: bytes,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Validate one PNG via the engine; ``None`` means legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        if not supports_art_validation(client.capabilities()):
            return None
        from projects.uwuchat.server.engine_client.shapes import (
            png_validate,
        )

        raw = base64.b64encode(png).decode("ascii")
        return png_validate(client.art_validate(raw))
    except EngineUnavailable as exc:
        logger.warning("Engine validate fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine validate fell back (%s)", type(exc).__name__)
        return None


def _await_png(client: Any, job_id: str) -> bytes | None:
    """Poll one job to completion and return its PNG."""
    deadline = time.monotonic() + 600.0
    while time.monotonic() < deadline:
        status = client.art_status(job_id)
        state = str(status.get("status", "")).lower()
        if state in {"failed", "error", "cancelled", "canceled"}:
            return None
        if state in {"completed", "succeeded", "success"}:
            return client.art_result(job_id) or None
        time.sleep(1)
    return None


def engine_generate_png(
    prompt: str,
    negative_prompt: str = "",
    width: int = 1024,
    height: int = 1024,
    steps: int = 9,
    cfg_scale: float = 0.0,
    seed: int | None = None,
    checkpoint: str = "",
    scheduler: str = "",
    environ: Mapping[str, str] | None = None,
) -> bytes | None:
    """Generate one PNG via engine job poll; ``None`` = legacy."""
    client = make_client(environ)
    if client is None:
        return None
    try:
        if not supports_art(client.capabilities()):
            return None
        job_id = client.art_generate_full(
            prompt,
            negative_prompt=negative_prompt,
            width=width,
            height=height,
            steps=steps,
            cfg_scale=cfg_scale,
            seed=seed,
            checkpoint=checkpoint,
            scheduler=scheduler,
        )
        if not job_id:
            return None
        png = _await_png(client, job_id)
        if png is None:
            return None
        verdict = engine_validate_png(png, environ)
        if verdict is not None and not verdict.get("valid"):
            return None
        return png
    except EngineUnavailable as exc:
        logger.warning("Engine generate fell back (%s)", type(exc).__name__)
        return None
    except Exception as exc:  # never break callers on engine path
        logger.warning("Engine generate fell back (%s)", type(exc).__name__)
        return None


__all__ = [
    "engine_art_status",
    "engine_generate_png",
    "engine_validate_png",
    "start_engine_art_job",
    "start_engine_art_job_full",
]
