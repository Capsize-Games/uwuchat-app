"""Capsize account-linking and protected UwUChat sign-in endpoints."""

import os

from fastapi import APIRouter, Depends, Request, Response

from extensions.auth.server.dependencies import require_auth
from extensions.auth.server.limiter import limiter
from projects.uwuchat_hosted.server.capsize_identity.client_keys_request import (
    ClientKeysMigrateRequest,
    ClientKeysRecoverRequest,
    ClientKeysRewrapRequest,
)
from projects.uwuchat_hosted.server.capsize_identity.client_keys_service import (
    client_keys_status,
    migrate_client_keys,
    recover_client_keys,
    rewrap_client_keys,
)
from projects.uwuchat_hosted.server.capsize_identity.identity_service import (
    identity_status,
    link_identity,
    login_with_identity,
    unlink_identity,
)
from projects.uwuchat_hosted.server.capsize_identity.link_request import (
    CapsizeLinkRequest,
)
from projects.uwuchat_hosted.server.capsize_identity.password_request import (
    CurrentPasswordRequest,
)
from projects.uwuchat_hosted.server.capsize_identity.persona_routes import (
    router as persona_router,
)
from projects.uwuchat_hosted.server.capsize_identity.token_request import (
    CapsizeTokenRequest,
)
from projects.uwuchat_hosted.server.capsize_identity.unlock_service import (
    unlock_encryption,
)

router = APIRouter()


# nosemgrep: missing-auth-dependency (public bootstrap settings; no secrets)
@router.get("/config")
async def capsize_identity_config(response: Response) -> dict:
    """Return public web-client settings without exposing internal endpoints."""
    response.headers["Cache-Control"] = "no-store"
    issuer = os.environ.get("CAPSIZE_OIDC_ISSUER", "").strip().rstrip("/")
    audience = os.environ.get("CAPSIZE_OIDC_AUDIENCE", "capsize-service")
    return {
        "enabled": bool(issuer and os.environ.get("CAPSIZE_OIDC_JWKS_URL")),
        "issuer": issuer,
        "client_id": "uwuchat-web",
        "audience": audience,
    }


@router.get("/identity/status")
async def capsize_identity_status(
    request: Request,
    response: Response,
    account_id: int = Depends(require_auth),
) -> dict:
    """Report explicit account link and current encryption session."""
    response.headers["Cache-Control"] = "no-store"
    return identity_status(
        account_id, _dek_is_unlocked(request, account_id)
    )


def _dek_is_unlocked(request: Request, account_id: int) -> bool:
    """Require both a token unlock claim and a live cached DEK."""
    from airunner_engine.utils.crypto.dek_cache import cache_get

    return bool(
        getattr(request.state, "dek_unlocked", False)
        and cache_get(account_id) is not None
    )


@router.post("/link")
@limiter.limit("5/minute")
async def capsize_identity_link(
    request: Request,
    response: Response,
    body: CapsizeLinkRequest,
    account_id: int = Depends(require_auth),
) -> dict:
    """Link only after current UwU password and Capsize token proof."""
    response.headers["Cache-Control"] = "no-store"
    return link_identity(
        account_id,
        body.current_password.get_secret_value(),
        body.access_token.get_secret_value(),
    )


@router.delete("/link")
@limiter.limit("5/minute")
async def capsize_identity_unlink(
    request: Request,
    response: Response,
    body: CurrentPasswordRequest,
    account_id: int = Depends(require_auth),
) -> dict:
    """Remove the link after confirming the current UwU password."""
    response.headers["Cache-Control"] = "no-store"
    return unlink_identity(
        account_id, body.current_password.get_secret_value()
    )


# nosemgrep: missing-auth-dependency (public login verifies the identity token)
@router.post("/login")
@limiter.limit("10/minute")
async def capsize_identity_login(
    request: Request, response: Response, body: CapsizeTokenRequest
) -> dict:
    """Sign in only an already-linked subject with chat scope."""
    response.headers["Cache-Control"] = "no-store"
    return login_with_identity(body.access_token.get_secret_value())


@router.post("/unlock")
@limiter.limit("10/minute")
async def capsize_identity_unlock(
    request: Request,
    response: Response,
    body: CurrentPasswordRequest,
    account_id: int = Depends(require_auth),
) -> dict:
    """Require the UwU password before encrypted chat is available."""
    response.headers["Cache-Control"] = "no-store"
    return unlock_encryption(
        account_id, body.current_password.get_secret_value()
    )


@router.get("/client-keys/status")
async def capsize_client_keys_status(
    response: Response,
    account_id: int = Depends(require_auth),
) -> dict:
    """Report A3 migration state (Local Node only)."""
    response.headers["Cache-Control"] = "no-store"
    return client_keys_status(account_id)


@router.post("/client-keys/migrate")
@limiter.limit("5/minute")
async def capsize_client_keys_migrate(
    request: Request,
    response: Response,
    body: ClientKeysMigrateRequest,
    account_id: int = Depends(require_auth),
) -> dict:
    """Migrate the password wrap to client-held wraps (§7)."""
    response.headers["Cache-Control"] = "no-store"
    return migrate_client_keys(
        account_id,
        body.current_password.get_secret_value(),
        body.unlock_secret.get_secret_value(),
        body.recovery_secret.get_secret_value(),
    )


@router.post("/client-keys/rewrap")
@limiter.limit("5/minute")
async def capsize_client_keys_rewrap(
    request: Request,
    response: Response,
    body: ClientKeysRewrapRequest,
    account_id: int = Depends(require_auth),
) -> dict:
    """Re-wrap the same DEK under fresh client secrets."""
    response.headers["Cache-Control"] = "no-store"
    return rewrap_client_keys(
        account_id,
        body.current_unlock_secret.get_secret_value(),
        body.unlock_secret.get_secret_value(),
        body.recovery_secret.get_secret_value(),
    )


@router.post("/client-keys/recover")
@limiter.limit("5/minute")
async def capsize_client_keys_recover(
    request: Request,
    response: Response,
    body: ClientKeysRecoverRequest,
    account_id: int = Depends(require_auth),
) -> dict:
    """Recover via the recovery secret; set a new unlock secret."""
    response.headers["Cache-Control"] = "no-store"
    return recover_client_keys(
        account_id,
        body.recovery_secret.get_secret_value(),
        body.unlock_secret.get_secret_value(),
    )


router.include_router(persona_router)


__all__ = ["router"]
