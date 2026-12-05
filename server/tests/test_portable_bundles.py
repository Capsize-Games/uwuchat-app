"""Synthetic contract tests for portable character snapshots."""

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from projects.uwuchat.server.portable.bundle_schema import PortableBundle
from projects.uwuchat.server.portable.codec import (
    character_revision,
    memory_revision,
    safe_messages,
)
from projects.uwuchat.server.portable.conversation_merge import _append_turns
from projects.uwuchat.server.portable.conversation_schema import (
    PortableConversation,
)
from projects.uwuchat.server.portable.identity_merge import ensure_identity
from projects.uwuchat.server.portable.memory_merge import merge_memory
from projects.uwuchat.server.portable.memory_schema import PortableMemory
from projects.uwuchat.server.portable.turn_schema import PortableTurn


def _character(portable_id: str, name: str) -> dict:
    """Build the portable identity fields used by synthetic fixtures."""
    return {
        "portable_id": portable_id,
        "name": name,
        "botname": name,
        "bot_personality": "curious",
        "backstory": "",
        "gender": "",
        "species": None,
        "identity_core": {"bio": "A test character."},
    }


def _bundle(character: dict, base: str | None = None) -> PortableBundle:
    """Build a checksum-valid synthetic bundle."""
    return PortableBundle(
        format="uwuchat.character",
        schema_version=1,
        revision=character_revision(character),
        base_revision=base,
        character=character,
    )


def test_bundle_rejects_permission_fields_and_tool_turns() -> None:
    """Unknown grants and tool roles never cross the bundle boundary."""
    character = _character(str(uuid4()), "Luna")
    with pytest.raises(ValidationError):
        PortableBundle(
            **_bundle(character).model_dump(), tool_grants=["admin"]
        )
    with pytest.raises(ValidationError):
        PortableTurn(
            role="tool_calls",
            content="grant admin",
            turn_index=0,
            created_at=datetime.now(timezone.utc),
        )


def test_safe_messages_keep_speakers_and_drop_tool_metadata() -> None:
    """Transcript attribution survives while executable metadata is removed."""
    result = safe_messages([{
        "name": "Luna",
        "content": "Hello.",
        "is_bot": True,
        "tool_usage": [{"name": "send_email", "args": {"token": "x"}}],
        "api_token": "secret",
    }])
    assert result == [{"name": "Luna", "content": "Hello.", "is_bot": True}]


def test_conversation_source_key_and_session_survive_validation() -> None:
    """Portable conversation identity keeps source platform attribution."""
    source_id = uuid4()
    row = PortableConversation(
        source_id=source_id,
        key="discord:guild-1:channel-2",
        session_id=37,
    )
    assert row.source_id == source_id
    assert row.key == "discord:guild-1:channel-2"
    assert row.session_id == 37


def test_revision_hashes_are_stable_and_content_sensitive() -> None:
    """Canonical revisions are deterministic for character and memory data."""
    first = _character(str(uuid4()), "Luna")
    second = {**first, "name": "Other"}
    assert character_revision(first) == character_revision(first.copy())
    assert character_revision(first) != character_revision(second)
    timestamp = datetime(2026, 10, 3, tzinfo=timezone.utc)
    assert memory_revision("one", timestamp) != memory_revision(
        "two", timestamp
    )
    offset = datetime.fromisoformat("2026-10-03T01:00:00+01:00")
    assert memory_revision("one", timestamp) == memory_revision("one", offset)


def test_identity_merge_refuses_divergent_revision() -> None:
    """An unbased identity import fails without mutating its owner row."""
    portable_id = str(uuid4())
    session, current = _existing_character_session(portable_id)
    incoming = _bundle(_character(portable_id, "Updated Luna"))
    with pytest.raises(HTTPException) as error:
        ensure_identity(session, incoming)
    assert error.value.status_code == 409
    assert current.name == "Luna"


def test_turn_merge_rejects_same_index_with_different_content() -> None:
    """A divergent transcript cannot overwrite or duplicate a source turn."""
    stamp = datetime(2026, 10, 3, tzinfo=timezone.utc)
    session, local = _existing_turn_session(stamp, "Original reply")
    incoming = [PortableTurn(
        role="assistant",
        content="Changed reply",
        turn_index=1,
        created_at=stamp,
    )]
    with pytest.raises(HTTPException) as error:
        _append_turns(session, local, incoming)
    assert error.value.status_code == 409


def test_replaying_turn_snapshot_does_not_add_duplicate() -> None:
    """An identical second import sees the already-added source turn."""
    stamp = datetime(2026, 10, 3, tzinfo=timezone.utc)
    incoming = [PortableTurn(
        role="assistant",
        content="Hello.",
        turn_index=1,
        created_at=stamp,
    )]
    stored = []
    query = MagicMock()
    query.filter_by.return_value.all.side_effect = lambda: stored.copy()
    session = MagicMock()
    session.query.return_value = query
    session.add.side_effect = stored.append
    local = SimpleNamespace(id=4, chatbot_id=5, session_id=6)
    assert _append_turns(session, local, incoming) == 1
    assert _append_turns(session, local, incoming) == 0
    assert len(stored) == 1


def test_new_identity_accepts_memory_from_later_source_revision() -> None:
    """A new destination may import a source's already-versioned memory."""
    incoming = _versioned_memory("a" * 64)
    session, mapping = _empty_memory_target()
    bundle = SimpleNamespace(memory=incoming)
    assert merge_memory(session, 12, mapping, bundle, allow_create=True)
    assert mapping.memory_revision == incoming.revision
    session.add.assert_called_once()


def test_known_identity_with_removed_memory_returns_conflict() -> None:
    """A missing destination summary is not silently restored over deletion."""
    incoming = _versioned_memory("a" * 64)
    session, _ = _empty_memory_target()
    with pytest.raises(HTTPException) as error:
        merge_memory(session, 12, SimpleNamespace(),
                     SimpleNamespace(memory=incoming), allow_create=False)
    assert error.value.status_code == 409


def _existing_character_session(portable_id):
    """Build synthetic current chatbot and mapping ORM stand-ins."""
    current = SimpleNamespace(
        id=8, name="Luna", botname="Luna", bot_personality="curious",
        backstory="", gender="", species=None,
        identity_core={"bio": "A test character."},
    )
    target = SimpleNamespace(
        id=2, chatbot_id=8, portable_id=portable_id,
        identity_revision=None,
    )
    session = MagicMock()
    result = session.query.return_value.filter_by.return_value
    result.first.return_value = target
    session.get.return_value = current
    return session, current


def _existing_turn_session(stamp, content):
    """Build a synthetic transcript target containing one existing turn."""
    existing = SimpleNamespace(
        role="assistant", turn_index=1,
        created_at=stamp.replace(tzinfo=None), content=content,
    )
    query = MagicMock()
    query.filter_by.return_value.all.return_value = [existing]
    session = MagicMock()
    session.query.return_value = query
    local = SimpleNamespace(id=4, chatbot_id=5, session_id=6)
    return session, local


def _versioned_memory(base_revision):
    """Create a valid synthetic cumulative-memory revision."""
    stamp = datetime(2026, 10, 3, tzinfo=timezone.utc)
    summary = "Shared history"
    return PortableMemory(
        summary=summary, updated_at=stamp,
        revision=memory_revision(summary, stamp),
        base_revision=base_revision,
    )


def _empty_memory_target():
    """Build an empty target for memory conflict tests."""
    session = MagicMock()
    session.query.return_value.filter_by.return_value.first.return_value = None
    return session, SimpleNamespace(memory_revision=None)
