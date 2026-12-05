"""SQLite-only synthetic tests for replay and tenant isolation."""

from uuid import uuid4

from airunner_engine.database.base import Base
from airunner_engine.database.models.chatbot import Chatbot
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from projects.uwuchat.server.models.portable_identity import PortableIdentity
from projects.uwuchat.server.portable.bundle_schema import PortableBundle
from projects.uwuchat.server.portable.codec import character_revision
from projects.uwuchat.server.portable.importer import import_bundle


def test_synthetic_tenant_import_replay_isolated_and_idempotent() -> None:
    """A replay adds no records and another tenant sees no character."""
    engines = _tenant_engines()
    bundle = _bundle(str(uuid4()))
    try:
        _assert_replay(engines[0], bundle)
        _assert_empty(engines[1])
    finally:
        for engine in engines:
            engine.dispose()


def _tenant_engines():
    """Create isolated in-memory schemas for two synthetic accounts."""
    tables = [Chatbot.__table__, PortableIdentity.__table__]
    engines = [create_engine("sqlite://") for _ in range(2)]
    for engine in engines:
        Base.metadata.create_all(engine, tables=tables)
    return engines


def _bundle(portable_id: str) -> PortableBundle:
    """Return one checksum-valid character fixture."""
    character = {
        "portable_id": portable_id,
        "name": "Luna",
        "botname": "Luna",
        "bot_personality": "curious",
        "backstory": "",
        "gender": "",
        "species": None,
        "identity_core": {"bio": "Test character."},
    }
    return PortableBundle(
        format="uwuchat.character",
        schema_version=1,
        revision=character_revision(character),
        character=character,
    )


def _assert_replay(engine, bundle) -> None:
    """Verify the same snapshot creates one ordinary chatbot only."""
    with Session(engine) as session:
        first = import_bundle(session, bundle)
        session.commit()
        second = import_bundle(session, bundle)
        session.commit()
        chatbot = session.query(Chatbot).one()
        assert first["created"] is True and second["created"] is False
        assert not chatbot.is_system_bot and not chatbot.use_tool_filter


def _assert_empty(engine) -> None:
    """Verify the separate tenant has no imported identity mapping."""
    with Session(engine) as session:
        assert session.query(Chatbot).count() == 0
        assert session.query(PortableIdentity).count() == 0
