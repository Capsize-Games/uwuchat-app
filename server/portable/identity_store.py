"""Helpers for existing Chatbot identity rows and portable mappings."""

from datetime import datetime, timezone
from typing import Any

from airunner_engine.database.models.chatbot import Chatbot
from sqlalchemy.orm import Session

from projects.uwuchat.server.models.portable_identity import PortableIdentity
from projects.uwuchat.server.portable.character_schema import (
    PortableCharacter,
)
from projects.uwuchat.server.portable.codec import (
    character_revision,
    new_portable_id,
)


def iso(value: datetime | None) -> str | None:
    """Serialize a database timestamp as ISO-8601."""
    return value.isoformat() if value is not None else None


def utc(value: datetime) -> datetime:
    """Normalize legacy-naive database timestamps to UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def mapping_for_chatbot(session: Session, chatbot_id: int) -> PortableIdentity:
    """Get or create a stable portable ID for an owned chatbot."""
    row = session.query(PortableIdentity).filter_by(
        chatbot_id=chatbot_id
    ).first()
    if row is None:
        row = PortableIdentity(
            chatbot_id=chatbot_id, portable_id=new_portable_id()
        )
        session.add(row)
        session.flush()
    return row


def chatbot_payload(chatbot: Chatbot, portable_id: str) -> dict[str, Any]:
    """Return the allowlisted shared identity fields only."""
    return PortableCharacter(
        portable_id=portable_id,
        name=chatbot.name or "UwU",
        botname=chatbot.botname or "",
        bot_personality=chatbot.bot_personality or "",
        backstory=chatbot.backstory or "",
        gender=chatbot.gender or "",
        species=chatbot.species,
        identity_core=chatbot.identity_core,
    ).model_dump(mode="json")


def is_current_identity(chatbot: Chatbot, portable_id: str, rev: str) -> bool:
    """Check whether a chatbot already has the requested revision."""
    return character_revision(chatbot_payload(chatbot, portable_id)) == rev


__all__ = ["chatbot_payload", "iso", "mapping_for_chatbot", "utc"]
