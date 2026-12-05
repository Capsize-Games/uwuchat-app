"""Admin route: view and manage background jobs (superuser-gated).

Lists jobs from the Redis job-progress store (DB 3), keyed by
per-tenant indices.  Provides cancel and retry for failed jobs.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from airunner_engine.api.routes.events import _rpc_register

from projects.uwuchat.server.plane_events import emit as plane_emit

router = APIRouter()


def _resolve_superuser_dep():
    """Return a dependency that requires superuser or loopback."""
    # nosemgrep: auth-import-error-fallback (see round-7 review)
    try:
        from extensions.auth.server.dependencies import (
            require_superuser,
        )

        return require_superuser
    except ImportError:
        pass

    async def _loopback_only(request) -> int:
        from airunner_engine.api.server import (
            is_loopback_request,
        )

        if not is_loopback_request(request):
            raise HTTPException(
                status_code=403, detail="Admin access required",
            )
        return 0

    return _loopback_only


_superuser_dep = _resolve_superuser_dep()


# -- HTTP routes ------------------------------------------------------------


@router.get("/admin/jobs")
async def admin_list_jobs(
    status: str = Query(
        "",
        description="Filter by status: pending, in_progress, "
        "complete, error",
    ),
    tenant_key: str = Query(
        "",
        description="Optional tenant filter (omit for all tenants)",
    ),
    _account_id: int = Depends(_superuser_dep),
) -> dict:
    """List background jobs from the active job backend."""
    from airunner_engine.tasks.dispatch import list_jobs

    jobs = list_jobs(status=status, tenant_key=tenant_key)
    return {"jobs": jobs, "count": len(jobs)}


@router.get("/admin/jobs/{job_id}")
async def admin_get_job(
    job_id: str,
    _account_id: int = Depends(_superuser_dep),
) -> dict:
    """Get one job's detail from the active job backend."""
    from airunner_engine.tasks.dispatch import read_job

    data = read_job(job_id)
    if data is None:
        raise HTTPException(404, f"Job {job_id} not found")
    return data


@router.post("/admin/jobs/{job_id}/cancel")
async def admin_cancel_job(
    job_id: str,
    _account_id: int = Depends(_superuser_dep),
) -> dict:
    """Cancel a background job.

    Sends SIGTERM to the Celery task and cleans up any DEK relay
    entry associated with the job.
    """
    from airunner_engine.tasks.dispatch import revoke_task

    try:
        revoke_task(job_id)
    except Exception as exc:
        plane_emit("gate", "worker kill %s: failed" % job_id)
        raise HTTPException(
            500, f"Failed to cancel job {job_id}: {exc}",
        )

    plane_emit("gate", "worker kill %s: cancelled" % job_id)
    return {"cancelled": job_id}


# -- RPC handlers (WebSocket) ----------------------------------------------


def _require_superuser_rpc(ws: Any) -> int | None:
    """Return account_id if the WebSocket user is a superuser."""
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
    except Exception:
        return None


@_rpc_register("GET", "/api/v1/admin/jobs")
async def _rpc_admin_list_jobs(
    body: dict, path_params: dict, ws: Any, **kw: Any,
) -> dict[str, Any]:
    """RPC handler: list background jobs."""
    account_id = _require_superuser_rpc(ws)
    if account_id is None:
        return {
            "status": 403,
            "body": {"error": "Superuser required"},
        }

    from airunner_engine.tasks.dispatch import list_jobs

    jobs = list_jobs(status=body.get("status", ""))

    return {"status": 200, "body": {"jobs": jobs, "count": len(jobs)}}


@_rpc_register("POST", "/api/v1/admin/jobs/{job_id}/cancel")
async def _rpc_admin_cancel_job(
    body: dict, path_params: dict, ws: Any, **kw: Any,
) -> dict[str, Any]:
    """RPC handler: cancel a background job."""
    account_id = _require_superuser_rpc(ws)
    if account_id is None:
        return {
            "status": 403,
            "body": {"error": "Superuser required"},
        }

    job_id = path_params.get("job_id", "")
    if not job_id:
        return {"status": 400, "body": {"error": "Missing job_id"}}

    from airunner_engine.tasks.dispatch import (
        delete_job_progress,
        revoke_task,
    )

    try:
        revoke_task(job_id)
    except Exception as exc:
        plane_emit("gate", "worker kill %s: failed" % job_id)
        return {
            "status": 500,
            "body": {"error": f"Cancel failed: {exc}"},
        }

    delete_job_progress(job_id)
    plane_emit("gate", "worker kill %s: cancelled" % job_id)
    return {"status": 200, "body": {"cancelled": job_id}}
