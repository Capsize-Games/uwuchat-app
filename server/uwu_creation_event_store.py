"""async_object_creation event outbox: Redis or in-process.

The Celery task that generates a random chatbot runs in a separate
process from the API server, so its status transitions cannot be pushed
over the in-process ``WsEventBus`` — a broadcast made there would only
reach that worker's own (subscriber-less) event-bus singleton and never
the browser (see ``headlesscode_event_store.py`` for the same
constraint and its Redis workaround).

Hosted mode keeps one Redis list acting as an outbox, exactly as
before. The worker appends one JSON payload per terminal status
transition (``ready`` / ``failed``); the API server's in-process
forwarder (``uwu_creation_ws_forwarder``) drains the list and
republishes each payload through the ``/api/v1/events`` WebSocket
channel as the account-scoped ``async_object_creation`` event type.

In-process mode (``AIRUNNER_TASK_RUNNER=inprocess``, the Local
Node) has no Redis, and the generation job runs in the API
server process alongside the forwarder, so the outbox is an
in-process queue with the same append/drain semantics — the
same treatment as the headlesscode launch marker.
"""

from __future__ import annotations

import json
import threading
from collections import deque
from typing import Any

from airunner_engine.tasks.dispatch import inprocess_enabled
from airunner_engine.tasks.redis_client import cache_redis

_OUTBOX_KEY = "uwu:creation:outbox"
# Refreshed on every append; lets the list self-clean when nothing is
# left to forward for a long stretch.
_OUTBOX_TTL_SECONDS = 300

_LOCK = threading.Lock()
_STORE: deque[str] = deque()


def uwu_creation_events_append(payload: dict[str, Any]) -> None:
    """Append one forwardable event payload to the outbox."""
    raw = json.dumps(payload, default=str)
    if inprocess_enabled():
        with _LOCK:
            _STORE.append(raw)
        return
    r = cache_redis()
    r.rpush(_OUTBOX_KEY, raw)
    r.expire(_OUTBOX_KEY, _OUTBOX_TTL_SECONDS)


def _drain_raw(limit: int) -> list[str]:
    """Pop up to *limit* queued payloads, oldest first."""
    if inprocess_enabled():
        with _LOCK:
            count = min(limit, len(_STORE))
            return [_STORE.popleft() for _ in range(count)]
    r = cache_redis()
    raw_items: list[str] = []
    for _ in range(limit):
        raw = r.lpop(_OUTBOX_KEY)
        if raw is None:
            break
        raw_items.append(raw)
    return raw_items


def uwu_creation_events_drain(limit: int = 200) -> list[dict[str, Any]]:
    """Pop and return up to *limit* queued payloads, oldest first.

    Safe under a single consumer (the one API server process): each
    pop is atomic, and a payload appended while draining is left
    for the next pass. Malformed entries are dropped.
    """
    drained: list[dict[str, Any]] = []
    for raw in _drain_raw(limit):
        try:
            drained.append(json.loads(raw))
        except ValueError:
            continue
    return drained


__all__ = ["uwu_creation_events_append", "uwu_creation_events_drain"]
