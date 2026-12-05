"""One Discord server the uwuchat gateway can converse in.

Lives in the **public** schema — this is Joe's own admin-owned data,
not per-tenant. ``id`` matches the row capsize-social created for this
server (assigned there, not here); the bot token itself is never
stored here, it's fetched fresh via
``extensions.social.server.provider.SocialProvider.get_discord_gateway_token``.
"""

from __future__ import annotations

from airunner_engine.database.base import Base
from sqlalchemy import Boolean, Column, DateTime, Integer, String
from sqlalchemy.sql import func


class DiscordGatewayServer(Base):
    """The kill switch and cached identity for one gateway connection.

    ``conversation_mode`` is checked fresh on every reply attempt, so
    turning it off takes effect immediately even mid-generation.
    Turning it on for a server with no gateway connection yet needs a
    process restart — the connection itself is opened once at
    startup, in ``discord_gateway.lifecycle``.
    """

    __tablename__ = "discord_gateway_servers"
    __public_schema__ = True
    __table_args__ = {"schema": "public"}

    id = Column(Integer, primary_key=True, autoincrement=False)
    label = Column(String(120), nullable=False)
    guild_id = Column(String(32), nullable=False, unique=True)
    test_channel_id = Column(String(32), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    conversation_mode = Column(Boolean, nullable=False, default=False)
    created_at = Column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at = Column(
        DateTime,
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


__all__ = ["DiscordGatewayServer"]
