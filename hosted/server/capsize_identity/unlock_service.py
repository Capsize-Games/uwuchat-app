"""Password reauthentication for unlocking encrypted UwUChat data."""

from __future__ import annotations

from airunner_engine.utils.crypto.dek_cache import cache_set
from airunner_engine.utils.crypto.user_envelope import (
    DEFAULT_KDF_PARAMS,
    EnvelopeError,
    decode_salt,
    derive_kek,
    unwrap_dek,
)
from fastapi import HTTPException

from extensions.auth.server.jwt import (
    create_access_token,
    create_refresh_token,
)
from extensions.auth.server.models import Account
from extensions.auth.server.passwords import verify_password
from extensions.auth.server.storage import public_session
from projects.uwuchat_hosted.server.capsize_identity.client_keys_service import (
    unlock_client_keys,
)


def unlock_encryption(account_id: int, password: str) -> dict:
    """Unlock via A3 client keys when migrated, else the password.

    On the Local Node, a migrated account unlocks with its
    client-held unlock secret — never verified as the login
    credential. Others keep the password-envelope flow exactly.
    """
    from airunner_engine.conf.env_flags import is_offline_mode

    if is_offline_mode():
        client_tokens = unlock_client_keys(account_id, password)
        if client_tokens is not None:
            return client_tokens
    with public_session() as session:
        account = _account_with_envelope(session, account_id, password)
        dek = _unwrap_account_dek(account, password)
        tokens = _unlocked_token_pair(account)
    cache_set(account_id, dek)
    return tokens


def _account_with_envelope(session, account_id: int, password: str):
    """Lock and validate the local account's existing password envelope."""
    account = session.query(Account).filter_by(
        id=account_id
    ).with_for_update().first()
    if (
        not account or not account.is_active or account.deleted
        or account.is_suspended or account.is_banned
    ):
        raise HTTPException(404, "Account not found")
    if not account.password_hash or not verify_password(
        password, account.password_hash
    ):
        raise HTTPException(400, "Current password is incorrect")
    if not account.wrapped_dek or not account.dek_kdf_salt:
        raise HTTPException(409, "Encryption key envelope is unavailable")
    return account


def _unwrap_account_dek(account: Account, password: str) -> bytes:
    """Open the same envelope used by ordinary password sign-in."""
    try:
        salt = decode_salt(account.dek_kdf_salt)
        params = account.dek_kdf_params or dict(DEFAULT_KDF_PARAMS)
        return unwrap_dek(account.wrapped_dek, derive_kek(password, salt, params))
    except (EnvelopeError, ValueError, KeyError, TypeError):
        raise HTTPException(400, "Current password is incorrect") from None


def _unlocked_token_pair(account: Account) -> dict:
    """Issue a session whose signed claim permits DEK cache use."""
    version = int(account.token_version or 0)
    return {
        "access_token": create_access_token(
            account.id, account.tenant_schema, version, dek_unlocked=True
        ),
        "refresh_token": create_refresh_token(
            account.id, version, dek_unlocked=True
        ),
        "token_type": "bearer",
        "tenant_key": account.tenant_schema,
    }


__all__ = ["unlock_encryption"]
