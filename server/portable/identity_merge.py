"""Conflict-aware merge for shared character identity fields."""

from airunner_engine.database.models.chatbot import Chatbot
from fastapi import HTTPException
from sqlalchemy.orm import Session

from projects.uwuchat.server.models.portable_identity import PortableIdentity
from projects.uwuchat.server.portable.bundle_schema import PortableBundle
from projects.uwuchat.server.portable.codec import character_revision
from projects.uwuchat.server.portable.identity_store import (
    chatbot_payload,
)

CHARACTER_FIELDS = (
    "name", "botname", "bot_personality", "backstory",
    "gender", "species", "identity_core",
)


def ensure_identity(
    session: Session, bundle: PortableBundle,
) -> tuple[Chatbot, PortableIdentity, bool, bool]:
    """Create or update an owned identity when its base revision matches."""
    portable_id = str(bundle.character.portable_id)
    mapping = _lookup_mapping(session, portable_id)
    if mapping is None:
        return _create_identity(session, bundle, portable_id)
    chatbot = session.get(Chatbot, mapping.chatbot_id)
    if chatbot is None:
        raise HTTPException(
            status_code=409, detail="Identity mapping is invalid"
        )
    changed = _merge_character(session, chatbot, mapping, bundle)
    return chatbot, mapping, False, changed


def _lookup_mapping(session: Session, portable_id: str):
    """Find the tenant-local character mapping."""
    return session.query(PortableIdentity).filter_by(
        portable_id=portable_id
    ).first()


def _create_identity(
    session: Session, bundle: PortableBundle, portable_id: str,
):
    """Create the chatbot and its portable ID mapping atomically."""
    chatbot = _create_chatbot(session, bundle)
    mapping = PortableIdentity(
        chatbot_id=chatbot.id,
        portable_id=portable_id,
        identity_revision=bundle.revision,
    )
    session.add(mapping)
    session.flush()
    return chatbot, mapping, True, True


def _create_chatbot(session: Session, bundle: PortableBundle) -> Chatbot:
    """Create from the allowed shared character fields only."""
    character = bundle.character
    if session.query(Chatbot).filter_by(name=character.name).first():
        raise HTTPException(
            status_code=409, detail="Character name already exists"
        )
    chatbot = Chatbot(**{
        field: getattr(character, field) for field in CHARACTER_FIELDS
    })
    session.add(chatbot)
    session.flush()
    return chatbot


def _merge_character(
    session: Session,
    chatbot: Chatbot,
    mapping: PortableIdentity,
    bundle: PortableBundle,
) -> bool:
    """Refuse concurrent edits; otherwise apply allowlisted fields."""
    current = chatbot_payload(chatbot, mapping.portable_id)
    current_revision = character_revision(current)
    if current_revision == bundle.revision:
        return False
    expected = bundle.base_revision or mapping.identity_revision
    if expected != current_revision:
        raise HTTPException(
            status_code=409,
            detail="Character identity changed on both devices",
        )
    _check_duplicate_name(session, chatbot, bundle)
    _apply_fields(chatbot, bundle)
    mapping.identity_revision = bundle.revision
    return True


def _check_duplicate_name(
    session: Session, chatbot: Chatbot, bundle: PortableBundle,
) -> None:
    """Reject a name that belongs to another chatbot in this tenant."""
    duplicate = session.query(Chatbot).filter_by(
        name=bundle.character.name
    ).first()
    if duplicate is not None and duplicate.id != chatbot.id:
        raise HTTPException(
            status_code=409, detail="Character name already exists"
        )


def _apply_fields(chatbot: Chatbot, bundle: PortableBundle) -> None:
    """Set only allowlisted identity fields from a validated bundle."""
    for field in CHARACTER_FIELDS:
        setattr(chatbot, field, getattr(bundle.character, field))


__all__ = ["ensure_identity"]
