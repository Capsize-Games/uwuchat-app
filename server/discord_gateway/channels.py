"""Opt-in channel lookup."""

from __future__ import annotations

from sqlalchemy.orm import Session

from projects.uwuchat.server.models.discord_gateway_channel import (
    DiscordGatewayChannel,
)


def channel_opted_in(
    session: Session, server_id: int, channel_id: int
) -> bool:
    """Return whether `channel_id` is on `server_id`'s opt-in list."""
    row = (
        session.query(DiscordGatewayChannel)
        .filter_by(server_id=server_id, channel_id=str(channel_id))
        .first()
    )
    return row is not None
