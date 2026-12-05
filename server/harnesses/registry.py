"""The dev-mode harness registry.

Single source of truth for which harnesses the dev routes can
dispatch to and what the client's harness dropdown shows.
Dispatch is by harness id (stored on each session row); an
unknown id is a 400, never a silent fallback to headlesscode.
"""

from __future__ import annotations

from projects.uwuchat.server.harnesses.base import (
    Harness,
    HarnessError,
    harness_info,
)
from projects.uwuchat.server.harnesses.headlesscode import (
    HeadlesscodeHarness,
)
from projects.uwuchat.server.harnesses.unavailable import (
    UnavailableHarness,
)

HARNESSES: dict[str, Harness] = {
    "headlesscode": HeadlesscodeHarness(),
    "muse": UnavailableHarness("muse", "Muse"),
    "codex": UnavailableHarness("codex", "Codex"),
}

DEFAULT_HARNESS_ID = "headlesscode"


def get_harness(harness_id: str | None) -> Harness:
    """Return the harness named *harness_id* (default when blank).

    Raises HarnessError(400) for an id not in the registry.
    """
    key = (harness_id or DEFAULT_HARNESS_ID).strip().lower()
    harness = HARNESSES.get(key)
    if harness is None:
        known = ", ".join(sorted(HARNESSES))
        raise HarnessError(
            f"Unknown harness {harness_id!r}. Known: {known}.",
        )
    return harness


def supports_pause(harness_id: str | None) -> bool:
    """Return whether *harness_id* can pause (False when unknown)."""
    harness = HARNESSES.get((harness_id or "").strip().lower())
    return bool(harness and harness.supports_pause)


def list_harnesses() -> list[dict]:
    """Return registry metadata for the client dropdown."""
    return [harness_info(h).to_dict() for h in HARNESSES.values()]


__all__ = [
    "DEFAULT_HARNESS_ID",
    "HARNESSES",
    "get_harness",
    "list_harnesses",
    "supports_pause",
]
