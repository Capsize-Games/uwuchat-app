"""Attach generated-image bytes to thread messages as data URLs."""

from __future__ import annotations

import base64
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import (
    HTTPRedirectHandler, ProxyHandler, Request, build_opener,
)

from uwuchat_api_client import auth

_IMAGES_PATH = "/api/v1/uwuchat/images"
_MAX_IMAGE_BYTES = 15_000_000
_CACHE_SIZE = 20
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

_cache: dict[str, str] = {}


class _NoRedirect(HTTPRedirectHandler):
    """Never replay auth headers to a redirect destination."""

    def redirect_request(
        self, request: Any, response: Any, code: int, message: str,
        headers: Any, newurl: str,
    ) -> None:
        del request, response, code, message, headers, newurl
        return None


def attach_generated_images(messages: list[dict[str, Any]]) -> None:
    """Fetch PNG bytes for image entries missing a data URL, in place.

    Never raises: entries that fail validation or fetch simply keep
    no ``image_data_url`` and still render their text caption.
    """
    if not isinstance(messages, list):
        return
    for message in messages:
        try:
            _attach_one(message)
        except Exception:
            continue


def _attach_one(message: Any) -> None:
    """Attach one data URL when the entry needs and allows it."""
    if not isinstance(message, dict):
        return
    image_id = message.get("generated_image_id")
    if not _valid_image_id(image_id) or message.get("image_data_url"):
        return
    data_url = _cached_or_fetch(str(image_id))
    if data_url is not None:
        message["image_data_url"] = data_url


def _valid_image_id(value: Any) -> bool:
    """Return True when *value* is a safe date/name reference."""
    if not isinstance(value, str) or "/" not in value:
        return False
    date, name = value.split("/", 1)
    if len(date) != 8 or not date.isdigit():
        return False
    return (
        name.startswith("chat_")
        and name.endswith(".png")
        and "/" not in name
        and "\\" not in name
        and ".." not in name
    )


def _cached_or_fetch(image_id: str) -> str | None:
    """Return the cached data URL, fetching and caching on a miss."""
    if image_id in _cache:
        return _cache[image_id]
    try:
        raw = _fetch_png(image_id)
    except Exception:
        return None
    if raw is None:
        return None
    data_url = "data:image/png;base64," + base64.b64encode(raw).decode()
    if len(_cache) >= _CACHE_SIZE:
        _cache.pop(next(iter(_cache)))
    _cache[image_id] = data_url
    return data_url


def _fetch_png(image_id: str) -> bytes | None:
    """GET one PNG over the authed, redirect-free transport."""
    try:
        origin = auth.base_url()
        auth_value = auth.token()
    except Exception:
        return None
    request = Request(
        origin.rstrip("/") + _IMAGES_PATH + "/" + image_id,
        headers={
            "Authorization": "Bearer " + auth_value,
            "Accept": "image/png",
            "Cache-Control": "no-store",
        },
        method="GET",
    )
    return _read_png(request)


def _read_png(request: Request) -> bytes | None:
    """Read one bounded PNG body, or None when invalid."""
    opener = build_opener(ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(request, timeout=20) as response:
            raw = response.read(_MAX_IMAGE_BYTES + 1)
    except (HTTPError, URLError, TimeoutError, OSError, ValueError):
        return None
    if len(raw) > _MAX_IMAGE_BYTES or not raw.startswith(_PNG_MAGIC):
        return None
    return raw


def _clear_cache() -> None:
    """Drop all cached data URLs (tests only)."""
    _cache.clear()


__all__ = ["attach_generated_images"]
