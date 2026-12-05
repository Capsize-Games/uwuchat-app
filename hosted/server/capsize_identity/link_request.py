"""Proofs required to link an existing Capsize identity."""

from pydantic import BaseModel, SecretStr


class CapsizeLinkRequest(BaseModel):
    """Require both current UwU password and scoped Capsize proof."""

    current_password: SecretStr
    access_token: SecretStr


__all__ = ["CapsizeLinkRequest"]
