"""Capsize subjects explicitly linked to existing UwUChat accounts."""

from airunner_engine.database.base import BaseModel
from sqlalchemy import Column, ForeignKey, Integer, String, UniqueConstraint


class CapsizeAccountIdentity(BaseModel):
    """Bind one trusted external subject to one local account."""

    __tablename__ = "uwuchat_capsize_account_identities"
    __public_schema__ = True
    __table_args__ = (
        UniqueConstraint("issuer", "subject", name="uq_uwu_capsize_subject"),
        UniqueConstraint("account_id", "issuer", name="uq_uwu_capsize_owner"),
        {"schema": "public"},
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    account_id = Column(
        Integer,
        ForeignKey("accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    issuer = Column(String(512), nullable=False)
    subject = Column(String(255), nullable=False)


__all__ = ["CapsizeAccountIdentity"]
