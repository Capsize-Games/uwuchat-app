"""One channel a Discord gateway server is allowed to converse in.

Opt-in and empty by default — the gateway never replies in a channel
that isn't listed here, regardless of ``conversation_mode``. Public
schema, same as ``DiscordGatewayServer``.
"""

from __future__ import annotations

from airunner_engine.database.base import Base
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.sql import func


class DiscordGatewayChannel(Base):
    """One (server, channel) opt-in row."""

    __tablename__ = "discord_gateway_channels"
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
    created_at = Column(
        DateTime, nullable=False, server_default=func.now()
    )


__all__ = ["DiscordGatewayChannel"]
