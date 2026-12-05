"""Current-password proof for unlink and encryption unlock."""

from pydantic import BaseModel, SecretStr


class CurrentPasswordRequest(BaseModel):
    """Keep the password transient and redacted from reprs."""

    current_password: SecretStr


__all__ = ["CurrentPasswordRequest"]
