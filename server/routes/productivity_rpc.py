"""RPC routes for the UwUchat productivity panels.

The client's ``request()`` helper sends every call over the
shared RPC-over-WebSocket channel, never a real HTTP request
(same architecture note as ``code_mode_rpc``). The calendar,
journal and task/goal panels call ``request("GET", ...)`` but
only FastAPI HTTP routers existed for those paths, so every
panel read 404'd over the socket. These handlers delegate to
the same route functions the HTTP routers serve; both
transports now return the same bodies.

Contributed to the engine through
``UwuchatExtension.rpc_modules``.
"""

from __future__ import annotations

import logging
from typing import Any

from airunner_engine.api.routes.events_rpc import (
    _rpc_error_response,
    _rpc_register,
)
from fastapi import HTTPException
from pydantic import BaseModel

logger = logging.getLogger(__name__)


def _require_account(kw: dict) -> int | None:
    """Return the socket's account id, or None when anonymous."""
    if kw.get("ws") is None:
        return None
    try:
        from airunner_engine.api.ws_tenant import resolve_ws_tenant

        _tenant, account_id = resolve_ws_tenant(kw.get("ws"))
        return account_id
    except (AttributeError, RuntimeError, ValueError):
        return None


def _unauthorized() -> dict[str, Any]:
    """Return the shared 401 RPC envelope."""
    return {
        "status": 401,
        "body": {"error": "Authentication required"},
    }


def _ok(model: BaseModel) -> dict[str, Any]:
    """Return a 200 RPC envelope around a response model."""
    return {"status": 200, "body": model.model_dump()}


async def _delegate(context: str, awaitable: Any) -> dict[str, Any]:
    """Await one HTTP route function as an RPC handler."""
    try:
        return _ok(await awaitable)
    except HTTPException as exc:
        return {
            "status": exc.status_code,
            "body": {"error": str(exc.detail)},
        }
    except Exception as exc:
        return _rpc_error_response(
            exc, logger=logger, context=context,
        )


def _int_or_none(raw: object) -> int | None:
    """Return *raw* as an int when it holds digits, else None."""
    text = str(raw) if raw is not None else ""
    return int(text) if text.isdigit() else None


def _page(body: dict) -> tuple[int, int]:
    """Return the clamped (limit, offset) page for a list read."""
    limit = _int_or_none(body.get("limit")) or 30
    offset = _int_or_none(body.get("offset")) or 0
    return min(max(limit, 1), 100), max(offset, 0)


@_rpc_register("GET", "/api/v1/uwuchat/calendar")
async def _rpc_calendar_list(
    body: dict, **kw: Any
) -> dict[str, Any]:
    """List calendar events for the socket's account."""
    account_id = _require_account(kw)
    if account_id is None:
        return _unauthorized()
    from projects.uwuchat.server.routes.calendar_routes import (
        list_calendar_events,
    )

    return await _delegate(
        "calendar list failed",
        list_calendar_events(
            from_date=str(body.get("from_date") or ""),
            to_date=str(body.get("to_date") or ""),
            chatbot_id=_int_or_none(body.get("chatbot_id")),
            account_id=account_id,
        ),
    )


@_rpc_register("GET", "/api/v1/uwuchat/journal")
async def _rpc_journal_list(
    body: dict, **kw: Any
) -> dict[str, Any]:
    """List journal entries for the socket's account."""
    account_id = _require_account(kw)
    if account_id is None:
        return _unauthorized()
    from projects.uwuchat.server.routes.journal_routes import (
        list_journal_entries,
    )

    limit, offset = _page(body)
    return await _delegate(
        "journal list failed",
        list_journal_entries(
            limit=limit, offset=offset, account_id=account_id,
        ),
    )


@_rpc_register("GET", "/api/v1/uwuchat/productivity")
async def _rpc_productivity_list(
    body: dict, **kw: Any
) -> dict[str, Any]:
    """List goals and tasks for the socket's account."""
    account_id = _require_account(kw)
    if account_id is None:
        return _unauthorized()
    from projects.uwuchat.server.routes.task_goal_routes import (
        list_productivity,
    )

    return await _delegate(
        "productivity list failed",
        list_productivity(account_id=account_id),
    )


__all__: list[str] = []
