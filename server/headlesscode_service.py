"""Core operations for the headlesscode REST/RPC endpoints.

Shared by the FastAPI routes (``routes/headlesscode_routes.py``) and
the WebSocket RPC handlers (``routes/headlesscode_rpc.py``) so the
account-scoping, validation, and dashboard-forward logic lives in one
place.  Every operation is scoped to ``headlesscode_projects.user_id
== account_id``; sessions resolve through their owning project, so a
caller of another account's session sees the same "not found" as a
caller of a nonexistent session.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Optional

from airunner_engine.conf import settings
from airunner_engine.conf.env_flags import is_offline_mode
from airunner_engine.database.session import session_scope
from projects.uwuchat.server.models.headlesscode_project import (
    HeadlesscodeProject,
)
from projects.uwuchat.server.models.headlesscode_session import (
    HeadlesscodeSession,
)
from projects.uwuchat.server.models.headlesscode_session_event import (
    HeadlesscodeSessionEvent,
)
from projects.uwuchat.server.routes._headlesscode_schemas import (
    to_event_out,
    to_project_out,
    to_session_out,
)

logger = logging.getLogger(__name__)

_TRUTHY = frozenset({"1", "true", "yes", "on"})


def _hosted_opt_in_enabled() -> bool:
    """Return True only when hosted headlesscode + allowed root are configured."""
    opted_in = os.environ.get("HEADLESSCODE_HOSTED_ENABLED", "").strip().lower()
    if opted_in not in _TRUTHY:
        return False
    return bool(_configured_allowed_root())


def require_headlesscode_enabled() -> None:
    """Enforce Local Node posture unless explicit hosted opt-in is configured."""
    if is_offline_mode():
        return
    if _hosted_opt_in_enabled():
        return
    raise HeadlesscodeError(
        "Headlesscode is only available on a local node or an explicitly "
        "opted-in hosted deployment with per-tenant root isolation",
        status=403,
    )


def _configured_allowed_root() -> str:
    """Return the configured allowed base workspace directory, if any."""
    root = os.environ.get("HEADLESSCODE_ALLOWED_ROOT", "").strip()
    if not root:
        root = str(settings.get("HEADLESSCODE_ALLOWED_ROOT", "") or "").strip()
    return root


def _configured_worktree_root() -> str:
    """Return the configured worktree base directory, if any."""
    root = os.environ.get("HEADLESSCODE_DASHBOARD_WORKTREE_ROOT", "").strip()
    if not root:
        root = str(
            settings.get("HEADLESSCODE_DASHBOARD_WORKTREE_ROOT", "") or ""
        ).strip()
    return root


def _scope_root_for_account(base_root: str, account_id: int) -> str:
    """Scope *base_root* to the tenant account when running in hosted mode."""
    real_base = os.path.realpath(base_root)
    if real_base == os.sep:
        raise HeadlesscodeError(
            "Configured workspace root cannot be '/'", status=403,
        )
    if is_offline_mode():
        return real_base
    return os.path.realpath(os.path.join(real_base, str(account_id)))


def _allowed_roots(
    account_id: int, *, include_worktree_root: bool = False,
) -> list[str]:
    """Return the canonicalized allowed root directories for *account_id*."""
    allowed_base = _configured_allowed_root()
    if not allowed_base:
        raise HeadlesscodeError(
            "HEADLESSCODE_ALLOWED_ROOT is not configured", status=403,
        )
    roots = [_scope_root_for_account(allowed_base, account_id)]
    if include_worktree_root:
        worktree_base = _configured_worktree_root()
        if worktree_base:
            roots.append(_scope_root_for_account(worktree_base, account_id))
    return roots


def canonicalize_allowed_path(
    account_id: int,
    raw_path: str,
    *,
    include_worktree_root: bool = False,
) -> str:
    """Canonicalize *raw_path* and require it to stay inside an allowed root."""
    cleaned = (raw_path or "").strip()
    if not cleaned:
        raise HeadlesscodeError("Path is required", status=400)
    if cleaned.startswith("~") or not os.path.isabs(cleaned):
        raise HeadlesscodeError("Path must be an absolute path", status=400)
    real_target = os.path.realpath(cleaned)
    roots = _allowed_roots(
        account_id, include_worktree_root=include_worktree_root,
    )
    for root in roots:
        try:
            if os.path.commonpath([root, real_target]) == root:
                return real_target
        except ValueError:
            continue
    raise HeadlesscodeError(
        "Path is outside the allowed workspace root", status=403,
    )


async def _resolve_workspace_root(
    repo_path: str, account_id: int = 0,
) -> str:
    """Return the dashboard-resolved disposable worktree for *repo_path*.

    Fail-closed: raises HeadlesscodeError if the dashboard is unreachable
    or fails to return a valid workspace within the allowed root.
    """
    from projects.uwuchat.server.headlesscode_client import (
        ensure_worktree,
    )

    try:
        resolved = await ensure_worktree(repo_path, account_id=account_id)
    except HeadlesscodeError:
        raise
    except Exception as exc:
        logger.warning(
            "Headlesscode: worktree resolution failed (%s)",
            type(exc).__name__,
        )
        raise HeadlesscodeError(
            "Workspace worktree resolution failed; refusing primary checkout fallback",
            status=502,
        ) from exc
    return canonicalize_allowed_path(
        account_id, resolved, include_worktree_root=True,
    )


class HeadlesscodeError(Exception):
    """Client-facing error carrying an HTTP-ish status code."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


def _load_project(session, account_id: int, project_id: int):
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


def _load_session_row(session, account_id: int, hc_session_id: str):
    """Return (session_row, project), or (None, None) when unknown."""
    row = (
        session.query(HeadlesscodeSession)
        .filter(
            HeadlesscodeSession.headlesscode_session_id == hc_session_id,
        )
        .first()
    )
    if row is None:
        return None, None
    project = _load_project(session, account_id, row.project_id)
    if project is None:
        return None, None
    return row, project


def list_projects(account_id: int) -> list[dict]:
    """Return the account's registered projects, oldest first."""
    require_headlesscode_enabled()
    with session_scope() as session:
        rows = (
            session.query(HeadlesscodeProject)
            .filter(
                HeadlesscodeProject.user_id == account_id,
                HeadlesscodeProject.deleted.is_(False),
            )
            .order_by(HeadlesscodeProject.created_at.asc())
            .all()
        )
        return [to_project_out(r).model_dump() for r in rows]


async def create_project(
    account_id: int,
    name: str,
    repo_path: str,
    workspace_root: str,
) -> dict:
    """Register a new project, raising HeadlesscodeError on conflict."""
    require_headlesscode_enabled()
    name = name.strip()
    repo_path = repo_path.strip()
    workspace_root = workspace_root.strip()
    if not name or not repo_path or not workspace_root:
        raise HeadlesscodeError(
            "name, repo_path and workspace_root are all required",
        )
    canonical_repo = canonicalize_allowed_path(account_id, repo_path)
    canonicalize_allowed_path(
        account_id, workspace_root, include_worktree_root=True,
    )
    resolved_workspace_root = await _resolve_workspace_root(
        canonical_repo, account_id=account_id,
    )
    with session_scope() as session:
        from airunner_engine.database.models.user import User

        if session.query(User).get(account_id) is None:
            session.add(User(id=account_id, username=f"user_{account_id}"))
            session.flush()

        duplicate = (
            session.query(HeadlesscodeProject)
            .filter(
                HeadlesscodeProject.user_id == account_id,
                HeadlesscodeProject.name == name,
                HeadlesscodeProject.deleted.is_(False),
            )
            .first()
        )
        if duplicate is not None:
            raise HeadlesscodeError(
                f"A project named '{name}' already exists", status=409,
            )
        row = HeadlesscodeProject(
            user_id=account_id,
            name=name,
            repo_path=canonical_repo,
            workspace_root=resolved_workspace_root,
        )
        session.add(row)
        session.commit()
        session.refresh(row)
        return to_project_out(row).model_dump()


async def update_project(
    account_id: int,
    project_id: int,
    name: str,
    repo_path: str,
    workspace_root: str,
) -> dict:
    """Update one of the account's registered projects."""
    require_headlesscode_enabled()
    name = name.strip()
    repo_path = repo_path.strip()
    workspace_root_clean = workspace_root.strip()
    if not name or not repo_path:
        raise HeadlesscodeError("name and repo_path are required")
    canonical_repo = canonicalize_allowed_path(account_id, repo_path)
    if workspace_root_clean:
        canonical_requested_ws = canonicalize_allowed_path(
            account_id, workspace_root_clean, include_worktree_root=True,
        )
    else:
        canonical_requested_ws = ""
    with session_scope() as session:
        row = _load_project(session, account_id, project_id)
        if row is None:
            raise HeadlesscodeError("Project not found", status=404)
        existing_repo = os.path.realpath(row.repo_path) if row.repo_path else ""
        existing_ws = row.workspace_root or ""
        repo_path_changed = existing_repo != canonical_repo
    if repo_path_changed or not existing_ws:
        resolved_workspace_root = await _resolve_workspace_root(
            canonical_repo, account_id=account_id,
        )
    else:
        canonical_existing_ws = canonicalize_allowed_path(
            account_id, existing_ws, include_worktree_root=True,
        )
        if canonical_requested_ws and canonical_requested_ws != canonical_existing_ws:
            raise HeadlesscodeError(
                "workspace_root cannot be overridden directly", status=403,
            )
        resolved_workspace_root = canonical_existing_ws
    with session_scope() as session:
        row = _load_project(session, account_id, project_id)
        if row is None:
            raise HeadlesscodeError("Project not found", status=404)
        row.name = name
        row.repo_path = canonical_repo
        row.workspace_root = resolved_workspace_root
        session.commit()
        session.refresh(row)
        return to_project_out(row).model_dump()


def delete_project(account_id: int, project_id: int) -> None:
    """Soft-delete one of the account's registered projects."""
    require_headlesscode_enabled()
    with session_scope() as session:
        row = _load_project(session, account_id, project_id)
        if row is None:
            raise HeadlesscodeError("Project not found", status=404)
        row.deleted = True
        session.commit()


def get_session_detail(
    account_id: int,
    hc_session_id: str,
) -> Optional[dict]:
    """Return session header + event transcript, or None when unknown."""
    require_headlesscode_enabled()
    with session_scope() as session:
        row, project = _load_session_row(session, account_id, hc_session_id)
        if row is None:
            return None
        events = (
            session.query(HeadlesscodeSessionEvent)
            .filter(HeadlesscodeSessionEvent.session_id == row.id)
            .order_by(HeadlesscodeSessionEvent.id.asc())
            .all()
        )
        return {
            "session": to_session_out(row, project).model_dump(),
            "events": [to_event_out(e).model_dump() for e in events],
        }


def _session_is_decision_blocked(session, session_row_id: int) -> bool:
    """Return whether the session's MOST RECENT event is an unanswered
    ``ask_followup_question``/``switch_mode`` escalation.
    """
    latest = (
        session.query(HeadlesscodeSessionEvent)
        .filter(HeadlesscodeSessionEvent.session_id == session_row_id)
        .order_by(HeadlesscodeSessionEvent.id.desc())
        .first()
    )
    if latest is None:
        return False
    raw = latest.raw_event or {}
    return raw.get("type") == "decision_blocked"


async def forward_session_message(
    account_id: int,
    hc_session_id: str,
    text: str,
) -> None:
    """Forward a mid-session message to the headlesscode dashboard."""
    require_headlesscode_enabled()
    text = text.strip()
    if not text:
        raise HeadlesscodeError("text is required")
    with session_scope() as session:
        row, project = _load_session_row(session, account_id, hc_session_id)
        if row is None:
            raise HeadlesscodeError("Session not found", status=404)
        repo_path = canonicalize_allowed_path(
            account_id, project.workspace_root, include_worktree_root=True,
        )
        decision_blocked = _session_is_decision_blocked(session, row.id)
    from projects.uwuchat.server.headlesscode_client import (
        answer_session,
        message_session,
    )

    try:
        if decision_blocked:
            await answer_session(
                hc_session_id, text, repo_path, account_id=account_id,
            )
        else:
            await message_session(
                hc_session_id, text, repo_path, account_id=account_id,
            )
    except Exception as exc:
        logger.warning(
            "Headlesscode message forward failed: hc=%s err=%s "
            "decision_blocked=%s",
            hc_session_id,
            type(exc).__name__,
            decision_blocked,
        )
        raise HeadlesscodeError(
            "The coding agent could not accept the message right now. "
            "Try again in a moment.",
            status=502,
        )
