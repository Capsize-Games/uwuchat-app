"""Image generation through the running AIRunner Desktop daemon.

Cutover note (P3 wave 2, 2026-11-29): partial. When
``UWUCHAT_ENGINE_BASE_URL`` is opted in, ``generate_png``
tries the typed full-param generate (+ checkpoint alias) and
``POST /art/png/validate`` first; any refusal falls back to
the daemon path (``AIRUNNER_URL`` + loopback/X-API-Key,
cancel-on-timeout, local PNG checks), which stays default.
``airunner_engine`` imports remain for the daemon fallback.
"""

from __future__ import annotations

import ipaddress
import os
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

_GENERATION_TIMEOUT_SECONDS = 600
_POLL_INTERVAL_SECONDS = 1
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_MAX_PNG_BYTES = 15_000_000


class NoAvailableImageModelError(RuntimeError):
    """Raised when AIRunner Desktop has no local text-to-image model."""


def _daemon_url() -> str:
    """Return the configured daemon URL or its local Docker default."""
    configured = os.environ.get("AIRUNNER_URL", "").strip()
    if configured:
        return configured.rstrip("/")
    host = (
        "host.docker.internal"
        if Path("/.dockerenv").exists()
        else "localhost"
    )
    return f"http://{host}:8081"


def _headers() -> dict[str, str]:
    """Return daemon-specific credentials for this endpoint."""
    api_key = os.environ.get("AIRUNNER_DESKTOP_API_KEY", "").strip()
    if api_key:
        return {"X-API-Key": api_key}
    if Path("/.dockerenv").exists() or not _daemon_is_loopback():
        return {}
    try:
        from airunner_engine.settings import AIRUNNER_BASE_PATH

        token_path = Path(AIRUNNER_BASE_PATH) / "config" / "loopback_token"
        loopback_token = token_path.read_text(encoding="utf-8").strip()
    except (OSError, ImportError):
        return {}
    return {"X-Airunner-Token": loopback_token} if loopback_token else {}


def _daemon_is_loopback() -> bool:
    """Return whether the configured daemon URL points to this host."""
    hostname = urlsplit(_daemon_url()).hostname or ""
    if hostname.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return False


def generate_png(
    prompt: str,
    negative_prompt: str,
    width: int,
    height: int,
    steps: int = 9,
) -> bytes:
    """Submit one image job, poll it, and return its PNG bytes."""
    engine_png = _try_engine_png(
        prompt, negative_prompt, width, height, steps
    )
    if engine_png is not None:
        return engine_png
    import httpx

    timeout = httpx.Timeout(30, connect=10)
    with httpx.Client(
        follow_redirects=False,
        trust_env=False,
        timeout=timeout,
    ) as client:
        job_id = _start_job(
            client, prompt, negative_prompt, width, height, steps
        )
        return _wait_for_job(client, job_id)


def _try_engine_png(
    prompt: str,
    negative_prompt: str,
    width: int,
    height: int,
    steps: int,
) -> bytes | None:
    """Try the typed full-param generate; ``None`` = legacy."""
    try:
        from projects.uwuchat.server.engine_client.art import (
            engine_generate_png,
        )

        return engine_generate_png(
            prompt,
            negative_prompt=negative_prompt,
            width=width,
            height=height,
            steps=max(2, min(30, int(steps))),
            cfg_scale=0.0,
            scheduler="Flow Match Euler",
        )
    except Exception:
        return None


def _start_job(
    client: Any,
    prompt: str,
    negative_prompt: str,
    width: int,
    height: int,
    steps: int = 9,
) -> str:
    """Submit a daemon job and return its identifier."""
    model = _select_model(client)
    payload = {
        "prompt": prompt,
        "negative_prompt": negative_prompt,
        "width": width,
        "height": height,
        # Z-Image Turbo's default is nine scheduler steps. The chat setting
        # can lower or raise that within the UI's bounded 2-30 range.
        "steps": max(2, min(30, int(steps))),
        "cfg_scale": 0.0,
        "scheduler": "Flow Match Euler",
        "num_images": 1,
        "skip_auto_export": True,
        "model": model,
    }
    response = client.post(
        f"{_daemon_url()}/api/v1/art/generate",
        json=payload,
        headers=_headers(),
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    job_id = data.get("job_id") if isinstance(data, dict) else None
    if not isinstance(job_id, str) or not job_id:
        raise RuntimeError("AIRunner Desktop returned no image job ID")
    return job_id


def _select_model(client: Any) -> str:
    """Select an installed Desktop checkpoint for this generation job."""
    response = client.get(
        f"{_daemon_url()}/api/v1/art/models",
        headers=_headers(),
        timeout=15,
    )
    response.raise_for_status()
    data = response.json()
    models = data.get("models", []) if isinstance(data, dict) else []
    choices = [
        model
        for model in models
        if isinstance(model, dict)
        and isinstance(model.get("id") or model.get("path"), str)
        and (model.get("id") or model.get("path")).strip()
    ]
    if not choices:
        raise NoAvailableImageModelError(
            "AIRunner Desktop has no installed text-to-image checkpoint"
        )

    preferred = os.environ.get("AIRUNNER_ART_MODEL", "").strip()
    if preferred:
        for model in choices:
            model_id = (model.get("id") or model.get("path") or "").strip()
            model_path = (model.get("path") or model_id).strip()
            model_name = (model.get("name") or "").strip()
            if preferred in {model_id, model_path, model_name}:
                return model_id
        raise NoAvailableImageModelError(
            "AIRUNNER_ART_MODEL does not match an installed Desktop model"
        )

    # Desktop returns local checkpoints in stable sorted order. Use the
    # first available model unless a project-local preference is configured.
    return (choices[0].get("id") or choices[0].get("path")).strip()


def _wait_for_job(client: Any, job_id: str) -> bytes:
    """Poll a daemon job to completion and download its PNG."""
    import httpx

    base_url = _daemon_url()
    headers = _headers()
    deadline = time.monotonic() + _GENERATION_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        response = client.get(
            f"{base_url}/api/v1/art/status/{job_id}",
            headers=headers,
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()
        state = str(data.get("status", "")).lower()
        if state in {"failed", "error", "cancelled", "canceled"}:
            raise RuntimeError("AIRunner Desktop image job failed")
        if state in {"completed", "succeeded", "success"}:
            return _download_png(client, base_url, job_id, headers)
        time.sleep(_POLL_INTERVAL_SECONDS)
    try:
        client.delete(
            f"{base_url}/api/v1/art/cancel/{job_id}",
            headers=headers,
            timeout=10,
        )
    except Exception:
        pass
    raise httpx.TimeoutException("AIRunner Desktop image job timed out")


def _download_png(
    client: Any, base_url: str, job_id: str, headers: dict[str, str]
) -> bytes:
    """Download and validate the completed image result."""
    response = client.get(
        f"{base_url}/api/v1/art/result/{job_id}",
        headers=headers,
        timeout=120,
    )
    response.raise_for_status()
    png = response.content
    if len(png) > _MAX_PNG_BYTES:
        raise RuntimeError("AIRunner Desktop image exceeded the size limit")
    if not png.startswith(_PNG_SIGNATURE):
        raise RuntimeError("AIRunner Desktop returned an invalid PNG")
    return png


def generation_error_message(exc: Exception) -> str:
    """Map daemon failures to safe, actionable tool output."""
    import httpx

    if isinstance(exc, NoAvailableImageModelError):
        return (
            "Error: AIRunner Desktop has no available text-to-image model. "
            "Select or install an art model in AIRunner Desktop, then try "
            "again."
        )
    response = getattr(exc, "response", None)
    status = getattr(response, "status_code", None)
    if isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout)):
        return (
            "Error: I can't reach AIRunner Desktop's image generator. "
            "Start its daemon and the local image bridge, then check "
            "AIRUNNER_URL. From Docker, use "
            "http://host.docker.internal:8081."
        )
    if status in {401, 403}:
        return (
            "Error: the AIRunner Desktop image bridge rejected the request. "
            "Check AIRUNNER_DESKTOP_API_KEY in the UwUchat environment."
        )
    if status == 404:
        return (
            "Error: this AIRunner Desktop daemon does not expose the chat "
            "image-generation endpoint. Update or restart the daemon."
        )
    if isinstance(exc, httpx.TimeoutException):
        return (
            "Error: AIRunner Desktop image generation timed out. Check "
            "that its image model is available, then try again."
        )
    return (
        "Error: AIRunner Desktop couldn't generate that image. Check "
        "the daemon and that a text-to-image model is available."
    )


__all__ = ["generate_png", "generation_error_message"]
