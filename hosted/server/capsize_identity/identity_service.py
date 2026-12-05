"""Explicit Capsize subject links and locked UwUChat SSO sessions."""

from __future__ import annotations

from fastapi import HTTPException

from extensions.auth.server.jwt import (
    create_access_token,
    create_refresh_token,
)
from extensions.auth.server.models import Account
from extensions.auth.server.passwords import verify_password
from extensions.auth.server.storage import public_session
from projects.uwuchat_hosted.server.capsize_identity.token_verifier import (
    verify_capsize_access_token,
)
from projects.uwuchat.server.models.capsize_account_identity import (
    CapsizeAccountIdentity,
)


def link_identity(account_id: int, password: str, token: str) -> dict:
    """Attach a verified issuer subject to the already-authenticated user."""
    claims = verify_capsize_access_token(token, "uwuchat:link")
    with public_session() as session:
        account = _load_link_owner(session, account_id, password)
        _save_identity(session, account, claims)
    return {"linked": True, "issuer": claims["iss"]}


def _load_link_owner(session, account_id: int, password: str) -> Account:
    """Lock the target account and require fresh password proof."""
    account = session.query(Account).filter_by(id=account_id).with_for_update().first()
    if (
        not account or not account.is_active or account.deleted
        or account.is_suspended or account.is_banned
    ):
        raise HTTPException(404, "Account not found")
    if not account.password_hash or not verify_password(
        password, account.password_hash
    ):
        raise HTTPException(400, "Current password is incorrect")
    return account


def _save_identity(session, account: Account, claims: dict) -> None:
    """Create an identity mapping without inspecting email claims."""
    issuer, subject = claims["iss"], claims["sub"]
    by_subject = session.query(CapsizeAccountIdentity).filter_by(
        issuer=issuer, subject=subject
    ).first()
    by_owner = session.query(CapsizeAccountIdentity).filter_by(
        issuer=issuer, account_id=account.id
    ).first()
    if by_subject and by_subject.account_id != account.id:
        raise HTTPException(409, "Capsize identity is linked elsewhere")
    if by_owner and by_owner.subject != subject:
        raise HTTPException(409, "A Capsize identity is already linked")
    if not by_subject:
        session.add(CapsizeAccountIdentity(
            account_id=account.id, issuer=issuer, subject=subject
        ))


def unlink_identity(account_id: int, password: str) -> dict:
    """Remove the current account's Capsize login after password proof."""
    with public_session() as session:
        account = _load_link_owner(session, account_id, password)
        row = session.query(CapsizeAccountIdentity).filter_by(
            account_id=account.id
        ).first()
        if row is None:
            raise HTTPException(404, "Capsize identity is not linked")
        session.delete(row)
    return {"linked": False}


def login_with_identity(token: str) -> dict:
    """Issue a locked UwUChat session for a previously linked subject."""
    claims = verify_capsize_access_token(token, "uwuchat:chat")
    with public_session() as session:
        row = session.query(CapsizeAccountIdentity).filter_by(
            issuer=claims["iss"], subject=claims["sub"]
        ).first()
        account = _active_linked_account(session, row)
        result = _locked_token_pair(account)
    return result


def _active_linked_account(session, row) -> Account:
    """Reject unmapped and unavailable accounts without email matching."""
    account = session.get(Account, row.account_id) if row else None
    if (
        account is None or not account.is_active or account.deleted
        or account.is_suspended or account.is_banned
    ):
        raise HTTPException(401, "No usable linked Capsize account")
    return account


def _locked_token_pair(account: Account) -> dict:
    """Issue normal UwU credentials that cannot use a cached DEK."""
    version = int(account.token_version or 0)
    return {
        "access_token": create_access_token(
            account.id, account.tenant_schema, version, dek_unlocked=False
        ),
        "refresh_token": create_refresh_token(
            account.id, version, dek_unlocked=False
        ),
        "token_type": "bearer",
        "tenant_key": account.tenant_schema,
    }


def identity_status(account_id: int, dek_unlocked: bool) -> dict:
    """Return non-secret identity and encryption-session state."""
    with public_session() as session:
        account = session.get(Account, account_id)
        linked = session.query(CapsizeAccountIdentity.id).filter_by(
            account_id=account_id
        ).first() is not None
        return {
            "account_id": account_id,
            "linked": linked,
            "encryption_available": bool(account and account.wrapped_dek),
            "dek_unlocked": bool(dek_unlocked),
        }


__all__ = [
    "identity_status",
    "link_identity",
    "login_with_identity",
    "unlink_identity",
]
