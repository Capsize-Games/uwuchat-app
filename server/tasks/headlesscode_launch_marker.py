"""Launch-marker store: Redis (hosted) or in-process (Local Node).

The marker records a headlesscode session id the moment
``start_session`` returns one, before the DB row is persisted,
so a retry after a persist failure recovers the same session
instead of double-launching a billable one (see
``headlesscode_tasks``). Hosted mode keeps the marker in the
Redis cache DB exactly as before. In-process mode has no
Redis, so the marker lives in this process with the same TTL
semantics — the launch task and its retries all run here.
"""

from __future__ import annotations

import threading
import time

from airunner_engine.tasks.dispatch import inprocess_enabled
from airunner_engine.tasks.redis_client import cache_redis

_LOCK = threading.Lock()
_STORE: dict[str, tuple[str, float]] = {}


def marker_get(key: str) -> str | None:
    """Return the marked session id for *key*, or None."""
    if not inprocess_enabled():
        return cache_redis().get(key)
    with _LOCK:
        entry = _STORE.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if time.monotonic() > expires_at:
            del _STORE[key]
            return None
        return value


def marker_set(key: str, value: str, ttl_seconds: int) -> None:
    """Store *value* under *key* for *ttl_seconds*."""
    if not inprocess_enabled():
        cache_redis().set(key, value, ex=ttl_seconds)
        return
    with _LOCK:
        _STORE[key] = (value, time.monotonic() + ttl_seconds)


__all__ = ["marker_get", "marker_set"]
