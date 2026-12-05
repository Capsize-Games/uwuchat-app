"""The audit trail write path for the Discord gateway."""

from __future__ import annotations

import datetime

from airunner_engine.database.session import public_session_scope

from projects.uwuchat.server.discord_gateway.persona import GatewayReplyResult
from projects.uwuchat.server.models.discord_gateway_message_log import (
    DiscordGatewayMessageLog,
)


def log_attempt(
    server_id: int,
    channel_id: int,
    author: str,
    incoming_text: str,
    result: GatewayReplyResult,
) -> None:
    """Record one message-handling attempt, whatever its outcome."""
    with public_session_scope() as session:
        session.add(
            DiscordGatewayMessageLog(
                server_id=server_id,
                channel_id=str(channel_id),
                author=author,
                incoming_text=incoming_text,
                status=result.status,
                reply_text=result.text,
                safety_score=result.safety_score,
                attempts=result.attempts,
                created_at=datetime.datetime.now(datetime.UTC),
            )
        )
