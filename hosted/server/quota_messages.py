"""Copy for the ``quota_exceeded`` stream event.

The streaming route (framework code) cannot hold product copy, so it
loads :func:`quota_exceeded_message` from the active project when one
is available and falls back to its own generic line otherwise.
UwUchat chat is never quota-gated, so this copy is only a fallback
for framework paths that still emit the event; it carries no trial
or upgrade prompt because there is nothing to buy.
"""

from __future__ import annotations

GENERIC_QUOTA_MESSAGE = (
    "You've reached your message limit for this period."
)
"""Fallback copy if a framework path still emits the event."""


def quota_exceeded_message(account_id: int) -> str:
    """Return the ``quota_exceeded`` message for *account_id*.

    Never raises and never reads quota state: there are no tiers or
    caps to describe, so the generic line is the whole answer.
    """
    del account_id
    return GENERIC_QUOTA_MESSAGE


__all__ = ["GENERIC_QUOTA_MESSAGE", "quota_exceeded_message"]
