"""Versioned portable conversation turn schema."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PortableTurn(BaseModel):
    """One attributed conversation turn."""

    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant", "system"]
    content: str = Field(max_length=1_000_000)
    turn_index: int = Field(ge=0)
    created_at: datetime


__all__ = ["PortableTurn"]
