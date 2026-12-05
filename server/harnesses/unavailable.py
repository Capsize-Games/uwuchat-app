"""Registry placeholder for harnesses without a working adapter.

Muse and Codex are one-shot/subprocess CLIs today; driving them
needs a host-agent that owns the subprocess on the operator's
machine (tracked as a follow-up). They stay visible in the
registry so the client can show them disabled and labelled, but
every operation refuses with :class:`NotYetAvailableError`
instead of faking a session.
"""

from __future__ import annotations

from typing import Any

from projects.uwuchat.server.harnesses.base import (
    NotYetAvailableError,
    StartedSession,
)


class UnavailableHarness:
    """A named harness whose adapter does not exist yet."""

    available = False
    supports_pause = False

    def __init__(self, harness_id: str, label: str) -> None:
        self.id = harness_id
        self.label = label

    def _unavailable(self) -> NotYetAvailableError:
        """Build the refusal every operation on this harness raises."""
        return NotYetAvailableError(
            f"The {self.label} harness is not available yet: it "
            "needs the host-agent follow-up that runs the CLI as a "
            "managed subprocess on this machine. Use the "
            "Headlesscode harness for now."
        )

    async def start(
        self,
        workspace: str,
        task: str,
        mode: str | None,
        model: str | None = None,
    ) -> StartedSession:
        """Refuse: no adapter exists to launch this harness."""
        raise self._unavailable()

    async def send(
        self, session_id: str, workspace: str, text: str,
    ) -> dict[str, Any]:
        """Refuse: no adapter exists for this harness."""
        raise self._unavailable()

    async def pause(
        self, session_id: str, workspace: str,
    ) -> dict[str, Any]:
        """Refuse: no adapter exists for this harness."""
        raise self._unavailable()

    async def resume(
        self, session_id: str, workspace: str,
    ) -> dict[str, Any]:
        """Refuse: no adapter exists for this harness."""
        raise self._unavailable()

    async def stop(
        self, session_id: str, workspace: str,
    ) -> dict[str, Any]:
        """Refuse: no adapter exists for this harness."""
        raise self._unavailable()

    async def events(
        self, session_id: str, workspace: str, since: int,
    ) -> dict[str, Any]:
        """Refuse: no adapter exists for this harness."""
        raise self._unavailable()


__all__ = ["UnavailableHarness"]
