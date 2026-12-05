"""Owner-only persistence for authorized Capsize OIDC sessions."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from .private_files import check_private_file, write_private_text
from .profile import companion_directory


def session_path(base_path: Path) -> Path:
    """Return the private OIDC session file below AIRUNNER_BASE_PATH."""
    return companion_directory(base_path) / "capsize-session.json"


def load_sessions(base_path: Path) -> list[dict[str, Any]]:
    """Read stored sessions only when owned by this user and mode 600."""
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


def save_session(base_path: Path, session: dict[str, Any]) -> None:
    """Persist one permitted access-token session without recovery material."""
    values = _safe_session(session)
    sessions = load_sessions(base_path)
    sessions = [item for item in sessions if item.get("scope") != values["scope"]]
    sessions.append(values)
    _write_sessions(base_path, sessions)


def _safe_session(session: dict[str, Any]) -> dict[str, Any]:
    allowed = {"issuer", "client_id", "scope", "access_token", "refresh_token",
               "id_token", "subject", "expires_at"}
    values = {key: session[key] for key in allowed if key in session}
    if not values.get("access_token") or not values.get("scope"):
        raise ValueError("Capsize did not return an authorized token")
    return values


def _write_sessions(base_path: Path, sessions: list[dict[str, Any]]) -> None:
    path = session_path(base_path)
    write_private_text(path, json.dumps({"sessions": sessions}) + "\n")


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
    """Remove this app's OIDC session file after revocation."""
    session_path(base_path).unlink(missing_ok=True)


__all__ = ["find_session", "load_sessions", "save_session", "session_expired", "session_path"]
