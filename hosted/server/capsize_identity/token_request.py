"""Signed Capsize access token submitted for UwUChat sign-in."""

from pydantic import BaseModel, SecretStr


class CapsizeTokenRequest(BaseModel):
    """Hold a transient bearer token without exposing it in reprs."""

    access_token: SecretStr


__all__ = ["CapsizeTokenRequest"]
