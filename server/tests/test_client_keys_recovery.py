"""A3 rewrap/recovery proofs against a booted Local Node (§§3-4).

Proves: a login-password change touches no client wraps;
rewrapping under fresh secrets keeps the same DEK; the
recovery secret restores access under a new unlock secret
while a wrong one changes nothing; and an unmigrated local
account keeps the pre-A3 password unlock (§7.6).
"""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from airunner_engine.utils.crypto.dek_cache import (
    cache_evict,
    cache_get,
)
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from .client_keys_helpers import (
    BASE,
    NEW_PASSWORD,
    NEW_UNLOCK,
    PASSWORD,
    UNLOCK,
    account_id_of,
    bearer,
    boot_node,
    envelope_row,
    migrate,
    node_client,
    password_wrap,
    register,
    unlock,
)

_EMAIL = "keeper@example.local"
_OTHER_EMAIL = "second@example.local"
_ROTATED_RECOVERY = "rotated recovery secret 000"


@pytest.fixture(scope="module")
def node(tmp_path_factory: pytest.TempPathFactory) -> Iterator:
    """Boot one Local Node for this module."""
    yield from boot_node(tmp_path_factory, "client-keys-recovery")


@pytest.fixture(scope="module")
def client(node: SimpleNamespace) -> Iterator[TestClient]:
    """Yield a TestClient inside the booted app's lifespan."""
    with node_client(node) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def owner(client: TestClient) -> dict:
    """Register the account that will migrate to A3."""
    return register(client, _EMAIL)


@pytest.fixture(scope="module")
def account_id(client: TestClient, owner: dict) -> int:
    """Resolve the migrating account's id."""
    return account_id_of(client, owner)


@pytest.fixture(scope="module")
def history_ciphertext(account_id: int) -> bytes:
    """Encrypt history under the pre-migration DEK."""
    dek = cache_get(account_id)
    assert dek is not None, "registration must cache the DEK"
    return Fernet(dek).encrypt(b"pre-migration history")


@pytest.fixture(scope="module")
def migrated(
    client: TestClient,
    owner: dict,
    account_id: int,
    history_ciphertext: bytes,
) -> dict:
    """Migrate the owner to A3 client keys exactly once."""
    return migrate(client, owner)


def _history_decrypts(
    client: TestClient,
    tokens: dict,
    secret: str,
    account_id: int,
    ciphertext: bytes,
) -> None:
    """Unlock with *secret* and prove the history decrypts."""
    cache_evict(account_id)
    response = unlock(client, tokens, secret)
    assert response.status_code == 200, response.text
    dek = cache_get(account_id)
    assert dek is not None
    assert Fernet(dek).decrypt(ciphertext) == b"pre-migration history"


def test_login_password_change_touches_no_wraps(
    client: TestClient,
) -> None:
    """§3: changing the login credential re-wraps nothing."""
    tokens = register(client, "changer@example.local")
    changer_id = account_id_of(client, tokens)
    migrated_tokens = migrate(client, tokens)
    row = envelope_row(changer_id)
    assert row is not None
    before = (row.unlock_wrapped_dek, row.recovery_wrapped_dek)
    unlocked = unlock(client, migrated_tokens, UNLOCK)
    assert unlocked.status_code == 200, unlocked.text
    changed = client.post(
        "/api/v1/auth/change-password",
        headers=bearer(unlocked.json()),
        json={
            "current_password": PASSWORD,
            "new_password": NEW_PASSWORD,
        },
    )
    assert changed.status_code == 200, changed.text
    after_row = envelope_row(changer_id)
    assert after_row is not None
    after = (after_row.unlock_wrapped_dek, after_row.recovery_wrapped_dek)
    assert after == before
    assert password_wrap(changer_id) is None


def test_rewrap_keeps_dek_and_replaces_secrets(
    client: TestClient,
    migrated: dict,
    account_id: int,
    history_ciphertext: bytes,
) -> None:
    """Re-running setup on a migrated account only re-wraps."""
    login = client.post(
        "/api/v1/auth/login",
        json={"email": _EMAIL, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    tokens = login.json()
    rewrapped = client.post(
        f"{BASE}/rewrap",
        headers=bearer(tokens),
        json={
            "current_unlock_secret": UNLOCK,
            "unlock_secret": NEW_UNLOCK,
            "recovery_secret": _ROTATED_RECOVERY,
        },
    )
    assert rewrapped.status_code == 200, rewrapped.text
    cache_evict(account_id)
    old = unlock(client, rewrapped.json(), UNLOCK)
    assert old.status_code == 400, old.text
    _history_decrypts(
        client, rewrapped.json(), NEW_UNLOCK,
        account_id, history_ciphertext,
    )


def test_wrong_recovery_secret_changes_nothing(
    client: TestClient, migrated: dict, account_id: int
) -> None:
    """§4: a wrong recovery secret fails with no side effects."""
    row = envelope_row(account_id)
    assert row is not None
    response = client.post(
        f"{BASE}/recover",
        headers=bearer(migrated),
        json={
            "recovery_secret": "wrong recovery secret",
            "unlock_secret": "attacker chosen unlock",
        },
    )
    assert response.status_code == 400, response.text
    after = envelope_row(account_id)
    assert after is not None
    assert after.unlock_wrapped_dek == row.unlock_wrapped_dek


def test_recovery_restores_with_new_unlock_secret(
    client: TestClient,
    migrated: dict,
    account_id: int,
    history_ciphertext: bytes,
) -> None:
    """§4: recovery opens the DEK and sets a new unlock secret."""
    login = client.post(
        "/api/v1/auth/login",
        json={"email": _EMAIL, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    recovered = client.post(
        f"{BASE}/recover",
        headers=bearer(login.json()),
        json={
            "recovery_secret": _ROTATED_RECOVERY,
            "unlock_secret": UNLOCK,
        },
    )
    assert recovered.status_code == 200, recovered.text
    _history_decrypts(
        client, recovered.json(), UNLOCK,
        account_id, history_ciphertext,
    )
    cache_evict(account_id)
    stale = unlock(client, recovered.json(), NEW_UNLOCK)
    assert stale.status_code == 400, stale.text


def test_unmigrated_account_keeps_password_unlock(
    client: TestClient,
) -> None:
    """§7.6: an unmigrated local account keeps the old design."""
    tokens = register(client, _OTHER_EMAIL)
    other_id = account_id_of(client, tokens)
    cache_evict(other_id)
    response = unlock(client, tokens, PASSWORD)
    assert response.status_code == 200, response.text
    assert cache_get(other_id) is not None
    status = client.get(f"{BASE}/status", headers=bearer(tokens))
    assert status.json()["migrated"] is False
