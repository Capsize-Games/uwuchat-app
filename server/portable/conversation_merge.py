"""Append-only transcript and turn merge preserving source IDs."""

from datetime import datetime, timezone
from typing import Any

from airunner_engine.database.models.chatbot import Chatbot
from airunner_engine.database.models.conversation import Conversation
from airunner_engine.database.models.conversation_turn import (
    ConversationTurn,
)
from fastapi import HTTPException
from sqlalchemy.orm import Session

from projects.uwuchat.server.models.portable_conversation_map import (
    PortableConversationMap,
)
from projects.uwuchat.server.portable.bundle_schema import PortableBundle
from projects.uwuchat.server.portable.codec import safe_messages


def merge_conversations(
    session: Session, chatbot: Chatbot, portable_id: str,
    bundle: PortableBundle,
) -> int:
    """Merge each bundle transcript and return the number of new turns."""
    added = 0
    for source in bundle.conversations:
        local = _find_local(session, portable_id, str(source.source_id))
        if local is None:
            local = _create_conversation(session, chatbot, source)
            _add_mapping(session, portable_id, source.source_id, local.id)
        elif not _merge_value(local, source.value):
            raise HTTPException(
                status_code=409,
                detail="Conversation transcript has conflicting updates",
            )
        added += _append_turns(session, local, source.turns)
    return added


def _find_local(
    session: Session, portable_id: str, source_id: str,
) -> Conversation | None:
    """Find the local conversation mapped from a source identity."""
    mapping = session.query(PortableConversationMap).filter_by(
        portable_id=portable_id, source_id=source_id
    ).first()
    if mapping is None:
        return None
    return session.get(Conversation, mapping.conversation_id)


def _create_conversation(session: Session, chatbot: Chatbot, source: Any):
    """Create local transcript row with source names and session ID."""
    row = Conversation(
        title=source.title,
        key=source.key,
        value=safe_messages(source.value),
        chatbot_id=chatbot.id,
        chatbot_name=source.chatbot_name or chatbot.botname or "",
        user_name=source.user_name or "",
        session_id=source.session_id,
    )
    session.add(row)
    session.flush()
    return row


def _add_mapping(
    session: Session, portable_id: str, source_id: str, local_id: int,
) -> None:
    """Persist stable source-to-local conversation identity."""
    session.add(PortableConversationMap(
        portable_id=portable_id,
        source_id=str(source_id),
        conversation_id=local_id,
    ))
    session.flush()


def _merge_value(local: Conversation, incoming: list[dict[str, Any]]) -> bool:
    """Append a matching source suffix or reject a divergent transcript."""
    current = safe_messages(local.value)
    source = safe_messages(incoming)
    count = min(len(current), len(source))
    if current[:count] != source[:count]:
        return False
    if len(source) > len(current):
        local.value = current + source[len(current):]
    return True


def _turn_key(turn: ConversationTurn) -> tuple:
    """Build a stable dedupe key for existing transcript turns."""
    return turn.role, turn.turn_index, _utc(turn.created_at), turn.content


def _utc(value: datetime) -> datetime:
    """Normalize legacy-naive timestamps for equality checks."""
    if value.tzinfo is None:
        return value.replace(tzinfo=None)
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def _append_turns(session: Session, local: Conversation, turns: list) -> int:
    """Append each unseen role/content turn without changing provenance."""
    existing = session.query(ConversationTurn).filter_by(
        conversation_id=local.id
    ).all()
    seen = {_turn_key(turn) for turn in existing}
    by_index = {turn.turn_index: _turn_key(turn) for turn in existing}
    return sum(
        _append_one_turn(session, local, turn, seen, by_index)
        for turn in turns
    )


def _append_one_turn(session, local, turn, seen, by_index) -> int:
    """Check and append one turn, rejecting conflicting source indexes."""
    stamp = _utc(turn.created_at)
    key = turn.role, turn.turn_index, stamp, turn.content
    prior = by_index.get(turn.turn_index)
    if prior is not None and prior != key:
        raise HTTPException(status_code=409, detail="Conflicting turn index")
    if key in seen:
        return 0
    _add_turn(session, local, turn)
    seen.add(key)
    by_index[turn.turn_index] = key
    return 1


def _add_turn(session, local, turn) -> None:
    """Persist one source turn against the local chatbot/conversation."""
    session.add(ConversationTurn(
        chatbot_id=local.chatbot_id,
        conversation_id=local.id,
        session_id=local.session_id,
        role=turn.role,
        content=turn.content,
        turn_index=turn.turn_index,
        created_at=_utc(turn.created_at),
    ))


__all__ = ["merge_conversations"]
