"""OS-keyring-backed persistence for authorized Capsize OIDC sessions.

Secret OIDC tokens (``access_token``, ``refresh_token``, ``id_token``)
are stored strictly in the operating system keyring via
``remembered_password._system_keyring()`` — never written in plaintext to
``capsize-session.json``. Only non-secret session metadata (issuer,
client_id, scope, subject, expires_at) is stored on disk.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from . import remembered_password
from .private_files import check_private_file, write_private_text
from .profile import companion_directory

_SECRET_FIELDS = ("access_token", "refresh_token", "id_token")
_META_FIELDS = ("issuer", "client_id", "scope", "subject", "expires_at")


def session_path(base_path: Path) -> Path:
    """Return the private OIDC metadata file below AIRUNNER_BASE_PATH."""
    return companion_directory(base_path) / "capsize-session.json"


def _token_account(base_path: Path, scope: str) -> str:
    """Return a deterministic keyring account key for one OIDC scope set."""
    identity = f"{base_path.resolve()}\0oidc\0{scope.strip()}".encode()
    return hashlib.sha256(identity).hexdigest()


def _require_keyring():
    """Return the system keyring backend, refusing plaintext fallback."""
    keyring = remembered_password._system_keyring()
    if keyring is None:
        raise PermissionError(
            "Operating system keyring is unavailable; refusing plaintext OIDC token storage"
        )
    return keyring


def _load_keyring_tokens(base_path: Path, scope: str) -> dict[str, str]:
    """Read secret OIDC tokens for *scope* from the system keyring."""
    keyring = remembered_password._system_keyring()
    if keyring is None or not scope:
        return {}
    try:
        raw = keyring.get_password(
            remembered_password._SERVICE,
            _token_account(base_path, scope),
        )
        parsed = json.loads(raw) if raw else {}
    except Exception:
        return {}
    if not isinstance(parsed, dict):
        return {}
    return {
        field: str(parsed[field])
        for field in _SECRET_FIELDS
        if isinstance(parsed.get(field), str) and parsed[field]
    }


def _save_keyring_tokens(
    base_path: Path, scope: str, tokens: dict[str, str],
) -> None:
    """Persist secret OIDC tokens for *scope* inside the system keyring."""
    keyring = _require_keyring()
    keyring.set_password(
        remembered_password._SERVICE,
        _token_account(base_path, scope),
        json.dumps(tokens),
    )


def _delete_keyring_tokens(base_path: Path, scope: str) -> None:
    """Delete one OIDC token entry from the system keyring."""
    keyring = remembered_password._system_keyring()
    if keyring is None or not scope:
        return
    try:
        keyring.delete_password(
            remembered_password._SERVICE,
            _token_account(base_path, scope),
        )
    except Exception:
        pass


def _read_metadata_file(base_path: Path) -> list[dict[str, Any]]:
    """Read non-secret session metadata from disk."""
    path = session_path(base_path)
    try:
        check_private_file(path)
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        raise PermissionError("Cannot read the private Capsize session") from None
    if not isinstance(value, dict) or not isinstance(value.get("sessions"), list):
        raise PermissionError("Capsize session file is invalid")
    return [item for item in value["sessions"] if isinstance(item, dict)]


def load_sessions(base_path: Path) -> list[dict[str, Any]]:
    """Read stored OIDC sessions, hydrating tokens from the OS keyring."""
    entries = _read_metadata_file(base_path)
    sessions: list[dict[str, Any]] = []
    for entry in entries:
        clean_meta = {k: entry[k] for k in _META_FIELDS if k in entry}
        scope = str(clean_meta.get("scope") or "")
        tokens = _load_keyring_tokens(base_path, scope)
        if tokens.get("access_token"):
            sessions.append({**clean_meta, **tokens})
    return sessions


def save_session(base_path: Path, session: dict[str, Any]) -> None:
    """Persist tokens in the OS keyring and only metadata on disk."""
    values = _safe_session(session)
    scope = str(values["scope"])
    tokens = {
        field: str(values[field])
        for field in _SECRET_FIELDS
        if field in values and values[field] is not None
    }
    _save_keyring_tokens(base_path, scope, tokens)
    metadata = {k: values[k] for k in _META_FIELDS if k in values}
    existing = _read_metadata_file(base_path)
    updated = [
        {k: item[k] for k in _META_FIELDS if k in item}
        for item in existing
        if item.get("scope") != scope
    ]
    updated.append(metadata)
    _write_sessions(base_path, updated)


def _safe_session(session: dict[str, Any]) -> dict[str, Any]:
    allowed = set(_META_FIELDS) | set(_SECRET_FIELDS)
    values = {key: session[key] for key in allowed if key in session}
    if not values.get("access_token") or not values.get("scope"):
        raise ValueError("Capsize did not return an authorized token")
    return values


def _write_sessions(base_path: Path, sessions: list[dict[str, Any]]) -> None:
    path = session_path(base_path)
    sanitized = [
        {k: item[k] for k in _META_FIELDS if k in item}
        for item in sessions
    ]
    write_private_text(path, json.dumps({"sessions": sanitized}) + "\n")


def find_session(sessions: list[dict[str, Any]], scopes: set[str]) -> dict[str, Any] | None:
    """Select a stored token that grants every requested scope."""
    for session in reversed(sessions):
        granted = set(str(session.get("scope", "")).split())
        if scopes.issubset(granted):
            return session
    return None


def session_expired(session: dict[str, Any]) -> bool:
    """Return whether a token should be refreshed before use."""
    return float(session.get("expires_at", 0)) <= time.time() + 60


def remove_sessions(base_path: Path) -> None:
    """Remove OIDC tokens from the OS keyring and delete the metadata file."""
    try:
        entries = _read_metadata_file(base_path)
    except PermissionError:
        entries = []
    for entry in entries:
        scope = str(entry.get("scope") or "")
        _delete_keyring_tokens(base_path, scope)
    session_path(base_path).unlink(missing_ok=True)


__all__ = [
    "find_session",
    "load_sessions",
    "remove_sessions",
    "save_session",
    "session_expired",
    "session_path",
]
