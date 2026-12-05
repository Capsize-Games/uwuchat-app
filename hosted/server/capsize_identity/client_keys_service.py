"""A3 client-keys migration, rewrap, recovery, and unlock.

Local Node only: every public entry point is gated on the
offline master gate the node boot engages, and refuses (404)
in a hosted process so hosted behavior is unchanged.
Derivation and unwrapping happen in this (the user's own)
process; the unlock/recovery secrets, KEKs, and plaintext DEK
are never persisted or logged, and the DEK is held only in
the process-local cache while unlocked.
"""

from __future__ import annotations

from airunner_engine.conf.env_flags import is_offline_mode
from airunner_engine.utils.crypto.client_envelope import (
    ClientEnvelope,
    WrappedDekCopy,
    create_client_envelope,
    migrate_password_envelope,
    recover_dek,
    unwrap_with_secret,
)
from airunner_engine.utils.crypto.dek_cache import cache_set
from airunner_engine.utils.crypto.user_envelope import EnvelopeError
from fastapi import HTTPException

from extensions.auth.server.models import Account
from extensions.auth.server.passwords import verify_password
from extensions.auth.server.storage import public_session
from projects.uwuchat_hosted.server.capsize_identity.client_keys_store import (
    create_envelope_row,
    delete_password_wraps,
    get_client_envelope,
    locked_account,
    migrated_row,
    recovery_copy,
    store_copies,
    unlock_copy,
    unlocked_tokens,
)

_BAD_SECRET = "Secret is incorrect"


def require_local_node() -> None:
    """Refuse outside the Local Node posture (hosted parity)."""
    if not is_offline_mode():
        raise HTTPException(404, "Not found")


def client_keys_status(account_id: int) -> dict:
    """Report migration state without exposing key material."""
    require_local_node()
    with public_session() as session:
        row = get_client_envelope(session, account_id)
        migrated_at = row.migrated_at if row is not None else None
    return {
        "migrated": row is not None,
        "migrated_at": migrated_at.isoformat() if migrated_at else None,
    }


def _create_or_reject(
    dek: bytes, unlock_secret: str, recovery_secret: str
) -> ClientEnvelope:
    """Build verified A3 wraps; a bad secret changes nothing."""
    try:
        return create_client_envelope(dek, unlock_secret, recovery_secret)
    except EnvelopeError:
        raise HTTPException(400, _BAD_SECRET) from None


def _unwrap_or_reject(copy: WrappedDekCopy, secret: str) -> bytes:
    """Unwrap *copy*; a wrong or absent secret changes nothing."""
    try:
        return unwrap_with_secret(copy, secret)
    except EnvelopeError:
        raise HTTPException(400, _BAD_SECRET) from None


def _require_unmigrated(session: object, account_id: int) -> None:
    """Refuse migration when an A3 envelope already exists."""
    if get_client_envelope(session, account_id) is not None:
        raise HTTPException(409, "Already migrated; use rewrap instead")


def _require_password_envelope(
    account: Account, current_password: str
) -> None:
    """Require the current login password and a stored wrap."""
    if not account.password_hash or not verify_password(
        current_password, account.password_hash
    ):
        raise HTTPException(400, "Current password is incorrect")
    if not account.wrapped_dek or not account.dek_kdf_salt:
        raise HTTPException(409, "Encryption key envelope is unavailable")


def _migrate_dek(
    account: Account,
    current_password: str,
    unlock_secret: str,
    recovery_secret: str,
) -> tuple[bytes, ClientEnvelope]:
    """Unwrap via the login password; build verified A3 wraps."""
    _require_password_envelope(account, current_password)
    try:
        return migrate_password_envelope(
            account.wrapped_dek,
            account.dek_kdf_salt,
            account.dek_kdf_params,
            current_password,
            unlock_secret,
            recovery_secret,
        )
    except EnvelopeError:
        raise HTTPException(400, _BAD_SECRET) from None


def migrate_client_keys(
    account_id: int,
    current_password: str,
    unlock_secret: str,
    recovery_secret: str,
) -> dict:
    """Run the one-time A3 migration for one local account."""
    require_local_node()
    with public_session() as session:
        account = locked_account(session, account_id)
        _require_unmigrated(session, account_id)
        dek, envelope = _migrate_dek(
            account, current_password, unlock_secret, recovery_secret
        )
        create_envelope_row(session, account_id, envelope)
        delete_password_wraps(account)
        tokens = unlocked_tokens(account)
    cache_set(account_id, dek)
    return {"migrated": True, **tokens}


def rewrap_client_keys(
    account_id: int,
    current_unlock_secret: str,
    unlock_secret: str,
    recovery_secret: str,
) -> dict:
    """Re-wrap the unchanged DEK under fresh client secrets."""
    require_local_node()
    with public_session() as session:
        account = locked_account(session, account_id)
        row = migrated_row(session, account_id)
        dek = _unwrap_or_reject(unlock_copy(row), current_unlock_secret)
        envelope = _create_or_reject(dek, unlock_secret, recovery_secret)
        store_copies(row, envelope)
        tokens = unlocked_tokens(account)
    cache_set(account_id, dek)
    return {"migrated": True, **tokens}


def recover_client_keys(
    account_id: int, recovery_secret: str, unlock_secret: str
) -> dict:
    """Recover via the recovery secret; set a new unlock secret."""
    require_local_node()
    with public_session() as session:
        account = locked_account(session, account_id)
        row = migrated_row(session, account_id)
        try:
            dek, new_copy = recover_dek(
                recovery_copy(row), recovery_secret, unlock_secret
            )
        except EnvelopeError:
            raise HTTPException(400, _BAD_SECRET) from None
        row.unlock_wrapped_dek = new_copy.wrapped_dek
        row.unlock_kdf_salt = new_copy.kdf_salt
        row.unlock_kdf_params = dict(new_copy.kdf_params)
        tokens = unlocked_tokens(account)
    cache_set(account_id, dek)
    return {"migrated": True, **tokens}


def unlock_client_keys(account_id: int, secret: str) -> dict | None:
    """Unlock a migrated account; ``None`` when A3 does not apply.

    The unlock secret is verified only by unwrapping the DEK —
    it is never checked against (or derived from) the login
    credential. A wrong secret fails with no cache write.
    """
    with public_session() as session:
        row = get_client_envelope(session, account_id)
        if row is None:
            return None
        account = locked_account(session, account_id)
        dek = _unwrap_or_reject(unlock_copy(row), secret)
        tokens = unlocked_tokens(account)
    cache_set(account_id, dek)
    return tokens


__all__ = [
    "client_keys_status",
    "migrate_client_keys",
    "recover_client_keys",
    "require_local_node",
    "rewrap_client_keys",
    "unlock_client_keys",
]
