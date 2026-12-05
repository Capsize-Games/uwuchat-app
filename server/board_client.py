"""Best-effort agent-board comments for dev-mode handoffs.

The board is tracking, not control: a failed comment must never
block a pipeline send, so :func:`comment_card` swallows every
error and only logs the card id and exception type. Base URL
from ``BOARD_URL`` (default ``http://127.0.0.1:8078``).
"""

from __future__ import annotations

import logging
import os

import httpx

logger = logging.getLogger(__name__)

_TIMEOUT_SECONDS = 10.0
_DEFAULT_BOARD_URL = "http://127.0.0.1:8078"
_AUTHOR = "uwuchat-dev"


def _board_url() -> str:
    """Return the board base URL without a trailing slash."""
    url = os.environ.get("BOARD_URL", "").strip()
    return (url or _DEFAULT_BOARD_URL).rstrip("/")


async def comment_card(card_id: str, text: str) -> bool:
    """Post *text* on board card *card_id*; True when accepted."""
    try:
        async with httpx.AsyncClient(
            timeout=_TIMEOUT_SECONDS,
        ) as client:
            resp = await client.post(
                _board_url() + f"/api/cards/{card_id}/comments",
                json={"text": text},
                headers={"x-author": _AUTHOR},
            )
            resp.raise_for_status()
            return True
    except httpx.HTTPError as exc:
        logger.warning(
            "Board comment failed for card %s: %s",
            card_id, type(exc).__name__,
        )
        return False


__all__ = ["comment_card"]
