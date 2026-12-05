"""Client-held key proofs for A3 migration, rewrap, recovery."""

from pydantic import BaseModel, SecretStr


class ClientKeysMigrateRequest(BaseModel):
    """Move from the login-password wrap to client-held wraps."""

    current_password: SecretStr
    unlock_secret: SecretStr
    recovery_secret: SecretStr


class ClientKeysRewrapRequest(BaseModel):
    """Re-wrap the same DEK under fresh unlock/recovery secrets."""

    current_unlock_secret: SecretStr
    unlock_secret: SecretStr
    recovery_secret: SecretStr


class ClientKeysRecoverRequest(BaseModel):
    """Open the recovery copy and set a new unlock secret."""

    recovery_secret: SecretStr
    unlock_secret: SecretStr


__all__ = [
    "ClientKeysMigrateRequest",
    "ClientKeysRecoverRequest",
    "ClientKeysRewrapRequest",
]
