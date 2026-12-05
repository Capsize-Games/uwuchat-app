"""Persistence helpers for A3 client-key envelope rows."""

from __future__ import annotations

from airunner_engine.utils.crypto.client_envelope import (
    ClientEnvelope,
    WrappedDekCopy,
)
from fastapi import HTTPException

from extensions.auth.server.jwt import (
    create_access_token,
    create_refresh_token,
)
from extensions.auth.server.models import Account
from extensions.auth.server.storage import public_session
from projects.uwuchat.server.models.client_key_envelope import (
    ClientKeyEnvelope,
)


def get_client_envelope(
    session: object, account_id: int
) -> ClientKeyEnvelope | None:
    """Return the account's A3 envelope row, or ``None``."""
    return (
        session.query(ClientKeyEnvelope)
        .filter_by(account_id=account_id)
        .first()
    )


def has_client_keys(account_id: int) -> bool:
    """Return whether the account completed A3 migration."""
    with public_session() as session:
        return get_client_envelope(session, account_id) is not None


def migrated_row(
    session: object, account_id: int
) -> ClientKeyEnvelope:
    """Return the envelope row; refuse when not migrated."""
    row = get_client_envelope(session, account_id)
    if row is None:
        raise HTTPException(409, "Client keys are not set up")
    return row


def locked_account(session: object, account_id: int) -> Account:
    """Load an active account row under a write lock."""
    account = (
        session.query(Account)
        .filter_by(id=account_id)
        .with_for_update()
        .first()
    )
    if (
        account is None or not account.is_active or account.deleted
        or account.is_suspended or account.is_banned
    ):
        raise HTTPException(404, "Account not found")
    return account


def unlock_copy(row: ClientKeyEnvelope) -> WrappedDekCopy:
    """Return the persisted unlock copy as an envelope value."""
    return WrappedDekCopy(
        wrapped_dek=row.unlock_wrapped_dek,
        kdf_salt=row.unlock_kdf_salt,
        kdf_params=dict(row.unlock_kdf_params),
    )


def recovery_copy(row: ClientKeyEnvelope) -> WrappedDekCopy:
    """Return the persisted recovery copy as an envelope value."""
    return WrappedDekCopy(
        wrapped_dek=row.recovery_wrapped_dek,
        kdf_salt=row.recovery_kdf_salt,
        kdf_params=dict(row.recovery_kdf_params),
    )


def store_copies(
    row: ClientKeyEnvelope, envelope: ClientEnvelope
) -> None:
    """Persist both verified wraps onto the envelope row."""
    row.unlock_wrapped_dek = envelope.unlock.wrapped_dek
    row.unlock_kdf_salt = envelope.unlock.kdf_salt
    row.unlock_kdf_params = dict(envelope.unlock.kdf_params)
    row.recovery_wrapped_dek = envelope.recovery.wrapped_dek
    row.recovery_kdf_salt = envelope.recovery.kdf_salt
    row.recovery_kdf_params = dict(envelope.recovery.kdf_params)


def create_envelope_row(
    session: object, account_id: int, envelope: ClientEnvelope
) -> ClientKeyEnvelope:
    """Create and queue the A3 envelope row for one account."""
    row = ClientKeyEnvelope(account_id=account_id)
    store_copies(row, envelope)
    session.add(row)
    return row


def delete_password_wraps(account: Account) -> None:
    """Delete the pre-A3 password and legacy recovery wraps."""
    account.wrapped_dek = None
    account.dek_kdf_salt = None
    account.dek_kdf_params = None
    account.recovery_wrapped_dek = None
    account.recovery_key_created_at = None


def unlocked_tokens(account: Account) -> dict:
    """Issue a session whose signed claim permits DEK cache use."""
    version = int(account.token_version or 0)
    return {
        "access_token": create_access_token(
            account.id, account.tenant_schema, version,
            dek_unlocked=True,
        ),
        "refresh_token": create_refresh_token(
            account.id, version, dek_unlocked=True
        ),
        "token_type": "bearer",
        "tenant_key": account.tenant_schema,
    }


__all__ = [
    "create_envelope_row",
    "delete_password_wraps",
    "get_client_envelope",
    "has_client_keys",
    "locked_account",
    "migrated_row",
    "recovery_copy",
    "store_copies",
    "unlock_copy",
    "unlocked_tokens",
]
