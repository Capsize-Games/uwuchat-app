"""Store opt-in sign-in credentials in the operating system keyring."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

_SERVICE = "UwUchat Desktop"
_SYSTEM_BACKEND_PREFIXES = (
    "keyring.backends.SecretService",
    "keyring.backends.kwallet",
    "keyring.backends.macOS",
    "keyring.backends.Windows",
)


def _system_keyring():
    try:
        import keyring

        backend = keyring.get_keyring()
        module = type(backend).__module__
        if float(backend.priority) > 0 and module.startswith(
            _SYSTEM_BACKEND_PREFIXES
        ):
            return keyring
    except Exception:
        pass
    return None


def keyring_available() -> bool:
    """Return whether keyring selected a usable platform credential store."""
    return _system_keyring() is not None


def remembered_credentials(base_path: Path, api_origin: str) -> dict[str, str] | None:
    """Read one saved identity and password, if the system keyring allows it."""
    try:
        keyring = _system_keyring()
        if keyring is None:
            return None
        raw = keyring.get_password(_SERVICE, _account(base_path, api_origin))
        value: Any = json.loads(raw) if raw else None
        if not isinstance(value, dict):
            return None
        identifier = value.get("identifier", "")
        password = value.get("password", "")
        if isinstance(identifier, str) and isinstance(password, str) and password:
            return {"identifier": identifier[:254], "password": password}
    except Exception:
        return None
    return None


def save_remembered_credentials(
    base_path: Path, api_origin: str, identifier: str, password: str
) -> bool:
    """Save credentials in the system store; never fall back to a plain file."""
    try:
        keyring = _system_keyring()
        if keyring is None:
            return False
        value = json.dumps({"identifier": identifier[:254], "password": password})
        keyring.set_password(_SERVICE, _account(base_path, api_origin), value)
        return True
    except Exception:
        return False


def forget_remembered_credentials(base_path: Path, api_origin: str) -> None:
    """Remove saved credentials from the system store when the user opts out."""
    try:
        keyring = _system_keyring()
        if keyring is None:
            return
        keyring.delete_password(_SERVICE, _account(base_path, api_origin))
    except Exception:
        pass


def _account(base_path: Path, api_origin: str) -> str:
    identity = f"{base_path.resolve()}\0{api_origin.strip().lower()}".encode()
    return hashlib.sha256(identity).hexdigest()


__all__ = [
    "forget_remembered_credentials", "keyring_available",
    "remembered_credentials", "save_remembered_credentials",
]
