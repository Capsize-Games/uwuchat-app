"""Versioned cumulative memory snapshot schema."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PortableMemory(BaseModel):
    """UwUChat's existing cumulative per-chatbot memory."""

    model_config = ConfigDict(extra="forbid")
    summary: str = Field(max_length=2_000_000)
    updated_at: datetime
    revision: str = Field(pattern="^[0-9a-f]{64}$")
    base_revision: str | None = Field(
        default=None, pattern="^[0-9a-f]{64}$"
    )


__all__ = ["PortableMemory"]
