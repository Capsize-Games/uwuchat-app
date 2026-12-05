"""Usage API routes — mounted at /api/v1/usage."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from extensions.auth.server.dependencies import require_auth
from projects.uwuchat_hosted.server.quota_service import QuotaResult, get_quota

router = APIRouter()


@router.get("/quota", response_model=QuotaResult)
async def get_usage_quota(
    account_id: int = Depends(require_auth),
) -> QuotaResult:
    """Return current usage for the authenticated user.

    UwUchat has no tiers or caps; the result reports counted turns
    with unlimited access (see ``quota_service``).
    """
    try:
        return get_quota(account_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc))
