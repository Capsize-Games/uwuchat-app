"""Owner-scoped persona aliases preserving the existing room identities."""

from __future__ import annotations

import os

from airunner_engine.database.models.chatbot import Chatbot
from fastapi import HTTPException

from extensions.auth.server.models import Account
from extensions.auth.server.storage import (
    key_for_schema,
    public_session,
    tenant_scope,
    tenant_session,
)
from projects.uwuchat.server.models.companion_persona_link import (
    CompanionPersonaLink,
)


def canonical_persona_name(account_id: int, chatbot_id: int) -> str:
    """Keep the existing UwU identity key as the canonical persona name."""
    return f"uwuchat-{account_id}-{chatbot_id}"


def resolve_discord_persona_name(configured_name: str) -> str:
    """Resolve only an explicit alias; otherwise preserve legacy behavior."""
    with public_session() as session:
        row = session.query(CompanionPersonaLink).filter_by(
            discord_persona_name=configured_name
        ).first()
        if row is None:
            return configured_name
        return canonical_persona_name(row.account_id, row.chatbot_id)


def link_discord_persona(
    account_id: int, chatbot_id: int, persona_name: str
) -> dict:
    """Admin-bind the configured Discord persona to an owned chatbot."""
    _validate_configured_name(persona_name)
    tenant_key = _tenant_key_for_account(account_id)
    _assert_owned_chatbot(tenant_key, chatbot_id)
    with public_session() as session:
        row = _locked_link(session, account_id, chatbot_id, persona_name)
        row.chatbot_id = chatbot_id
        row.discord_persona_name = persona_name
        session.add(row)
    return {
        "linked": True,
        "chatbot_id": chatbot_id,
        "persona_name": canonical_persona_name(account_id, chatbot_id),
    }


def _validate_configured_name(persona_name: str) -> None:
    """Restrict alias writes to the active gateway configuration."""
    active = os.environ.get("AIRUNNER_DISCORD_GATEWAY_PERSONA_NAME", "jarvis")
    if persona_name != active:
        raise HTTPException(400, "Name must match configured Discord persona")


def _tenant_key_for_account(account_id: int) -> str:
    """Resolve the admin's tenant key from the public account row."""
    with public_session() as session:
        account = session.get(Account, account_id)
        if not account:
            raise HTTPException(404, "Account not found")
        tenant_key = key_for_schema(account.tenant_schema)
    if not tenant_key:
        raise HTTPException(404, "Account tenant not found")
    return tenant_key


def _assert_owned_chatbot(tenant_key: str, chatbot_id: int) -> None:
    """Confirm the selected chatbot exists in the admin's tenant only."""
    with tenant_scope(tenant_key), tenant_session() as session:
        exists = session.query(Chatbot.id).filter_by(
            id=chatbot_id, deleted=False
        ).first()
    if not exists:
        raise HTTPException(404, "Chatbot not found")


def _locked_link(session, account_id, chatbot_id, persona_name):
    """Load or create the selected owner mapping under a row lock."""
    alias = session.query(CompanionPersonaLink).filter_by(
        discord_persona_name=persona_name
    ).with_for_update().first()
    if alias and alias.account_id != account_id:
        raise HTTPException(409, "Discord persona is already linked")
    row = session.query(CompanionPersonaLink).filter_by(
        account_id=account_id, chatbot_id=chatbot_id
    ).with_for_update().first()
    if row and row.discord_persona_name != persona_name:
        raise HTTPException(409, "Chatbot already has a Discord persona")
    return row or CompanionPersonaLink(account_id=account_id)


def unlink_discord_persona(account_id: int, chatbot_id: int) -> dict:
    """Remove one admin-created alias without deleting either persona."""
    with public_session() as session:
        row = session.query(CompanionPersonaLink).filter_by(
            account_id=account_id, chatbot_id=chatbot_id
        ).first()
        if row is None:
            raise HTTPException(404, "Discord persona link not found")
        session.delete(row)
    return {"linked": False, "chatbot_id": chatbot_id}


__all__ = [
    "canonical_persona_name",
    "link_discord_persona",
    "resolve_discord_persona_name",
    "unlink_discord_persona",
]
