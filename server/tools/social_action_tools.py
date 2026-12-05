"""LLM tools: post_to_bluesky, send_discord_message.

Real-world side effects on real, named, pre-configured accounts - not
a per-tenant/per-chatbot concept the way persona memory is. Admin-only,
same pattern as mattermost_tools.py's send_mattermost_message.
"""

from __future__ import annotations

from typing import Annotated, Any

from airunner_engine.llm.core.tool_registry import ToolCategory, tool
from airunner_engine.utils.async_utils import run_async

from extensions.social.server.provider import SocialProvider

_ADMIN_ONLY = "That's an admin-only action."


def _is_admin(agent: Any) -> bool:
    user = getattr(agent, "user", None) if agent else None
    return bool(getattr(user, "is_superuser", False))


def _match_label(
    accounts: list[dict[str, Any]], label: str | None
) -> dict[str, Any] | None:
    if not accounts:
        return None
    if label is None:
        return accounts[0]
    matches = [a for a in accounts if a["label"] == label]
    return matches[0] if matches else None


@tool(
    name="post_to_bluesky",
    category=ToolCategory.SYSTEM,
    description=(
        "Post to a configured Bluesky account. Admin-only. Use when "
        "the user explicitly asks to post/share something on Bluesky."
    ),
    return_direct=False,
    requires_agent=True,
    defer_loading=True,
    keywords=["bluesky", "post", "share on bluesky"],
    input_examples=[{"text": "Shipped a new feature today."}],
)
def post_to_bluesky(
    text: Annotated[str, "The post text."],
    account_label: Annotated[
        str | None,
        "Which configured Bluesky account to post as, by its label. "
        "Omit to use the only configured account.",
    ] = None,
    agent: Any = None,
) -> str:
    """Post `text` to Bluesky; admin-only, best-effort errors."""
    if not _is_admin(agent):
        return _ADMIN_ONLY
    provider = SocialProvider()
    accounts = run_async(provider.list_bluesky_accounts())
    account = _match_label(accounts, account_label)
    if account is None:
        return "No matching Bluesky account is configured."
    run_async(provider.post_bluesky(account["id"], text))
    return f"Posted to Bluesky as {account['label']}."


@tool(
    name="send_discord_message",
    category=ToolCategory.SYSTEM,
    description=(
        "Send a message to a configured Discord server's channel. "
        "Admin-only. Use when the user explicitly asks to post/send/"
        "notify something in Discord."
    ),
    return_direct=False,
    requires_agent=True,
    defer_loading=True,
    keywords=["discord", "send", "notify", "channel message"],
    input_examples=[{"text": "Deploy finished successfully."}],
)
def send_discord_message(
    text: Annotated[str, "The message text to send."],
    server_label: Annotated[
        str | None,
        "Which configured Discord server to send to, by its label. "
        "Omit to use the only configured server.",
    ] = None,
    channel_id: Annotated[
        str | None,
        "Channel id to send to. Omit for the server's own default "
        "(test) channel.",
    ] = None,
    agent: Any = None,
) -> str:
    """Send `text` to Discord; admin-only, best-effort errors."""
    if not _is_admin(agent):
        return _ADMIN_ONLY
    provider = SocialProvider()
    servers = run_async(provider.list_discord_servers())
    server = _match_label(servers, server_label)
    if server is None:
        return "No matching Discord server is configured."
    run_async(provider.send_discord_message(server["id"], text, channel_id))
    return f"Sent to Discord ({server['label']})."
