"""UwUchat's server startup/shutdown work.

Contributed to the engine through ``UwuchatExtension``'s lifecycle
hooks — see ``plans/repo-separation.md`` phase 1 (issue #251). Moved
here verbatim from ``api/server.py``, where these were the only
UwUchat-specific lines in the engine's ``lifespan()``.
"""

from __future__ import annotations

import asyncio
import logging

logger = logging.getLogger(__name__)


def register_startup_signals() -> None:
    """Register UwUchat's one-shot startup signal handlers.

    Nothing here needs cancelling on shutdown, so it runs from
    ``ready()`` rather than the background-task pair.
    """
    try:
        from projects.uwuchat.server.email.sync_engine import (
            register_signals,
        )

        register_signals()
    except ImportError:
        logger.info("Email sync signals unavailable -- skipping")

    try:
        from projects.uwuchat.server.embedding_recovery import (
            register_signals as register_embedding_signals,
        )

        register_embedding_signals()
    except ImportError:
        logger.info(
            "Embedding recovery signals unavailable -- skipping"
        )


def _start_headlesscode_ws_forwarder() -> asyncio.Task | None:
    """Start the headlesscode WS forwarder, or None if unavailable.

    The Celery worker cannot reach this process's ``WsEventBus``, so
    this forwarder drains the Redis outbox into ``/api/v1/events``.
    """
    try:
        from projects.uwuchat.server.headlesscode_ws_forwarder import (
            start_headlesscode_ws_forwarder,
        )

        return start_headlesscode_ws_forwarder()
    except ImportError:
        logger.info("Headlesscode WS forwarder unavailable -- skipping")
        return None


def _start_uwu_creation_ws_forwarder() -> asyncio.Task | None:
    """Start the uwu_creation WS forwarder, or None if unavailable.

    Mirrors the headlesscode forwarder: the Celery worker writing
    creation-status transitions cannot reach this process's
    ``WsEventBus`` either.
    """
    try:
        from projects.uwuchat.server.uwu_creation_ws_forwarder import (
            start_uwu_creation_ws_forwarder,
        )

        return start_uwu_creation_ws_forwarder()
    except ImportError:
        logger.info(
            "uwu_creation WS forwarder unavailable -- skipping"
        )
        return None


def _start_discord_gateway() -> list[asyncio.Task]:
    """Start UwUchat's Discord gateway connections, or [] if absent."""
    try:
        from projects.uwuchat.server.discord_gateway.lifecycle import (
            start_discord_gateways,
        )

        return start_discord_gateways()
    except ImportError:
        logger.info("Discord gateway unavailable -- skipping")
        return []


def start_background_tasks() -> list[asyncio.Task]:
    """Start every background task UwUchat owns."""
    tasks: list[asyncio.Task] = []
    for starter in (
        _start_headlesscode_ws_forwarder,
        _start_uwu_creation_ws_forwarder,
    ):
        task = starter()
        if task is not None:
            tasks.append(task)
    tasks.extend(_start_discord_gateway())
    return tasks


async def stop_background_tasks(tasks: list[asyncio.Task]) -> None:
    """Cancel and await every task from :func:`start_background_tasks`."""
    for task in tasks:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        except Exception:
            logger.debug(
                "UwUchat background task raised during shutdown",
                exc_info=True,
            )
