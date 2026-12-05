"""Shared gating and row-loading helpers for dev-mode services.

Every dev entry point is gated twice: the transport layer
enforces superuser, and :func:`require_dev_node` enforces the
Local Node posture here, so a hosted process refuses dev
sessions outright. Workspace resolution is fail-closed: unlike
project registration (which falls back to ``repo_path`` when the
dashboard is down), a dev session never runs against a
project's primary checkout.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from airunner_engine.conf.env_flags import is_offline_mode
from airunner_engine.database.session import session_scope

from projects.uwuchat.server.harnesses.base import HarnessError
from projects.uwuchat.server.models.headlesscode_project import (
    HeadlesscodeProject,
)
from projects.uwuchat.server.models.headlesscode_session import (
    HeadlesscodeSession,
)
from projects.uwuchat.server.routes._headlesscode_schemas import (
    to_session_out,
)


class DevError(HarnessError):
    """Client-facing dev-mode error carrying an HTTP-ish status."""


def require_dev_node() -> None:
    """Refuse (403) outside the Local Node posture.

    Mirrors capsize_identity's ``require_local_node`` check, but
    answers 403: on a local node the caller is the operator, and
    "this deployment cannot run dev sessions" is the useful truth.
    """
    if not is_offline_mode():
        raise DevError(
            "Dev mode is only available on a local node.",
            status=403,
        )


def load_owned_project(
    session: Any, account_id: int, project_id: int,
) -> HeadlesscodeProject | None:
    """Return the account's project row, or None when not owned."""
    return (
        session.query(HeadlesscodeProject)
        .filter(
            HeadlesscodeProject.id == project_id,
            HeadlesscodeProject.user_id == account_id,
            HeadlesscodeProject.deleted.is_(False),
        )
        .first()
    )


def load_owned_session(
    session: Any, account_id: int, hc_session_id: str,
) -> tuple[HeadlesscodeSession, HeadlesscodeProject] | tuple[None, None]:
    """Return (session_row, project) scoped to *account_id*."""
    row = (
        session.query(HeadlesscodeSession)
        .filter(
            HeadlesscodeSession.headlesscode_session_id
            == hc_session_id,
        )
        .first()
    )
    if row is None:
        return None, None
    project = load_owned_project(session, account_id, row.project_id)
    if project is None:
        return None, None
    return row, project


def resolve_workspace(project: HeadlesscodeProject) -> str:
    """Return *project*'s disposable worktree, or raise DevError.

    Fail-closed: the stored ``workspace_root`` must be set, must
    exist, and must differ from ``repo_path`` (equality means the
    dashboard worktree resolution fell back at registration time
    and the "workspace" is the primary checkout itself).
    """
    workspace = (project.workspace_root or "").strip()
    if not workspace:
        raise DevError(
            "This project has no resolved workspace worktree. "
            "Re-register it while the headlesscode dashboard is "
            "running, then try again.",
            status=409,
        )
    if Path(workspace) == Path(project.repo_path):
        raise DevError(
            "Refusing to run a dev session in the project's "
            "primary checkout: its workspace worktree was never "
            "resolved. Re-register the project while the "
            "headlesscode dashboard is running.",
            status=409,
        )
    if not Path(workspace).is_dir():
        raise DevError(
            "The project's workspace worktree does not exist on "
            "disk. Re-register the project, then try again.",
            status=409,
        )
    return workspace


def session_out(account_id: int, hc_session_id: str) -> dict:
    """Return one owned session's current wire dict."""
    with session_scope() as session:
        row, project = load_owned_session(
            session, account_id, hc_session_id,
        )
        if row is None:
            raise DevError("Session not found", status=404)
        return to_session_out(row, project).model_dump()


__all__ = [
    "DevError",
    "load_owned_project",
    "load_owned_session",
    "require_dev_node",
    "resolve_workspace",
    "session_out",
]
