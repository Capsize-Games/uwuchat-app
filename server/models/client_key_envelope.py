"""A3 client-held key envelope rows (Local Node accounts only).

One row per migrated account: the per-user DEK wrapped under
the unlock secret and, independently, under the recovery
secret, each with its own KDF salt and parameters. No secret,
KEK, or plaintext DEK is ever stored here — only the wrapped
copies the contract permits on the user's own machine.
"""

import datetime

from airunner_engine.database.base import BaseModel
from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)


class ClientKeyEnvelope(BaseModel):
    """Persist the two client-wrapped DEK copies of one account."""

    __tablename__ = "uwuchat_client_key_envelopes"
    __public_schema__ = True
    __table_args__ = (
        UniqueConstraint("account_id", name="uq_uwu_client_keys_owner"),
        {"schema": "public"},
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    account_id = Column(
        Integer,
        ForeignKey("accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    unlock_wrapped_dek = Column(Text, nullable=False)
    unlock_kdf_salt = Column(String(64), nullable=False)
    unlock_kdf_params = Column(JSON, nullable=False)
    recovery_wrapped_dek = Column(Text, nullable=False)
    recovery_kdf_salt = Column(String(64), nullable=False)
    recovery_kdf_params = Column(JSON, nullable=False)
    migrated_at = Column(
        DateTime,
        nullable=False,
        default=lambda: datetime.datetime.now(datetime.UTC),
    )


__all__ = ["ClientKeyEnvelope"]
