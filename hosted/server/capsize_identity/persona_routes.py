"""Admin-only explicit link between one Discord persona and an UwU."""

from fastapi import APIRouter, Depends

from extensions.auth.server.dependencies import require_superuser
from projects.uwuchat_hosted.server.capsize_identity.persona_identity import (
    link_discord_persona,
    unlink_discord_persona,
)
from projects.uwuchat_hosted.server.capsize_identity.persona_link_request import (
    DiscordPersonaLinkRequest,
)

router = APIRouter()


@router.put("/discord-persona")
async def set_discord_persona_link(
    body: DiscordPersonaLinkRequest,
    account_id: int = Depends(require_superuser),
) -> dict:
    """Bind the active configured Discord name to this admin's chatbot."""
    return link_discord_persona(
        account_id, body.chatbot_id, body.discord_persona_name
    )


@router.delete("/discord-persona/{chatbot_id}")
async def delete_discord_persona_link(
    chatbot_id: int,
    account_id: int = Depends(require_superuser),
) -> dict:
    """Remove the alias while retaining distinct room and memory records."""
    return unlink_discord_persona(account_id, chatbot_id)


__all__ = ["router"]
