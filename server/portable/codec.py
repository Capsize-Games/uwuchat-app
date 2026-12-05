"""Portable ID, canonical revision and transcript safety helpers."""

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

MESSAGE_FIELDS = frozenset({
    "name", "content", "is_bot", "id", "bot_mood",
    "bot_mood_emoji", "bot_mood_kaomoji", "user_mood",
})


def revision(payload: dict[str, Any]) -> str:
    """Hash canonical JSON using UTF-8 and stable key ordering."""
    raw = json.dumps(
        payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def character_revision(character: dict[str, Any]) -> str:
    """Return the stable revision of portable character fields."""
    return revision(character)


def memory_revision(summary: str, updated_at: datetime) -> str:
    """Return the stable revision of cumulative memory content."""
    normalized = updated_at
    if normalized.tzinfo is None:
        normalized = normalized.replace(tzinfo=timezone.utc)
    normalized = normalized.astimezone(timezone.utc)
    return revision({"summary": summary, "updated_at": normalized.isoformat()})


def new_portable_id() -> str:
    """Create a cross-install identifier for a chatbot."""
    return str(uuid.uuid4())


def new_source_conversation_id() -> str:
    """Create a stable source ID for a local conversation."""
    return str(uuid.uuid4())


def safe_messages(value: Any) -> list[dict[str, Any]]:
    """Keep display fields and omit tool calls, grants and credentials."""
    if not isinstance(value, list):
        return []
    output = []
    for message in value:
        if not isinstance(message, dict):
            continue
        safe = {key: message[key] for key in MESSAGE_FIELDS if key in message}
        if isinstance(safe.get("content"), str):
            output.append(safe)
    return output


__all__ = [
    "character_revision",
    "memory_revision",
    "new_portable_id",
    "new_source_conversation_id",
    "revision",
    "safe_messages",
]
