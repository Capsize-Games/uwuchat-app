"""Zero-knowledge A3 client-key wrapped-DEK blob storage service.

This service stores and serves ONLY opaque wrapped-DEK blobs, KDF salts,
and KDF parameters per ``CLIENT_KEYS_CONTRACT.md``. It never accepts,
derives, unwraps, or caches any unlock secret, recovery key, KEK, or
plaintext DEK.
"""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException

from extensions.auth.server.models import Account
from extensions.auth.server.storage import public_session
from projects.uwuchat.server.models.client_key_envelope import (
    ClientKeyEnvelope,
)


def _envelope_dict(
    wrapped_dek: str | None,
    kdf_salt: str | None,
    kdf_params: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Serialize one opaque wrapped-DEK copy."""
    if not wrapped_dek or not kdf_salt:
        return None
    return {
        "wrapped_dek": wrapped_dek,
        "kdf_salt": kdf_salt,
        "kdf_params": dict(kdf_params or {}),
    }


def _validate_blob(blob: dict[str, Any], label: str) -> dict[str, Any]:
    """Validate that an incoming wrapped-DEK blob carries opaque metadata."""
    wrapped_dek = str(blob.get("wrapped_dek") or "").strip()
    kdf_salt = str(blob.get("kdf_salt") or "").strip()
    kdf_params = blob.get("kdf_params")
    if not wrapped_dek or not kdf_salt or len(kdf_salt) > 64:
        raise HTTPException(400, f"Invalid {label} wrapped key envelope")
    if not isinstance(kdf_params, dict) or not kdf_params:
        raise HTTPException(400, f"Invalid {label} KDF parameters")
    return {
        "wrapped_dek": wrapped_dek,
        "kdf_salt": kdf_salt,
        "kdf_params": dict(kdf_params),
    }


def _get_client_envelope(
    session: Any, account_id: int,
) -> ClientKeyEnvelope | None:
    """Return the account's A3 envelope row, or None."""
    return (
        session.query(ClientKeyEnvelope)
        .filter_by(account_id=account_id)
        .first()
    )


def has_client_keys(account_id: int) -> bool:
    """Return whether the account completed A3 migration."""
    with public_session() as session:
        return _get_client_envelope(session, account_id) is not None


def _locked_account(session: Any, account_id: int) -> Account:
    """Load an active account row under a write lock."""
    account = (
        session.query(Account)
        .filter_by(id=account_id)
        .with_for_update()
        .first()
    )
    if (
        account is None
        or not account.is_active
        or account.deleted
        or account.is_suspended
        or account.is_banned
    ):
        raise HTTPException(404, "Account not found")
    return account


def _delete_password_wraps(account: Account) -> None:
    """Delete legacy server-side password and recovery wraps on migration."""
    account.wrapped_dek = None
    account.dek_kdf_salt = None
    account.dek_kdf_params = None
    account.recovery_wrapped_dek = None
    account.recovery_key_created_at = None


def client_keys_status(account_id: int) -> dict[str, Any]:
    """Report A3 migration state and opaque wrapped-DEK blobs."""
    with public_session() as session:
        row = _get_client_envelope(session, account_id)
        if row is not None:
            return {
                "migrated": True,
                "migrated_at": (
                    row.migrated_at.isoformat() if row.migrated_at else None
                ),
                "unlock": _envelope_dict(
                    row.unlock_wrapped_dek,
                    row.unlock_kdf_salt,
                    row.unlock_kdf_params,
                ),
                "recovery": _envelope_dict(
                    row.recovery_wrapped_dek,
                    row.recovery_kdf_salt,
                    row.recovery_kdf_params,
                ),
                "legacy_password_envelope": None,
            }
        account = session.get(Account, account_id)
        legacy = (
            _envelope_dict(
                account.wrapped_dek,
                account.dek_kdf_salt,
                account.dek_kdf_params,
            )
            if account is not None
            else None
        )
        return {
            "migrated": False,
            "migrated_at": None,
            "unlock": None,
            "recovery": None,
            "legacy_password_envelope": legacy,
        }


def migrate_client_keys(
    account_id: int,
    unlock: dict[str, Any],
    recovery: dict[str, Any],
) -> dict[str, Any]:
    """Store client-wrapped unlock and recovery DEK blobs for an account."""
    unlock_clean = _validate_blob(unlock, "unlock")
    recovery_clean = _validate_blob(recovery, "recovery")
    with public_session() as session:
        account = _locked_account(session, account_id)
        if _get_client_envelope(session, account_id) is not None:
            raise HTTPException(409, "Already migrated; use rewrap instead")
        row = ClientKeyEnvelope(
            account_id=account_id,
            unlock_wrapped_dek=unlock_clean["wrapped_dek"],
            unlock_kdf_salt=unlock_clean["kdf_salt"],
            unlock_kdf_params=unlock_clean["kdf_params"],
            recovery_wrapped_dek=recovery_clean["wrapped_dek"],
            recovery_kdf_salt=recovery_clean["kdf_salt"],
            recovery_kdf_params=recovery_clean["kdf_params"],
        )
        session.add(row)
        _delete_password_wraps(account)
        session.flush()
        migrated_at = row.migrated_at.isoformat() if row.migrated_at else None
    return {"migrated": True, "migrated_at": migrated_at}


def rewrap_client_keys(
    account_id: int,
    unlock: dict[str, Any],
    recovery: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Replace stored opaque wrapped-DEK blobs for a migrated account."""
    unlock_clean = _validate_blob(unlock, "unlock")
    recovery_clean = (
        _validate_blob(recovery, "recovery") if recovery is not None else None
    )
    with public_session() as session:
        _locked_account(session, account_id)
        row = _get_client_envelope(session, account_id)
        if row is None:
            raise HTTPException(409, "Client keys are not set up")
        row.unlock_wrapped_dek = unlock_clean["wrapped_dek"]
        row.unlock_kdf_salt = unlock_clean["kdf_salt"]
        row.unlock_kdf_params = unlock_clean["kdf_params"]
        if recovery_clean is not None:
            row.recovery_wrapped_dek = recovery_clean["wrapped_dek"]
            row.recovery_kdf_salt = recovery_clean["kdf_salt"]
            row.recovery_kdf_params = recovery_clean["kdf_params"]
    return {"migrated": True, "rewrapped": True}


def recover_client_keys(
    account_id: int,
    unlock: dict[str, Any],
    recovery: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Store a freshly client-wrapped unlock blob after on-device recovery."""
    result = rewrap_client_keys(account_id, unlock, recovery)
    return {"migrated": True, "recovered": bool(result.get("rewrapped"))}


__all__ = [
    "client_keys_status",
    "has_client_keys",
    "migrate_client_keys",
    "recover_client_keys",
    "rewrap_client_keys",
]
