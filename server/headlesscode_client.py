"""Thin HTTP client for the headlesscode dashboard control plane.

Wraps the routes exposed by ``headlesscode dashboard`` (Phase 2 of
plans/uwuchat-headlesscode-live-session-integration.md):

- ``POST /api/session/start``              launch a detached session
- ``GET  /api/session/:id/events?since=``  poll a session's event feed
- ``POST /api/session/:id/pause|resume|stop|answer``  control a session
- ``POST /api/session/:id/message``        inject a mid-session message

Bearer-token auth via ``HEADLESSCODE_DASHBOARD_TOKEN``; base URL from
``HEADLESSCODE_DASHBOARD_URL`` (default ``http://127.0.0.1:4390``).
No business logic here — HTTP wrapper only; callers (Phase 3+) own
polling, persistence, and UI concerns.
"""

from __future__ import annotations

import logging
import os
import re
import urllib.parse
from typing import Any

import httpx

from airunner_engine.conf import settings

logger = logging.getLogger(__name__)

_TIMEOUT_SECONDS = 30.0
_DEFAULT_DASHBOARD_URL = "http://127.0.0.1:4390"
_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
_TRUTHY = frozenset({"1", "true", "yes", "on"})


def _dashboard_url() -> str:
    """Return the dashboard base URL without a trailing slash."""
    url = os.environ.get("HEADLESSCODE_DASHBOARD_URL", "").strip()
    if not url:
        url = str(settings.get("HEADLESSCODE_DASHBOARD_URL", "") or "")
    if not url:
        url = _DEFAULT_DASHBOARD_URL
    return url.rstrip("/")


def _bearer_token() -> str:
    """Return the configured dashboard bearer token, if any."""
    token = os.environ.get("HEADLESSCODE_DASHBOARD_TOKEN", "").strip()
    if not token:
        token = str(settings.get("HEADLESSCODE_DASHBOARD_TOKEN", "") or "")
    return token.strip()


def _allow_insecure_local_dev() -> bool:
    """Return True only when explicit local-dev token bypass is enabled."""
    val = os.environ.get("HEADLESSCODE_ALLOW_INSECURE_LOCAL_DEV", "").strip()
    return val.lower() in _TRUTHY


def _tenant_context(
    account_id: int | None = None,
    tenant_key: str | None = None,
) -> tuple[int | None, str]:
    """Resolve current account_id and tenant_key for upstream scoping."""
    resolved_account = account_id
    resolved_tenant = tenant_key or ""
    try:
        from airunner_engine.data.tenant import get_account_id, get_tenant_key

        if resolved_account is None:
            resolved_account = get_account_id()
        if not resolved_tenant:
            resolved_tenant = get_tenant_key() or ""
    except Exception:
        pass
    return resolved_account, str(resolved_tenant)


def _headers(
    account_id: int | None = None,
    tenant_key: str | None = None,
) -> dict[str, str]:
    """Return auth + tenant headers; fail closed without token unless opted out."""
    token = _bearer_token()
    if not token and not _allow_insecure_local_dev():
        raise RuntimeError(
            "HEADLESSCODE_DASHBOARD_TOKEN must be configured before calling "
            "the headlesscode dashboard"
        )
    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    resolved_account, resolved_tenant = _tenant_context(account_id, tenant_key)
    if resolved_tenant:
        headers["X-Uwuchat-Tenant"] = resolved_tenant
    if resolved_account is not None:
        headers["X-Uwuchat-Account-Id"] = str(resolved_account)
    return headers


def _validate_session_id(session_id: str) -> str:
    """Validate and URL-encode a headlesscode session_id path segment."""
    if not isinstance(session_id, str) or not _SESSION_ID_RE.fullmatch(session_id):
        raise ValueError("Invalid headlesscode session_id")
    return urllib.parse.quote(session_id, safe="")


async def list_projects(
    *,
    account_id: int | None = None,
    tenant_key: str | None = None,
) -> list[dict[str, Any]]:
    """Return the dashboard's registered-project entries."""
    body = await _get(
        "/api/projects",
        params={"all": "1"},
        account_id=account_id,
        tenant_key=tenant_key,
    )
    return list(body.get("projects") or [])


async def start_session(
    repo: str,
    task: str,
    mode: str | None = None,
    *,
    account_id: int | None = None,
    tenant_key: str | None = None,
) -> dict[str, Any]:
    """Launch a detached headlesscode session for *repo* and *task*.

    Returns the dashboard's ``{sessionId, pid, workspace, mode}`` body.
    """
    payload: dict[str, Any] = {"repo": repo, "task": task}
    if mode:
        payload["mode"] = mode
    return await _post(
        "/api/session/start",
        json=payload,
        account_id=account_id,
        tenant_key=tenant_key,
    )


async def get_session_events(
    session_id: str,
    repo: str,
    since: int = 0,
    *,
    account_id: int | None = None,
    tenant_key: str | None = None,
) -> dict[str, Any]:
    """Return *session_id*'s events newer than offset *since*.

    Returns the dashboard's ``{sessionId, events, nextOffset}`` body.
    """
    safe_id = _validate_session_id(session_id)
    params: dict[str, Any] = {"since": since, "repo": repo}
    return await _get(
        f"/api/session/{safe_id}/events",
        params=params,
        account_id=account_id,
        tenant_key=tenant_key,
    )


async def pause_session(
    session_id: str,
    repo: str,
    *,
    account_id: int | None = None,
    tenant_key: str | None = None,
) -> dict[str, Any]:
    """Pause *session_id* between iterations."""
    safe_id = _validate_session_id(session_id)
    return await _post(
        f"/api/session/{safe_id}/pause",
        params={"repo": repo},
        account_id=account_id,
        tenant_key=tenant_key,
    )


async def resume_session(
    session_id: str,
    repo: str,
    *,
    account_id: int | None = None,
    tenant_key: str | None = None,
) -> dict[str, Any]:
    """Resume a paused *session_id*."""
    safe_id = _validate_session_id(session_id)
    return await _post(
        f"/api/session/{safe_id}/resume",
        params={"repo": repo},
        account_id=account_id,
        tenant_key=tenant_key,
    )


async def stop_session(
    session_id: str,
    repo: str,
    *,
    account_id: int | None = None,
    tenant_key: str | None = None,
) -> dict[str, Any]:
    """Terminate *session_id*; it cannot be resumed afterwards."""
    safe_id = _validate_session_id(session_id)
    return await _post(
        f"/api/session/{safe_id}/stop",
        params={"repo": repo},
        account_id=account_id,
        tenant_key=tenant_key,
    )


async def answer_session(
    session_id: str,
    answer: str,
    repo: str,
    *,
    account_id: int | None = None,
    tenant_key: str | None = None,
) -> dict[str, Any]:
    """Answer *session_id*'s escalated ask_followup_question."""
    safe_id = _validate_session_id(session_id)
    return await _post(
        f"/api/session/{safe_id}/answer",
        json={"answer": answer},
        params={"repo": repo},
        account_id=account_id,
        tenant_key=tenant_key,
    )


async def message_session(
    session_id: str,
    text: str,
    repo: str,
    *,
    account_id: int | None = None,
    tenant_key: str | None = None,
) -> dict[str, Any]:
    """Inject *text* as a user message into running *session_id*.

    headlesscode's policy is overwrite-with-latest: a second injection
    before the first is picked up silently replaces it (no queue).
    """
    safe_id = _validate_session_id(session_id)
    return await _post(
        f"/api/session/{safe_id}/message",
        json={"text": text},
        params={"repo": repo},
        account_id=account_id,
        tenant_key=tenant_key,
    )


async def ensure_worktree(
    repo: str,
    *,
    account_id: int | None = None,
    tenant_key: str | None = None,
) -> str:
    """Return the disposable worktree path *repo*'s sessions should run
    against, creating it on the dashboard's side if needed.
    """
    body = await _post(
        "/api/projects/ensure-worktree",
        json={"repo": repo},
        account_id=account_id,
        tenant_key=tenant_key,
    )
    return str(body["workspace"])


async def execute_tool(
    workspace: str,
    name: str,
    args: dict[str, Any],
    *,
    account_id: int | None = None,
    tenant_key: str | None = None,
) -> dict[str, Any]:
    """Run one headlesscode executor tool synchronously and return the result."""
    return await _post(
        "/api/tool/execute",
        json={"workspace": workspace, "name": name, "args": args},
        account_id=account_id,
        tenant_key=tenant_key,
    )


async def _get(
    url: str,
    params: dict[str, Any] | None = None,
    *,
    account_id: int | None = None,
    tenant_key: str | None = None,
) -> dict[str, Any]:
    """Perform one authenticated GET and return the JSON body."""
    headers = _headers(account_id=account_id, tenant_key=tenant_key)
    async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
        resp = await client.get(
            _dashboard_url() + url,
            params=params,
            headers=headers,
        )
        resp.raise_for_status()
        return resp.json()


async def _post(
    url: str,
    *,
    json: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
    account_id: int | None = None,
    tenant_key: str | None = None,
) -> dict[str, Any]:
    """Perform one authenticated POST and return the JSON body."""
    headers = _headers(account_id=account_id, tenant_key=tenant_key)
    async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
        resp = await client.post(
            _dashboard_url() + url,
            json=json,
            params=params,
            headers=headers,
        )
        resp.raise_for_status()
        return resp.json()
