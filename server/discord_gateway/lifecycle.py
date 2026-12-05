"""Start/stop one gateway connection per conversation-enabled server.

Matches `_start_headlesscode_ws_forwarder`'s shape exactly: a plain
**synchronous** function, called directly from `server.py`'s
`lifespan()`, that creates and returns `asyncio.Task`s. The async
token fetch happens inside each task's own coroutine (`_run_gateway`)
rather than needing `lifespan()` itself to `await` this function.
"""

from __future__ import annotations

import asyncio
import logging
from functools import partial

from airunner_engine.database.session import public_session_scope

from projects.uwuchat.server.discord_gateway.client import (
    GatewayConversationClient,
)
from projects.uwuchat.server.discord_gateway.token import (
    fetch_gateway_token,
)
from projects.uwuchat.server.models.discord_gateway_server import (
    DiscordGatewayServer,
)

logger = logging.getLogger(__name__)


def _enabled_server_ids() -> list[int]:
    with public_session_scope() as session:
        rows = session.query(DiscordGatewayServer).filter_by(
            conversation_mode=True
        )
        ids = [row.id for row in rows]
    logger.info(
        "Starting %d Discord gateway connection(s): %s", len(ids), ids
    )
    return ids


async def _run_gateway(server_id: int) -> None:
    token = await fetch_gateway_token(server_id)
    client = GatewayConversationClient(server_id)
    await client.start(token)


def _log_if_failed(task: asyncio.Task, server_id: int) -> None:
    """Surface a gateway task's failure instead of letting it vanish.

    `asyncio.create_task` swallows an exception until the task is
    garbage-collected - this is the exact failure mode that made a
    missing Message Content Intent look like the bot doing nothing
    rather than an error.
    """
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        logger.error(
            "Discord gateway connection failed for server %s: %s",
            server_id,
            exc,
        )


def start_discord_gateways() -> list[asyncio.Task]:
    """Start one gateway connection per conversation-enabled server.

    While the offline master gate is engaged no gateway connects
    at all (EGRESS F-7), even when conversation-enabled rows exist.
    """
    from airunner_engine.conf.env_flags import is_offline_mode

    if is_offline_mode():
        logger.info("Offline mode: Discord gateways not started")
        return []
    tasks = []
    for server_id in _enabled_server_ids():
        task = asyncio.create_task(_run_gateway(server_id))
        task.add_done_callback(partial(_log_if_failed, server_id=server_id))
        tasks.append(task)
    return tasks


async def stop_discord_gateways(tasks: list[asyncio.Task]) -> None:
    """Cancel and await every gateway task, ignoring cancellation."""
    for task in tasks:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        except Exception:
            logger.debug(
                "Discord gateway task raised during shutdown", exc_info=True
            )
