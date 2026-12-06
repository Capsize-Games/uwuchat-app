"""UwUChat headlesscode REST API — project registry, sessions, injection.

Mounted at ``/api/v1/uwuchat/headlesscode``. Thin FastAPI wrapper over
:mod:`headlesscode_service`; every endpoint is gated by
:func:`require_superuser` and Local Node posture (or explicit hosted
opt-in with per-tenant isolation). WebSocket clients reach the same
operations via the RPC handlers in :mod:`headlesscode_rpc` — the service
layer owns all account-scoping and validation so the two transports
can't drift.
"""

from __future__ import annotations

import importlib

from fastapi import APIRouter, Depends, HTTPException

from extensions.auth.server.dependencies import require_superuser
from projects.uwuchat.server import headlesscode_service as hc
from projects.uwuchat.server.headlesscode_service import HeadlesscodeError
from projects.uwuchat.server.routes._headlesscode_schemas import (
    MessageIn,
    MessageOut,
    ProjectIn,
    ProjectListOut,
    ProjectOut,
    SessionDetailOut,
)

router = APIRouter()


def _error(exc: HeadlesscodeError) -> HTTPException:
    """Map a service error onto an HTTP response."""
    return HTTPException(status_code=exc.status, detail=exc.message)


@router.get("/projects", response_model=ProjectListOut)
async def list_projects(
    account_id: int = Depends(require_superuser),
) -> ProjectListOut:
    """Return the authenticated superuser's registered projects."""
    try:
        return ProjectListOut(projects=hc.list_projects(account_id))
    except HeadlesscodeError as exc:
        raise _error(exc) from exc


@router.post("/projects", response_model=ProjectOut, status_code=201)
async def create_project(
    payload: ProjectIn,
    account_id: int = Depends(require_superuser),
) -> ProjectOut:
    """Register a new project for the authenticated superuser."""
    try:
        return ProjectOut(**await hc.create_project(
            account_id,
            payload.name,
            payload.repo_path,
            payload.workspace_root,
        ))
    except HeadlesscodeError as exc:
        raise _error(exc) from exc


@router.patch("/projects/{project_id}", response_model=ProjectOut)
async def update_project(
    project_id: int,
    payload: ProjectIn,
    account_id: int = Depends(require_superuser),
) -> ProjectOut:
    """Update one of the superuser's registered projects."""
    try:
        return ProjectOut(**await hc.update_project(
            account_id, project_id,
            payload.name, payload.repo_path, payload.workspace_root,
        ))
    except HeadlesscodeError as exc:
        raise _error(exc) from exc


@router.delete("/projects/{project_id}", status_code=204)
async def delete_project(
    project_id: int,
    account_id: int = Depends(require_superuser),
) -> None:
    """Soft-delete one of the superuser's registered projects."""
    try:
        hc.delete_project(account_id, project_id)
    except HeadlesscodeError as exc:
        raise _error(exc) from exc


@router.get("/sessions/{session_id}", response_model=SessionDetailOut)
async def get_session_detail(
    session_id: str,
    account_id: int = Depends(require_superuser),
) -> SessionDetailOut:
    """Return one session's header plus its durable event transcript."""
    try:
        detail = hc.get_session_detail(account_id, session_id)
    except HeadlesscodeError as exc:
        raise _error(exc) from exc
    if detail is None:
        raise HTTPException(404, "Session not found")
    return SessionDetailOut(**detail)


@router.post("/sessions/{session_id}/message", response_model=MessageOut)
async def inject_session_message(
    session_id: str,
    payload: MessageIn,
    account_id: int = Depends(require_superuser),
) -> MessageOut:
    """Forward a mid-session message to a running headlesscode session."""
    try:
        await hc.forward_session_message(
            account_id, session_id, payload.text,
        )
    except HeadlesscodeError as exc:
        raise _error(exc) from exc
    return MessageOut(ok=True, session_id=session_id)


# Importing by name (not binding it) runs the @_rpc_register decorators
# in headlesscode_rpc.py — same convention as email/routes.py.
importlib.import_module(f"{__package__}.headlesscode_rpc")
