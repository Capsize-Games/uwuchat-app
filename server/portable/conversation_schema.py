"""Versioned portable conversation schema."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from projects.uwuchat.server.portable.turn_schema import PortableTurn


class PortableConversation(BaseModel):
    """A conversation with its original room and session attribution."""

    model_config = ConfigDict(extra="forbid")
    source_id: UUID
    title: str | None = Field(default=None, max_length=1000)
    key: str | None = Field(default=None, max_length=1000)
    session_id: int | None = None
    value: list[dict[str, Any]] = Field(default_factory=list)
    user_name: str = Field(default="", max_length=120)
    chatbot_name: str = Field(default="", max_length=120)
    updated_at: datetime | None = None
    turns: list[PortableTurn] = Field(default_factory=list, max_length=100000)


__all__ = ["PortableConversation"]
