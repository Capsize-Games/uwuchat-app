"""LLM tool: send_mattermost_message — post to the homeserver Mattermost.

Posts as the shared "uwuchat" bot account (MATTERMOST_BOT_TOKEN) by
default, or as a per-role bot account when `role` is given: each role
resolves its own token (MATTERMOST_BOT_TOKEN_<ROLE>) so Mattermost
renders each role as a visually distinct participant. Optional
per-role display name/avatar overrides
(MATTERMOST_ROLE_<ROLE>_DISPLAY_NAME / _ICON_URL) are sent as post
props when set; they take effect only if the homeserver enables post
username/icon overrides. Admin-only (real-world side effect, visible
to other real Mattermost users) — see the superuser check below.

All functions are <=20 lines.
"""

from __future__ import annotations

import logging
import os
import re
from typing import Annotated, Any
from urllib.parse import urlsplit

from airunner_engine.llm.core.tool_registry import ToolCategory, tool

logger = logging.getLogger(__name__)


def _env(name: str, default: str = "") -> str:
    """Return an env var, falling back to project settings, then default."""
    value = os.environ.get(name, "").strip()
    if value:
        return value
    from airunner_engine.conf import settings

    return str(settings.get(name, "") or "").strip() or default


def _role_suffix(role: str) -> str:
    """Map a role name to its MATTERMOST_BOT_TOKEN_<SUFFIX> suffix."""
    return re.sub(r"[^A-Z0-9]+", "_", role.strip().upper()).strip("_")


def _role_token_env(role: str) -> str:
    """Return the token env var name for *role*."""
    return f"MATTERMOST_BOT_TOKEN_{_role_suffix(role)}"


def _mattermost_config(role: str | None = None) -> dict[str, str] | None:
    """Return the Mattermost connection for *role*, or None if unset.

    A named role resolves its own bot token; a missing role token
    returns None just like a missing base configuration.
    """
    url = _env("MATTERMOST_URL")
    if role and role.strip():
        token = _env(_role_token_env(role))
    else:
        token = _env("MATTERMOST_BOT_TOKEN")
    if not url or not token:
        return None
    return {
        "url": url,
        "token": token,
        "team": _env("MATTERMOST_TEAM_NAME"),
        "default_channel": _env("MATTERMOST_DEFAULT_CHANNEL"),
    }


def _role_post_props(role: str) -> dict[str, str]:
    """Return create-post display overrides for *role* (may be empty)."""
    suffix = _role_suffix(role)
    display = _env(f"MATTERMOST_ROLE_{suffix}_DISPLAY_NAME")
    icon = _env(f"MATTERMOST_ROLE_{suffix}_ICON_URL")
    if not display and not icon:
        return {}
    props = {"from_webhook": "true"}
    if display:
        props["override_username"] = display
    if icon:
        props["override_icon_url"] = icon
    return props


def _build_driver(config: dict[str, str]):
    """Return a logged-in mattermostdriver.Driver for *config*."""
    from mattermostdriver import Driver

    parts = urlsplit(config["url"])
    driver = Driver({
        "url": parts.hostname,
        "token": config["token"],
        "scheme": parts.scheme or "https",
        "port": parts.port or (443 if parts.scheme != "http" else 80),
    })
    driver.login()
    return driver


def _resolve_channel_id(driver, config: dict[str, str], channel: str) -> str:
    """Return the channel id for *channel* (name) in the configured team."""
    team = driver.teams.get_team_by_name(config["team"])
    ch = driver.channels.get_channel_by_name_and_team_name(
        config["team"], channel,
    )
    del team
    return ch["id"]


@tool(
    name="send_mattermost_message",
    category=ToolCategory.SYSTEM,
    description=(
        "Post a message to a channel on the team's Mattermost workspace "
        "(a real chat tool other people use, separate from UwUChat). "
        "Admin-only. Use when the user explicitly asks to post/send/"
        "notify something in Mattermost or a named channel there. "
        "Pass role to post as that role's own bot account instead of "
        "the shared default bot."
    ),
    return_direct=False,
    requires_agent=True,
    keywords=[
        "mattermost", "post to mattermost", "notify the team",
        "send a message to", "channel message",
    ],
    input_examples=[
        {"message": "Deploy finished successfully."},
        {"channel": "off-topic", "message": "Anyone around?"},
        {
            "channel": "town-square",
            "message": "Nightly summary is ready.",
            "role": "herald",
        },
    ],
)
def send_mattermost_message(
    message: Annotated[str, "The message text to post."],
    channel: Annotated[
        str | None,
        "Channel name to post to. Omit for the configured default "
        "channel.",
    ] = None,
    role: Annotated[
        str | None,
        "Bot role to post as (per-role Mattermost bot account). "
        "Omit to post as the shared default bot.",
    ] = None,
    agent: Any = None,
) -> str:
    """Post *message* to Mattermost; admin-only, best-effort errors."""
    user = getattr(agent, "user", None) if agent else None
    if not getattr(user, "is_superuser", False):
        return (
            "I can't post to Mattermost — that's an admin-only action."
        )
    if not message.strip():
        return "I need actual message text to post."
    return _post_as_role(message, channel, role)


def _post_as_role(
    message: str, channel: str | None, role: str | None,
) -> str:
    """Post *message* via the default or *role* bot account."""
    config = _mattermost_config(role)
    if config is None:
        return _not_configured_message(role)
    target = (channel or config["default_channel"]).strip()
    if not target:
        return "No channel given and no default channel is configured."
    failure = _attempt_post(config, target, message, role)
    if failure is not None:
        return failure
    if role and role.strip():
        return f"Posted to Mattermost #{target} as {role}."
    return f"Posted to Mattermost #{target}."


def _post_options(
    channel_id: str, message: str, role: str | None,
) -> dict[str, Any]:
    """Return create-post options, with *role* overrides when set."""
    options: dict[str, Any] = {
        "channel_id": channel_id,
        "message": message,
    }
    if role and role.strip():
        props = _role_post_props(role)
        if props:
            options["props"] = props
    return options


def _attempt_post(
    config: dict[str, str],
    target: str,
    message: str,
    role: str | None,
) -> str | None:
    """Post via a driver; return None, or the failure message."""
    try:
        driver = _build_driver(config)
        channel_id = _resolve_channel_id(driver, config, target)
        driver.posts.create_post(
            options=_post_options(channel_id, message, role),
        )
    except Exception as exc:
        logger.warning(
            "Mattermost post failed: channel=%s err=%s",
            target, type(exc).__name__,
        )
        return (
            f"Couldn't post to Mattermost channel '{target}' — "
            "check the channel name and bot permissions."
        )
    return None


def _not_configured_message(role: str | None) -> str:
    """Return the not-configured error for the default or *role* bot."""
    if role and role.strip():
        return (
            f"No Mattermost bot is configured for role '{role}' "
            f"({_role_token_env(role)} missing)."
        )
    return (
        "Mattermost isn't configured on this server "
        "(MATTERMOST_URL / MATTERMOST_BOT_TOKEN missing)."
    )
