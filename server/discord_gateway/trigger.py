"""Pure trigger-detection logic - ported from social-manager's
`discord_bot.py`, unchanged.
"""

from __future__ import annotations

import discord


def is_triggered(
    bot_user_id: int, mentioned_ids: list[int], reply_to_id: int | None
) -> bool:
    """Return whether a message should get a reply.

    Triggers on an @mention or a reply to the bot's own messages;
    ignores everything else, the normal pattern for a Discord bot
    rather than replying to a whole channel's traffic.
    """
    return bot_user_id in mentioned_ids or reply_to_id == bot_user_id


def reply_target(message: discord.Message) -> int | None:
    """Return the author id of the message being replied to, if any."""
    ref = message.reference
    if ref is not None and isinstance(ref.resolved, discord.Message):
        return ref.resolved.author.id
    return None


def is_private_channel(channel: discord.abc.MessageableChannel) -> bool:
    """Return whether `channel` is hidden from @everyone.

    The same test Discord's own UI uses for a "private channel" -
    whether the default role can view it at all. A DM/group channel
    has no `@everyone` concept, so it counts as private by
    definition rather than by permission check.
    """
    if not isinstance(channel, discord.abc.GuildChannel | discord.Thread):
        return True
    everyone = channel.guild.default_role
    return not channel.permissions_for(everyone).view_channel
