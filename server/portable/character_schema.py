"""Portable fields owned by an existing UwUChat chatbot identity."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PortableCharacter(BaseModel):
    """The shared character fields in AIRunner's Chatbot row."""

    model_config = ConfigDict(extra="forbid")
    portable_id: UUID
    name: str = Field(min_length=1, max_length=255)
    botname: str = Field(default="", max_length=255)
    bot_personality: str = Field(default="", max_length=100_000)
    backstory: str = Field(default="", max_length=100_000)
    gender: str = Field(default="", max_length=80)
    species: str | None = Field(default=None, max_length=120)
    identity_core: dict[str, Any] | str | None = None


__all__ = ["PortableCharacter"]
