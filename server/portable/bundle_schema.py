"""Envelope schema for one versioned portable character snapshot."""

from pydantic import BaseModel, ConfigDict, Field

from projects.uwuchat.server.portable.character_schema import (
    PortableCharacter,
)
from projects.uwuchat.server.portable.conversation_schema import (
    PortableConversation,
)
from projects.uwuchat.server.portable.memory_schema import PortableMemory


class PortableBundle(BaseModel):
    """Complete character snapshot accepted by import and sync routes."""

    model_config = ConfigDict(extra="forbid")
    format: str = Field(pattern=r"^uwuchat\.character$")
    schema_version: int = Field(ge=1, le=1)
    revision: str = Field(pattern="^[0-9a-f]{64}$")
    base_revision: str | None = Field(
        default=None, pattern="^[0-9a-f]{64}$"
    )
    character: PortableCharacter
    memory: PortableMemory | None = None
    conversations: list[PortableConversation] = Field(
        default_factory=list, max_length=10000
    )


__all__ = ["PortableBundle"]
