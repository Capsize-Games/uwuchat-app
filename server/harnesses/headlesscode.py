"""Headlesscode harness: the dashboard control plane as a Harness.

Thin adapter over :mod:`headlesscode_client` — the same dashboard
calls the chat launch path already uses (``POST /api/session/start``
and friends). Start goes through ``headlesscode_client.start_session``
exactly like ``tasks/headlesscode_tasks``; pause/resume/stop forward
to the dashboard's session-control endpoints.
"""

from __future__ import annotations

from typing import Any

from projects.uwuchat.server.harnesses.base import StartedSession


class HeadlesscodeHarness:
    """Harness backed by the headlesscode dashboard."""

    id = "headlesscode"
    label = "Headlesscode"
    available = True
    supports_pause = True

    async def start(
        self,
        workspace: str,
        task: str,
        mode: str | None,
        model: str | None = None,
    ) -> StartedSession:
        """Launch a detached session via the dashboard."""
        from projects.uwuchat.server.headlesscode_client import (
            start_session,
        )

        body = await start_session(
            repo=workspace, task=task, mode=mode,
        )
        return StartedSession(
            session_id=str(body.get("sessionId") or ""),
            mode=body.get("mode") or mode,
        )

    async def send(
        self, session_id: str, workspace: str, text: str,
    ) -> dict[str, Any]:
        """Inject a mid-session message (overwrite-with-latest)."""
        from projects.uwuchat.server.headlesscode_client import (
            message_session,
        )

        return await message_session(session_id, text, workspace)

    async def pause(
        self, session_id: str, workspace: str,
    ) -> dict[str, Any]:
        """Pause the session between iterations."""
        from projects.uwuchat.server.headlesscode_client import (
            pause_session,
        )

        return await pause_session(session_id, workspace)

    async def resume(
        self, session_id: str, workspace: str,
    ) -> dict[str, Any]:
        """Resume a paused session."""
        from projects.uwuchat.server.headlesscode_client import (
            resume_session,
        )

        return await resume_session(session_id, workspace)

    async def stop(
        self, session_id: str, workspace: str,
    ) -> dict[str, Any]:
        """Terminate the session via the dashboard stop endpoint."""
        from projects.uwuchat.server.headlesscode_client import (
            stop_session,
        )

        return await stop_session(session_id, workspace)

    async def events(
        self, session_id: str, workspace: str, since: int,
    ) -> dict[str, Any]:
        """Poll the session's event feed past offset *since*."""
        from projects.uwuchat.server.headlesscode_client import (
            get_session_events,
        )

        return await get_session_events(session_id, workspace, since)


__all__ = ["HeadlesscodeHarness"]
