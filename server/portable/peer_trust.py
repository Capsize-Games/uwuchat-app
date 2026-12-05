"""Read owner-managed instance-key pins from private local storage."""

import base64
import json
from pathlib import Path

from airunner_engine.settings import AIRUNNER_BASE_PATH

from projects.uwuchat.server.portable.signing_keys import key_id

_TRUST_FILE = "trusted-peers.json"


def trust_path() -> Path:
    """Return the operator-managed trusted-peer registry path."""
    directory = Path(AIRUNNER_BASE_PATH).expanduser() / "uwuchat-portable-sync"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory.chmod(0o700)
    return directory / _TRUST_FILE


def load_peers() -> list[dict[str, str]]:
    """Read structurally valid pins without accepting embedded keys."""
    path = trust_path()
    if not path.exists():
        return []
    path.chmod(0o600)
    value = json.loads(path.read_text(encoding="utf-8"))
    if value.get("schema_version") != 1 or not isinstance(value.get("peers"), list):
        raise ValueError("Invalid peer trust registry")
    return [peer for peer in value["peers"] if _valid_peer(peer)]


def _valid_peer(peer: object) -> bool:
    """Check stored fields and key fingerprint before use."""
    if not isinstance(peer, dict):
        return False
    try:
        public = base64.b64decode(peer["public_key"], validate=True)
        return (
            len(public) == 32
            and key_id(public) == peer["key_id"]
            and isinstance(peer["origin"], str)
        )
    except (KeyError, ValueError, TypeError):
        return False


def trusted_key(identifier: str) -> bytes | None:
    """Return a key only when its fingerprint was explicitly pinned."""
    for peer in load_peers():
        if peer["key_id"] == identifier:
            return base64.b64decode(peer["public_key"], validate=True)
    return None


__all__ = ["load_peers", "trust_path", "trusted_key"]
