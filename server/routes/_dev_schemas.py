"""Pydantic wire schemas for the dev-mode session API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from projects.uwuchat.server.routes._headlesscode_schemas import (
    SessionOut,
)


class DevStartIn(BaseModel):
    """Body for starting one dev session directly."""

    project_id: int
    harness: str = "headlesscode"
    task: str
    mode: str | None = None
    model: str | None = None
    conversation_id: int | None = None
    chatbot_id: int | None = None
    board_card_id: str | None = None


class HarnessOut(BaseModel):
    """One registry entry for the client's harness dropdown."""

    id: str
    label: str
    available: bool
    supports_pause: bool


class HarnessListOut(BaseModel):
    """All registry entries."""

    harnesses: list[HarnessOut]


class SendToPipelineIn(BaseModel):
    """Body for the send-to-pipeline handoff."""

    board_card_id: str | None = None


class SendToPipelineOut(BaseModel):
    """Session header plus the Conductor changeset it became."""

    session: SessionOut
    changeset: dict[str, Any]


class PipelineStatusOut(BaseModel):
    """Whether the session was sent, and its changeset state."""

    sent: bool
    change_id: str | None = None
    changeset: dict[str, Any] | None = None


__all__ = [
    "DevStartIn",
    "HarnessListOut",
    "HarnessOut",
    "PipelineStatusOut",
    "SendToPipelineIn",
    "SendToPipelineOut",
]
