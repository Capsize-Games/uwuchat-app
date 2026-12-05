"""Select, renew, and revoke owner-only Capsize OAuth sessions."""

from pathlib import Path
from typing import Any

from .oidc_flow import authorize, refresh_session, revoke_session
from .oidc_store import (
    find_session, load_sessions, remove_sessions, save_session, session_expired,
)


def access_session(base_path: Path, issuer: str, scopes: set[str],
                   authorize_if_missing: bool = False) -> dict[str, Any]:
    """Return a valid token for explicitly requested scopes."""
    sessions = load_sessions(base_path)
    session = find_session(sessions, scopes)
    if session and session.get("issuer") != issuer:
        session = None
    if not session:
        return _authorize_if_allowed(base_path, issuer, scopes,
                                     authorize_if_missing)
    if session_expired(session):
        session = _renew_or_reauthorize(
            base_path, issuer, scopes, session, authorize_if_missing
        )
    return session


def _authorize_if_allowed(base_path: Path, issuer: str,
                          scopes: set[str], allowed: bool) -> dict[str, Any]:
    if not allowed:
        raise RuntimeError("Authorize Capsize access from account settings")
    session = authorize(issuer, scopes)
    save_session(base_path, session)
    return session


def _renew_or_reauthorize(base_path: Path, issuer: str, scopes: set[str],
                          session: dict[str, Any], allowed: bool) -> dict[str, Any]:
    if session.get("refresh_token"):
        try:
            session = refresh_session(session)
            save_session(base_path, session)
            return session
        except RuntimeError:
            pass
    return _authorize_if_allowed(base_path, issuer, scopes, allowed)


def disconnect(base_path: Path) -> None:
    """Revoke every saved session before removing the local session file."""
    sessions = load_sessions(base_path)
    for session in sessions:
        revoke_session(session)
    remove_sessions(base_path)


__all__ = ["access_session", "disconnect"]
