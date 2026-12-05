"""Admin request to bind the configured Discord persona to a chatbot."""

from pydantic import BaseModel, Field


class DiscordPersonaLinkRequest(BaseModel):
    """Select an existing owned chatbot for one configured persona."""

    chatbot_id: int = Field(gt=0)
    discord_persona_name: str = Field(min_length=1, max_length=128)


__all__ = ["DiscordPersonaLinkRequest"]
