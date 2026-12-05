"""Source conversation mapping for portable UwUChat snapshots."""

from airunner_engine.database.base import BaseModel
from sqlalchemy import (
    Column,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)


class PortableConversationMap(BaseModel):
    """Preserve source conversation IDs across bundle imports."""

    __tablename__ = "uwuchat_portable_conversations"
    __table_args__ = (
        UniqueConstraint("portable_id", "source_id"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    portable_id = Column(String(36), nullable=False, index=True)
    source_id = Column(String(36), nullable=False)
    conversation_id = Column(
        Integer,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )


__all__ = ["PortableConversationMap"]
