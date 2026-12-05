"""WebSocket RPC handlers for the dev-mode session endpoints.

The client's ``request()`` helper sends RPC messages over the
shared ``/api/v1/events`` WebSocket — this module is what the
client's ``devMode.ts`` actually talks to; ``dev_routes.py`` is
the matching HTTP surface. Both wrap :mod:`dev_service` /
:mod:`dev_pipeline`.

Gating mirrors the HTTP path exactly: superuser (checked here,
same pattern as ``code_mode_rpc``) plus Local Node (checked in
the service layer). Contributed through
``UwuchatExtension.rpc_modules``.
"""

from __future__ import annotations

from typing import Any

from airunner_engine.api.routes.events_rpc import _rpc_register
from sqlalchemy.exc import SQLAlchemyError

from projects.uwuchat.server import dev_pipeline, dev_service
from projects.uwuchat.server.dev_common import (
    DevError,
    require_dev_node,
)
from projects.uwuchat.server.harnesses.registry import list_harnesses

_BASE = "/api/v1/uwuchat/dev"


def _require_superuser(ws: Any) -> int | None:
    """Return the authenticated account_id if superuser, or None."""
    try:
        from airunner_engine.api.ws_tenant import resolve_ws_tenant

        _tenant, account_id = resolve_ws_tenant(ws)
        if account_id is None:
            return None
        from extensions.auth.server.models import Account

        acct = Account.objects.get(account_id)
        if acct is None or not getattr(acct, "is_superuser", False):
            return None
        return account_id
    except (
        ImportError, AttributeError, TypeError, ValueError,
        SQLAlchemyError,
    ):
        return None


def _gate(ws: Any) -> tuple[int | None, dict[str, Any] | None]:
    """Return (account_id, None) or (None, error response)."""
    account_id = _require_superuser(ws)
    if account_id is None:
        return None, {
            "status": 403, "body": {"error": "Admin access required"},
        }
    return account_id, None


def _error(exc: DevError) -> dict[str, Any]:
    """Map a service error onto an RPC response."""
    return {"status": exc.status, "body": {"error": exc.message}}


def _session_id(kw: dict[str, Any]) -> str:
    """Return the session_id path parameter."""
    return str(kw.get("path_params", {}).get("session_id", ""))


@_rpc_register("GET", f"{_BASE}/harnesses")
async def _rpc_list_harnesses(
    body: dict, ws: Any, **kw: Any,
) -> dict[str, Any]:
    """RPC handler: list the registered harnesses."""
    del body
    _account_id, denied = _gate(ws)
    if denied is not None:
        return denied
    try:
        require_dev_node()
    except DevError as exc:
        return _error(exc)
    return {"status": 200, "body": {"harnesses": list_harnesses()}}


@_rpc_register("POST", f"{_BASE}/sessions")
async def _rpc_start_session(
    body: dict, ws: Any, **kw: Any,
) -> dict[str, Any]:
    """RPC handler: start one dev session."""
    account_id, denied = _gate(ws)
    if denied is not None:
        return denied
    try:
        result = await dev_service.start_dev_session(
            account_id,
            int(body.get("project_id", 0)),
            str(body.get("harness", "headlesscode")),
            str(body.get("task", "")),
            mode=body.get("mode"),
            conversation_id=body.get("conversation_id"),
            chatbot_id=body.get("chatbot_id"),
            board_card_id=body.get("board_card_id"),
        )
    except DevError as exc:
        return _error(exc)
    return {"status": 201, "body": result}


async def _rpc_control(
    ws: Any, kw: dict[str, Any], action: str,
) -> dict[str, Any]:
    """Shared pause/resume/stop RPC body."""
    account_id, denied = _gate(ws)
    if denied is not None:
        return denied
    try:
        result = await dev_service.control_dev_session(
            account_id, _session_id(kw), action,
        )
    except DevError as exc:
        return _error(exc)
    return {"status": 200, "body": result}


@_rpc_register("POST", f"{_BASE}/sessions/{{session_id}}/pause")
async def _rpc_pause_session(
    body: dict, ws: Any, **kw: Any,
) -> dict[str, Any]:
    """RPC handler: pause one dev session."""
    del body
    return await _rpc_control(ws, kw, "pause")


@_rpc_register("POST", f"{_BASE}/sessions/{{session_id}}/resume")
async def _rpc_resume_session(
    body: dict, ws: Any, **kw: Any,
) -> dict[str, Any]:
    """RPC handler: resume one dev session."""
    del body
    return await _rpc_control(ws, kw, "resume")


@_rpc_register("POST", f"{_BASE}/sessions/{{session_id}}/stop")
async def _rpc_stop_session(
    body: dict, ws: Any, **kw: Any,
) -> dict[str, Any]:
    """RPC handler: stop one dev session."""
    del body
    return await _rpc_control(ws, kw, "stop")


@_rpc_register(
    "POST", f"{_BASE}/sessions/{{session_id}}/send-to-pipeline",
)
async def _rpc_send_to_pipeline(
    body: dict, ws: Any, **kw: Any,
) -> dict[str, Any]:
    """RPC handler: freeze + enqueue one session in Conductor."""
    account_id, denied = _gate(ws)
    if denied is not None:
        return denied
    try:
        result = await dev_pipeline.send_to_pipeline(
            account_id, _session_id(kw),
            board_card_id=body.get("board_card_id"),
        )
    except DevError as exc:
        return _error(exc)
    return {"status": 200, "body": result}


@_rpc_register("GET", f"{_BASE}/sessions/{{session_id}}/pipeline")
async def _rpc_pipeline_status(
    body: dict, ws: Any, **kw: Any,
) -> dict[str, Any]:
    """RPC handler: one session's Conductor changeset state."""
    del body
    account_id, denied = _gate(ws)
    if denied is not None:
        return denied
    try:
        result = await dev_pipeline.get_pipeline_status(
            account_id, _session_id(kw),
        )
    except DevError as exc:
        return _error(exc)
    return {"status": 200, "body": result}
