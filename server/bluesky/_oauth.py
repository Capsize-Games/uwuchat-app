"""Bluesky App Password helpers.

Uses Bluesky's app password flow to create sessions and fetch posts.
Simpler than AT Protocol OAuth — no PAR, DPoP, or client metadata needed.
Session creation is delegated to capsize-bluesky (extracted from this
module) so this and other Capsize projects share one implementation.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx
from capsize_bluesky import (
    BlueskyAccountClient,
    BlueskyAPIError,
    BlueskyAuthError,
)

logger = logging.getLogger(__name__)

_BSKY_PUBLIC_API = "https://public.api.bsky.app"


def _login_sync(handle: str, app_password: str) -> dict[str, str] | None:
    """Run the blocking capsize-bluesky login in a worker thread."""
    client = BlueskyAccountClient()
    try:
        stats = client.login(handle, app_password)
    except BlueskyAuthError:
        logger.warning("Bluesky login rejected for %s", handle)
        return None
    if stats is None:
        return None
    return {"did": stats.did, "handle": stats.handle}


async def create_bsky_session(
    handle: str,
    app_password: str,
) -> dict[str, str] | None:
    """Create a Bluesky session using handle + app password.

    Returns dict with did and handle on success, or None on failure.
    """
    try:
        return await asyncio.to_thread(
            _login_sync, handle.strip(), app_password.strip(),
        )
    except BlueskyAPIError as exc:
        logger.error("Bluesky session creation error: %s", exc)
        return None


async def fetch_author_feed(handle: str) -> list[dict[str, Any]]:
    """Fetch recent posts for a Bluesky handle using the public API."""
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{_BSKY_PUBLIC_API}/xrpc/app.bsky.feed.getAuthorFeed",
                params={"actor": handle.strip(), "limit": 5},
            )
            if resp.status_code != 200:
                return []
            data = resp.json()
            raw = data.get("feed", [])
            posts = []
            for item in raw:
                post = item.get("post", {})
                record = post.get("record", {})
                embed = post.get("embed")
                posts.append({
                    "uri": post.get("uri", ""),
                    "cid": post.get("cid", ""),
                    "text": record.get("text", ""),
                    "createdAt": record.get("createdAt", ""),
                    "likeCount": post.get("likeCount", 0),
                    "repostCount": post.get("repostCount", 0),
                    "replyCount": post.get("replyCount", 0),
                    "embed": (
                        {
                            "$type": embed.get("$type"),
                            "images": [
                                {
                                    "thumb": img.get("thumb", ""),
                                    "fullsize": img.get("fullsize", ""),
                                    "alt": img.get("alt", ""),
                                }
                                for img in embed.get("images", [])
                            ]
                            if embed.get("images")
                            else [],
                        }
                        if embed
                        else None
                    ),
                })
            return posts
    except Exception as exc:
        logger.warning("Bluesky posts fetch failed: %s", exc)
        return []
