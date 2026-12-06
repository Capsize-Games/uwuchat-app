"""Zero-knowledge A3 client-keys and OIDC config routes (Local Node & Hosted).

Mounted at ``/api/v1/auth/capsize`` through ``server/route_specs.py`` so
the opaque wrapped-DEK blob endpoints are reachable on both Local Node
and Hosted deployments. Endpoints accept and return ONLY opaque wrapped
DEK blobs, salts, and KDF parameters — never plaintext secrets.
"""

from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from extensions.auth.server.dependencies import require_auth
from extensions.auth.server.limiter import limiter
from projects.uwuchat.server.client_keys_service import (
    client_keys_status,
    migrate_client_keys,
    recover_client_keys,
    rewrap_client_keys,
)


class WrappedDekBlobIn(BaseModel):
    """Opaque client-wrapped DEK blob with its salt and KDF metadata."""

    model_config = ConfigDict(extra="forbid")

    wrapped_dek: str = Field(..., min_length=1, max_length=4096)
    kdf_salt: str = Field(..., min_length=1, max_length=64)
    kdf_params: dict[str, Any]


class ClientKeysMigrateRequest(BaseModel):
    """Opaque unlock + recovery wraps uploaded after on-device migration."""

    model_config = ConfigDict(extra="forbid")

    unlock: WrappedDekBlobIn
    recovery: WrappedDekBlobIn


class ClientKeysRewrapRequest(BaseModel):
    """Opaque replacement wrap(s) uploaded after on-device rewrapping."""

    model_config = ConfigDict(extra="forbid")

    unlock: WrappedDekBlobIn
    recovery: WrappedDekBlobIn | None = None


class ClientKeysRecoverRequest(BaseModel):
    """Opaque new unlock wrap uploaded after on-device recovery."""

    model_config = ConfigDict(extra="forbid")

    unlock: WrappedDekBlobIn
    recovery: WrappedDekBlobIn | None = None


client_keys_router = APIRouter()
router = APIRouter()


# nosemgrep: missing-auth-dependency (public bootstrap settings; no secrets)
@router.get("/config")
async def capsize_identity_config(response: Response) -> dict[str, Any]:
    """Return public Capsize OIDC discovery settings without secrets."""
    response.headers["Cache-Control"] = "no-store"
    issuer = os.environ.get("CAPSIZE_OIDC_ISSUER", "").strip().rstrip("/")
    audience = os.environ.get("CAPSIZE_OIDC_AUDIENCE", "capsize-service")
    return {
        "enabled": bool(issuer and os.environ.get("CAPSIZE_OIDC_JWKS_URL")),
        "issuer": issuer,
        "client_id": "uwuchat-web",
        "audience": audience,
    }


@client_keys_router.get("/client-keys/status")
async def capsize_client_keys_status(
    response: Response,
    account_id: int = Depends(require_auth),
) -> dict[str, Any]:
    """Report A3 migration state and return opaque wrapped-DEK blobs."""
    response.headers["Cache-Control"] = "no-store"
    return client_keys_status(account_id)


@client_keys_router.post("/client-keys/migrate")
@limiter.limit("5/minute")
async def capsize_client_keys_migrate(
    request: Request,
    response: Response,
    body: ClientKeysMigrateRequest,
    account_id: int = Depends(require_auth),
) -> dict[str, Any]:
    """Persist client-wrapped DEK blobs from on-device migration."""
    del request
    response.headers["Cache-Control"] = "no-store"
    return migrate_client_keys(
        account_id,
        body.unlock.model_dump(),
        body.recovery.model_dump(),
    )


@client_keys_router.post("/client-keys/rewrap")
@limiter.limit("5/minute")
async def capsize_client_keys_rewrap(
    request: Request,
    response: Response,
    body: ClientKeysRewrapRequest,
    account_id: int = Depends(require_auth),
) -> dict[str, Any]:
    """Replace opaque wrapped-DEK blobs after on-device rewrap."""
    del request
    response.headers["Cache-Control"] = "no-store"
    return rewrap_client_keys(
        account_id,
        body.unlock.model_dump(),
        body.recovery.model_dump() if body.recovery is not None else None,
    )


@client_keys_router.post("/client-keys/recover")
@limiter.limit("5/minute")
async def capsize_client_keys_recover(
    request: Request,
    response: Response,
    body: ClientKeysRecoverRequest,
    account_id: int = Depends(require_auth),
) -> dict[str, Any]:
    """Persist a new client-wrapped unlock blob after on-device recovery."""
    del request
    response.headers["Cache-Control"] = "no-store"
    return recover_client_keys(
        account_id,
        body.unlock.model_dump(),
        body.recovery.model_dump() if body.recovery is not None else None,
    )


router.include_router(client_keys_router)

__all__ = [
    "ClientKeysMigrateRequest",
    "ClientKeysRecoverRequest",
    "ClientKeysRewrapRequest",
    "WrappedDekBlobIn",
    "client_keys_router",
    "router",
]
