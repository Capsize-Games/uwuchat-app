"""Owner-approved mapping from Discord's configured persona to an UwU."""

from airunner_engine.database.base import BaseModel
from sqlalchemy import Column, ForeignKey, Integer, String, UniqueConstraint


class CompanionPersonaLink(BaseModel):
    """Map one existing Discord persona name to an owned chatbot."""

    __tablename__ = "uwuchat_companion_persona_links"
    __public_schema__ = True
    __table_args__ = (
        UniqueConstraint(
            "account_id", "chatbot_id", name="uq_uwu_persona_chatbot"
        ),
        {"schema": "public"},
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    account_id = Column(
        Integer,
        ForeignKey("accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    chatbot_id = Column(Integer, nullable=False)
    discord_persona_name = Column(String(128), nullable=False, unique=True)


__all__ = ["CompanionPersonaLink"]
