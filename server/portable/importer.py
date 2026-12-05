"""Validated snapshot import coordinator."""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from projects.uwuchat.server.portable.bundle_schema import PortableBundle
from projects.uwuchat.server.portable.codec import (
    character_revision,
    memory_revision,
)
from projects.uwuchat.server.portable.conversation_merge import (
    merge_conversations,
)
from projects.uwuchat.server.portable.identity_merge import ensure_identity
from projects.uwuchat.server.portable.memory_merge import merge_memory

MAX_BUNDLE_BYTES = 20 * 1024 * 1024


def import_bundle(session: Session, bundle: PortableBundle) -> dict:
    """Merge a versioned bundle into the requester's active tenant."""
    _validate_bundle(bundle)
    chatbot, mapping, created, identity_updated = ensure_identity(
        session, bundle
    )
    changed = _merge_data(session, chatbot, mapping, bundle, created)
    return {
        "portable_id": str(bundle.character.portable_id),
        "revision": bundle.revision,
        "created": created,
        "identity_updated": identity_updated,
        **changed,
    }


def _validate_bundle(bundle: PortableBundle) -> None:
    """Validate body size and content hashes before database writes."""
    body = bundle.model_dump_json().encode("utf-8")
    if len(body) > MAX_BUNDLE_BYTES:
        raise HTTPException(status_code=413, detail="Bundle is too large")
    character = bundle.character.model_dump(mode="json")
    if character_revision(character) != bundle.revision:
        raise HTTPException(status_code=422, detail="Bundle revision mismatch")
    _validate_memory_revision(bundle)


def _merge_data(session, chatbot, mapping, bundle, created) -> dict:
    """Merge memory and turns, then advance identity revision."""
    memory_updated = merge_memory(
        session, chatbot.id, mapping, bundle, allow_create=created
    )
    turns_added = merge_conversations(
        session, chatbot, str(bundle.character.portable_id), bundle
    )
    mapping.identity_revision = bundle.revision
    return {"memory_updated": memory_updated, "turns_added": turns_added}


def _validate_memory_revision(bundle: PortableBundle) -> None:
    """Reject altered memory content before conflict resolution."""
    memory = bundle.memory
    if memory is None:
        return
    revision = memory_revision(memory.summary, memory.updated_at)
    if revision != memory.revision:
        raise HTTPException(status_code=422, detail="Memory revision mismatch")


__all__ = ["import_bundle"]
