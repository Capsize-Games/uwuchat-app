"""Authenticated APIs for portable UwUChat character snapshots."""

from __future__ import annotations

import base64
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import ValidationError

from extensions.auth.server.dependencies import require_auth
from extensions.auth.server.models import Account
from extensions.auth.server.storage import (
    key_for_schema,
    public_session,
    tenant_scope,
    tenant_session,
)
from projects.uwuchat.server.portable.bundle_schema import PortableBundle
from projects.uwuchat.server.portable.peer_trust import trusted_key
from projects.uwuchat.server.portable.signed_schema import SignedSnapshot
from projects.uwuchat.server.portable.signed_snapshot import (
    sign_snapshot,
    verify_snapshot,
)
from projects.uwuchat.server.portable.signing_keys import (
    key_id,
    load_private_key,
    public_key_bytes,
)
from projects.uwuchat.server.portable.store import (
    export_bundle,
    import_bundle,
    list_characters,
)

router = APIRouter()
_MAX_CONTENT_LENGTH = 20 * 1024 * 1024


def _tenant_key(account_id: int) -> str:
    """Resolve the authenticated account's tenant schema key."""
    with public_session() as session:
        account = session.query(Account).filter_by(id=account_id).first()
        if account is None:
            raise HTTPException(status_code=404, detail="Account not found")
        return key_for_schema(str(account.tenant_schema))


def _check_content_length(request: Request) -> None:
    """Reject oversized snapshots before database work begins."""
    raw_length = request.headers.get("content-length")
    if raw_length is None:
        return
    try:
        length = int(raw_length)
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail="Invalid content length"
        ) from exc
    if length > _MAX_CONTENT_LENGTH:
        raise HTTPException(status_code=413, detail="Bundle is too large")


@router.get("/characters")
async def portable_characters(
    account_id: int = Depends(require_auth),
) -> dict:
    """List only the requesting owner's UwU identities."""
    with tenant_scope(_tenant_key(account_id)), tenant_session() as session:
        return {
            "schema_version": 1,
            "characters": list_characters(session),
        }


@router.get("/characters/{portable_id}/bundle")
async def portable_character_bundle(
    portable_id: str,
    account_id: int = Depends(require_auth),
) -> dict:
    """Export one owner-scoped, versioned character snapshot."""
    with tenant_scope(_tenant_key(account_id)), tenant_session() as session:
        return export_bundle(session, portable_id)


@router.get("/instance-key")
async def portable_instance_key(
    account_id: int = Depends(require_auth),
) -> dict:
    """Return this instance's public key to an authenticated owner."""
    del account_id
    public_key = public_key_bytes(load_private_key())
    return {
        "schema_version": 1,
        "key_id": key_id(public_key),
        "public_key": base64.b64encode(public_key).decode("ascii"),
    }


@router.get("/characters/{portable_id}/signed-bundle")
async def portable_signed_bundle(
    portable_id: str,
    account_id: int = Depends(require_auth),
) -> dict:
    """Return an owner-scoped snapshot signed by the source instance."""
    with tenant_scope(_tenant_key(account_id)), tenant_session() as session:
        bundle = export_bundle(session, portable_id)
    return sign_snapshot(PortableBundle.model_validate(bundle), load_private_key()).model_dump(
        mode="json"
    )


@router.post("/import")
async def import_portable_character(
    bundle: PortableBundle,
    request: Request,
    account_id: int = Depends(require_auth),
) -> dict:
    """Import a user-supplied bundle into only the caller's tenant."""
    _check_content_length(request)
    with tenant_scope(_tenant_key(account_id)), tenant_session() as session:
        return import_bundle(session, bundle)


@router.post("/import-signed")
async def import_signed_portable_character(
    request: Request,
    account_id: int = Depends(require_auth),
) -> dict:
    """Import only snapshots signed by an operator-pinned peer key."""
    envelope = await _read_signed_envelope(request)
    public_key = trusted_key(envelope.key_id)
    if public_key is None or not verify_snapshot(envelope, public_key):
        raise HTTPException(status_code=403, detail="Untrusted snapshot signer")
    with tenant_scope(_tenant_key(account_id)), tenant_session() as session:
        return import_bundle(session, envelope.bundle)


async def _read_signed_envelope(request: Request) -> SignedSnapshot:
    """Read and validate a bounded request before Pydantic parsing."""
    _check_content_length(request)
    content = bytearray()
    async for chunk in request.stream():
        content.extend(chunk)
        if len(content) > _MAX_CONTENT_LENGTH:
            raise HTTPException(status_code=413, detail="Bundle is too large")
    try:
        return SignedSnapshot.model_validate(json.loads(content))
    except (json.JSONDecodeError, ValidationError) as exc:
        raise HTTPException(status_code=422, detail="Invalid signed bundle") from exc


__all__ = ["router"]
