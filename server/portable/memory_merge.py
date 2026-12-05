"""Expected-revision merge for UwUChat's cumulative AgentMemory record."""

from datetime import timezone

from airunner_engine.database.models.agent_memory import AgentMemory
from fastapi import HTTPException
from sqlalchemy.orm import Session

from projects.uwuchat.server.models.portable_identity import PortableIdentity
from projects.uwuchat.server.portable.bundle_schema import PortableBundle
from projects.uwuchat.server.portable.codec import memory_revision


def merge_memory(
    session: Session,
    chatbot_id: int,
    mapping: PortableIdentity,
    bundle: PortableBundle,
    allow_create: bool,
) -> bool:
    """Apply memory only when the local value matches the bundle base."""
    incoming = bundle.memory
    if incoming is None:
        return False
    current = session.query(AgentMemory).filter_by(
        chatbot_id=chatbot_id
    ).first()
    if current is None:
        return _create_memory(
            session, chatbot_id, mapping, incoming, allow_create
        )
    return _update_memory(current, mapping, incoming)


def _create_memory(
    session: Session,
    chatbot_id: int,
    mapping: PortableIdentity,
    incoming,
    allow_create: bool,
) -> bool:
    """Create memory for a new identity or an uninitialized source."""
    if incoming.base_revision is not None and not allow_create:
        raise HTTPException(
            status_code=409,
            detail="Memory changed or was removed on the destination",
        )
    session.add(AgentMemory(
        chatbot_id=chatbot_id,
        summary=incoming.summary,
        updated_at=_naive_utc(incoming.updated_at),
    ))
    mapping.memory_revision = incoming.revision
    return True


def _update_memory(current, mapping, incoming) -> bool:
    """Check both sides' expected revisions before replacing summary."""
    local = memory_revision(current.summary or "", current.updated_at)
    if local == incoming.revision:
        return False
    expected = incoming.base_revision or mapping.memory_revision
    if local != expected:
        raise HTTPException(
            status_code=409,
            detail="Memory changed on both devices",
        )
    current.summary = incoming.summary
    current.updated_at = _naive_utc(incoming.updated_at)
    mapping.memory_revision = incoming.revision
    return True


def _naive_utc(value):
    """Store imported timestamps as naive UTC database values."""
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


__all__ = ["merge_memory"]
