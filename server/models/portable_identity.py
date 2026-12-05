"""Stable portable IDs for UwUChat's existing chatbot identities."""

from airunner_engine.database.base import BaseModel
from sqlalchemy import Column, ForeignKey, Integer, String


class PortableIdentity(BaseModel):
    """Map one tenant-owned chatbot to its cross-install character ID.

    The chatbot remains the source of truth for character identity and
    AgentMemory remains its shared cumulative memory. This row supplies only
    a stable public identifier for versioned export/import bundles.
    """

    __tablename__ = "uwuchat_portable_identities"

    id = Column(Integer, primary_key=True, autoincrement=True)
    chatbot_id = Column(
        Integer,
        ForeignKey("chatbots.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    portable_id = Column(String(36), nullable=False, unique=True, index=True)
    identity_revision = Column(String(64), nullable=True)
    memory_revision = Column(String(64), nullable=True)


__all__ = ["PortableIdentity"]
