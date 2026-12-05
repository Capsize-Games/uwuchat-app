"""UwUChat dev-mode REST API — direct harness session control.

Mounted at ``/api/v1/uwuchat/dev``. Every endpoint requires a
superuser (``require_superuser``) and a Local Node process
(``dev_service.require_dev_node``); a hosted deployment refuses
all of it. WebSocket clients reach the same operations via the
RPC handlers in :mod:`dev_rpc` — the service layer owns the
gating, account-scoping, and harness dispatch so the two
transports cannot drift.
"""

from __future__ import annotations

import importlib

from fastapi import APIRouter, Depends, HTTPException

from extensions.auth.server.dependencies import require_superuser
from projects.uwuchat.server import dev_pipeline, dev_service
from projects.uwuchat.server.dev_common import (
    DevError,
    require_dev_node,
)
from projects.uwuchat.server.harnesses.registry import list_harnesses
from projects.uwuchat.server.routes._dev_schemas import (
    DevStartIn,
    HarnessListOut,
    PipelineStatusOut,
    SendToPipelineIn,
    SendToPipelineOut,
)
from projects.uwuchat.server.routes._headlesscode_schemas import (
    SessionOut,
)

router = APIRouter()


def _error(exc: DevError) -> HTTPException:
    """Map a service error onto an HTTP response."""
    return HTTPException(status_code=exc.status, detail=exc.message)


@router.get("/harnesses", response_model=HarnessListOut)
async def get_harnesses(
    account_id: int = Depends(require_superuser),
) -> HarnessListOut:
    """List the harnesses dev mode can dispatch to."""
    del account_id
    try:
        require_dev_node()
    except DevError as exc:
        raise _error(exc) from exc
    return HarnessListOut(harnesses=list_harnesses())


@router.post("/sessions", response_model=SessionOut, status_code=201)
async def start_session(
    payload: DevStartIn,
    account_id: int = Depends(require_superuser),
) -> SessionOut:
    """Start a harness session on one registered project."""
    try:
        result = await dev_service.start_dev_session(
            account_id,
            payload.project_id,
            payload.harness,
            payload.task,
            mode=payload.mode,
            model=payload.model,
            conversation_id=payload.conversation_id,
            chatbot_id=payload.chatbot_id,
            board_card_id=payload.board_card_id,
        )
    except DevError as exc:
        raise _error(exc) from exc
    return SessionOut(**result)


@router.post("/sessions/{session_id}/pause", response_model=SessionOut)
async def pause_session(
    session_id: str,
    account_id: int = Depends(require_superuser),
) -> SessionOut:
    """Pause one dev session via its harness."""
    return await _control(account_id, session_id, "pause")


@router.post("/sessions/{session_id}/resume", response_model=SessionOut)
async def resume_session(
    session_id: str,
    account_id: int = Depends(require_superuser),
) -> SessionOut:
    """Resume one paused dev session via its harness."""
    return await _control(account_id, session_id, "resume")


@router.post("/sessions/{session_id}/stop", response_model=SessionOut)
async def stop_session(
    session_id: str,
    account_id: int = Depends(require_superuser),
) -> SessionOut:
    """Stop one dev session via its harness (terminal)."""
    return await _control(account_id, session_id, "stop")


async def _control(
    account_id: int, session_id: str, action: str,
) -> SessionOut:
    """Run one control action through the service layer."""
    try:
        result = await dev_service.control_dev_session(
            account_id, session_id, action,
        )
    except DevError as exc:
        raise _error(exc) from exc
    return SessionOut(**result)


@router.post(
    "/sessions/{session_id}/send-to-pipeline",
    response_model=SendToPipelineOut,
)
async def send_to_pipeline(
    session_id: str,
    payload: SendToPipelineIn,
    account_id: int = Depends(require_superuser),
) -> SendToPipelineOut:
    """Freeze the session worktree into a Conductor ChangeSet."""
    try:
        result = await dev_pipeline.send_to_pipeline(
            account_id, session_id,
            board_card_id=payload.board_card_id,
        )
    except DevError as exc:
        raise _error(exc) from exc
    return SendToPipelineOut(**result)


@router.get(
    "/sessions/{session_id}/pipeline",
    response_model=PipelineStatusOut,
)
async def pipeline_status(
    session_id: str,
    account_id: int = Depends(require_superuser),
) -> PipelineStatusOut:
    """Return the session's Conductor changeset state."""
    try:
        result = await dev_pipeline.get_pipeline_status(
            account_id, session_id,
        )
    except DevError as exc:
        raise _error(exc) from exc
    return PipelineStatusOut(**result)


# Importing by name (not binding it) runs the @_rpc_register
# decorators in dev_rpc.py — same convention as headlesscode_routes.
importlib.import_module(f"{__package__}.dev_rpc")
