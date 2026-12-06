"""Zero-knowledge A3 client-keys service facade.

Delegates to :mod:`projects.uwuchat.server.client_keys_service` so no
hosted module ever accepts, derives, unwraps, or caches plaintext unlock
or recovery secrets.
"""

from __future__ import annotations

from projects.uwuchat.server.client_keys_service import (
    client_keys_status,
    has_client_keys,
    migrate_client_keys,
    recover_client_keys,
    rewrap_client_keys,
)

__all__ = [
    "client_keys_status",
    "has_client_keys",
    "migrate_client_keys",
    "recover_client_keys",
    "rewrap_client_keys",
]
