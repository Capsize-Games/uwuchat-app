"""The audit trail for the Discord gateway's conversational replies.

One row per message the gateway saw in an opted-in channel, and what
(if anything) it did about it. Public schema, same as
``DiscordGatewayServer``.
"""

from __future__ import annotations

from airunner_engine.database.base import Base
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.sql import func


class MessageLogStatus:
    """``DiscordGatewayMessageLog.status`` values."""

    NOT_TRIGGERED = "not_triggered"
    SENT = "sent"
    SUPPRESSED = "suppressed"
    FAILED = "failed"


class DiscordGatewayMessageLog(Base):
    """One logged attempt: seen, and sent/suppressed/failed."""

    __tablename__ = "discord_gateway_message_logs"
    __public_schema__ = True
    __table_args__ = {"schema": "public"}

    id = Column(Integer, primary_key=True, autoincrement=True)
    server_id = Column(
        Integer,
        ForeignKey("public.discord_gateway_servers.id"),
        nullable=False,
        index=True,
    )
    channel_id = Column(String(32), nullable=False)
    author = Column(String(120), nullable=False)
    incoming_text = Column(String(2000), nullable=False)
    status = Column(String(16), nullable=False)
    reply_text = Column(String(2000), nullable=True)
    safety_score = Column(Float, nullable=True)
    attempts = Column(Integer, nullable=False, default=0)
    created_at = Column(
        DateTime, nullable=False, server_default=func.now()
    )


__all__ = ["DiscordGatewayMessageLog", "MessageLogStatus"]
