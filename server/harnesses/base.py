"""Harness interface for UwUChat dev-mode coding sessions.

One small protocol every coding harness (headlesscode today,
host-agent-backed harnesses later) implements, so the dev routes
and client controls never special-case a backend. A harness owns
the lifecycle of one external coding session: start it, send it a
mid-session message, pause/resume/stop it, and read its events.

``supports_pause`` is a real capability bit, not decoration:
one-shot subprocess CLIs cannot pause between iterations, and the
client disables Pause for them instead of faking it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable


class HarnessError(Exception):
    """Client-facing harness failure carrying an HTTP-ish status."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


class NotYetAvailableError(HarnessError):
    """The named harness has no working adapter yet (501)."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status=501)


@dataclass(frozen=True)
class StartedSession:
    """What a successful harness start returns."""

    session_id: str
    mode: str | None = None


@dataclass(frozen=True)
class HarnessInfo:
    """Registry metadata for the client's harness dropdown."""

    id: str
    label: str
    available: bool
    supports_pause: bool

    def to_dict(self) -> dict[str, Any]:
        """Serialise for the dev API."""
        return {
            "id": self.id,
            "label": self.label,
            "available": self.available,
            "supports_pause": self.supports_pause,
        }


@runtime_checkable
class Harness(Protocol):
    """Lifecycle protocol for one external coding-session backend."""

    id: str
    label: str
    available: bool
    supports_pause: bool

    async def start(
        self,
        workspace: str,
        task: str,
        mode: str | None,
        model: str | None = None,
    ) -> StartedSession:
        """Launch a session in *workspace* for *task*."""
        ...

    async def send(
        self, session_id: str, workspace: str, text: str,
    ) -> dict[str, Any]:
        """Inject a mid-session user message."""
        ...

    async def pause(
        self, session_id: str, workspace: str,
    ) -> dict[str, Any]:
        """Pause the session between iterations."""
        ...

    async def resume(
        self, session_id: str, workspace: str,
    ) -> dict[str, Any]:
        """Resume a paused session."""
        ...

    async def stop(
        self, session_id: str, workspace: str,
    ) -> dict[str, Any]:
        """Terminate the session; it cannot be resumed after this."""
        ...

    async def events(
        self, session_id: str, workspace: str, since: int,
    ) -> dict[str, Any]:
        """Return the session's events newer than offset *since*."""
        ...


def harness_info(harness: Harness) -> HarnessInfo:
    """Return *harness*'s registry metadata."""
    return HarnessInfo(
        id=harness.id,
        label=harness.label,
        available=harness.available,
        supports_pause=harness.supports_pause,
    )


__all__ = [
    "Harness",
    "HarnessError",
    "HarnessInfo",
    "NotYetAvailableError",
    "StartedSession",
    "harness_info",
]
