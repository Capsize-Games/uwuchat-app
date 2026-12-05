"""Bot-token fetch, via capsize-social's own gateway-token endpoint."""

from __future__ import annotations

from extensions.social.server.provider import SocialProvider


async def fetch_gateway_token(server_id: int) -> str:
    """Return the decrypted bot token for `server_id`.

    A plain `await` - this package runs natively inside the FastAPI
    event loop, unlike the sync `@tool` wrappers elsewhere in uwuchat
    that need `run_async` to bridge into one.
    """
    provider = SocialProvider()
    return await provider.get_discord_gateway_token(server_id)
