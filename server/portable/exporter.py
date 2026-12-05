"""Owner-scoped portable snapshot and character listing queries."""

from typing import Any

from airunner_engine.database.models.agent_memory import AgentMemory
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
from projects.uwuchat.server.models.portable_identity import PortableIdentity
from projects.uwuchat.server.portable.codec import (
    character_revision,
    memory_revision,
    new_source_conversation_id,
    safe_messages,
)
from projects.uwuchat.server.portable.identity_store import (
    chatbot_payload,
    iso,
    mapping_for_chatbot,
)


def list_characters(session: Session) -> list[dict[str, Any]]:
    """List chatbot identities in the current account tenant."""
    items = []
    rows = session.query(Chatbot).filter_by(deleted=False).order_by(
        Chatbot.id
    ).all()
    for chatbot in rows:
        mapping = mapping_for_chatbot(session, chatbot.id)
        items.append({
            "portable_id": mapping.portable_id,
            "chatbot_id": chatbot.id,
            "name": chatbot.name,
            "botname": chatbot.botname,
            "updated_at": iso(chatbot.updated_at),
        })
    return items


def export_bundle(session: Session, portable_id: str) -> dict[str, Any]:
    """Build one versioned identity, memory and attributed transcript."""
    mapping = session.query(PortableIdentity).filter_by(
        portable_id=portable_id, deleted=False
    ).first()
    if mapping is None:
        raise HTTPException(status_code=404, detail="Character not found")
    chatbot = session.get(Chatbot, mapping.chatbot_id)
    if chatbot is None:
        raise HTTPException(status_code=404, detail="Character not found")
    character = chatbot_payload(chatbot, mapping.portable_id)
    return _bundle_payload(session, chatbot, mapping, character)


def _bundle_payload(session, chatbot, mapping, character) -> dict:
    """Assemble the complete response from existing chatbot records."""
    memory = _export_memory(session, chatbot.id, mapping)
    conversations = _export_conversations(
        session, chatbot.id, mapping.portable_id
    )
    return {
        "format": "uwuchat.character",
        "schema_version": 1,
        "revision": character_revision(character),
        "base_revision": mapping.identity_revision,
        "character": character,
        "memory": memory,
        "conversations": conversations,
    }


def _export_memory(
    session: Session, chatbot_id: int, mapping: PortableIdentity,
) -> dict | None:
    """Serialize cumulative memory with a conflict-detection revision."""
    row = session.query(AgentMemory).filter_by(chatbot_id=chatbot_id).first()
    if row is None:
        return None
    summary = row.summary or ""
    return {
        "summary": summary,
        "updated_at": iso(row.updated_at),
        "revision": memory_revision(summary, row.updated_at),
        "base_revision": mapping.memory_revision,
    }


def _export_conversations(
    session: Session, chatbot_id: int, portable_id: str,
) -> list[dict[str, Any]]:
    """Serialize all transcript rows while retaining source keys."""
    rows = session.query(Conversation).filter_by(
        chatbot_id=chatbot_id, deleted=False
    ).order_by(Conversation.id).all()
    return [
        _export_conversation(session, row, portable_id) for row in rows
    ]


def _export_conversation(
    session: Session, row: Conversation, portable_id: str,
) -> dict[str, Any]:
    """Serialize one local conversation and all its source turns."""
    mapping = _conversation_mapping(session, row, portable_id)
    return {
        "source_id": mapping.source_id,
        "title": row.title,
        "key": row.key,
        "session_id": row.session_id,
        "value": safe_messages(row.value),
        "user_name": row.user_name,
        "chatbot_name": row.chatbot_name,
        "updated_at": iso(row.updated_at),
        "turns": _export_turns(session, row.id),
    }


def _export_turns(session: Session, conversation_id: int) -> list[dict]:
    """Serialize turns in source order with their original roles."""
    turns = session.query(ConversationTurn).filter_by(
        conversation_id=conversation_id, deleted=False
    ).order_by(ConversationTurn.turn_index, ConversationTurn.id).all()
    return [{
        "role": turn.role,
        "content": turn.content,
        "turn_index": turn.turn_index,
        "created_at": iso(turn.created_at),
    } for turn in turns]


def _conversation_mapping(
    session: Session, row: Conversation, portable_id: str,
) -> PortableConversationMap:
    """Return or create a stable source ID for one conversation."""
    mapping = session.query(PortableConversationMap).filter_by(
        conversation_id=row.id
    ).first()
    if mapping is None:
        mapping = PortableConversationMap(
            portable_id=portable_id,
            source_id=new_source_conversation_id(),
            conversation_id=row.id,
        )
        session.add(mapping)
        session.flush()
    return mapping


__all__ = ["export_bundle", "list_characters"]
