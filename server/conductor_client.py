"""Thin HTTP client for the local Capsize Conductor pipeline.

Wraps the two Conductor calls dev mode needs:

- ``POST /changesets`` — enqueue a frozen worktree as a ChangeSet
- ``GET /changesets/{id}`` — read its pipeline state

Base URL from ``CONDUCTOR_URL`` (default ``http://127.0.0.1:8190``).
Conductor treats ``idempotency_key`` as the changeset's id, and its
intake adopts an existing ``<repo>/.conductor-worktrees/<change-id>``
directory as the changeset's worktree (dirty = uncommitted handoff,
sync skipped) — so callers freeze the worktree under the chosen id
*before* submitting. No business logic here; HTTP wrapper only.
"""

from __future__ import annotations

import logging
import os
from typing import Any

import httpx

logger = logging.getLogger(__name__)

_TIMEOUT_SECONDS = 30.0
_DEFAULT_CONDUCTOR_URL = "http://127.0.0.1:8190"


def conductor_url() -> str:
    """Return the Conductor base URL without a trailing slash."""
    url = os.environ.get("CONDUCTOR_URL", "").strip()
    return (url or _DEFAULT_CONDUCTOR_URL).rstrip("/")


def build_submit_payload(
    repo_path: str,
    title: str,
    board_card_id: str | None,
    idempotency_key: str,
) -> dict[str, Any]:
    """Return the ``POST /changesets`` body for one handoff."""
    payload: dict[str, Any] = {
        "repo_path": repo_path,
        "source": "uwuchat",
        "title": title,
        "idempotency_key": idempotency_key,
    }
    if board_card_id:
        payload["board_card_id"] = board_card_id
    return payload


async def submit_changeset(
    repo_path: str,
    title: str,
    board_card_id: str | None,
    idempotency_key: str,
) -> dict[str, Any]:
    """Enqueue a ChangeSet; returns Conductor's changeset body."""
    payload = build_submit_payload(
        repo_path, title, board_card_id, idempotency_key,
    )
    async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
        resp = await client.post(
            conductor_url() + "/changesets", json=payload,
        )
        resp.raise_for_status()
        return resp.json()


async def get_changeset(change_id: str) -> dict[str, Any]:
    """Return one changeset's current pipeline state."""
    async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
        resp = await client.get(
            conductor_url() + f"/changesets/{change_id}",
        )
        resp.raise_for_status()
        return resp.json()


__all__ = [
    "build_submit_payload",
    "conductor_url",
    "get_changeset",
    "submit_changeset",
]
