"""A3 migration proofs against a booted Local Node (§§1.3, 3, 7).

One module-scoped node boots through the production
``LocalNode.build_app`` path (SQLite, offline gate engaged).
The tests register a password-envelope account and prove:
a wrong current password migrates nothing; migration
deletes the password wrap and preserves the DEK so existing
history still decrypts under the unlock secret; the login
password cannot unlock afterwards; login alone no longer
populates the DEK cache (§7.6); and a locked write fails
closed despite the node's edge key file.
"""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from airunner_engine.utils.crypto.data_encryption import (
    DataEncryptionError,
)
from airunner_engine.utils.crypto.dek_cache import (
    cache_evict,
    cache_get,
)
from airunner_engine.utils.crypto.user_encrypted_type import (
    UserEncryptedText,
)
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from .client_keys_helpers import (
    BASE,
    PASSWORD,
    UNLOCK,
    account_id_of,
    bearer,
    boot_node,
    envelope_row,
    migrate,
    migrate_body,
    node_client,
    password_wrap,
    register,
    unlock,
)

_EMAIL = "owner@example.local"


@pytest.fixture(scope="module")
def node(tmp_path_factory: pytest.TempPathFactory) -> Iterator:
    """Boot one Local Node for this module."""
    yield from boot_node(tmp_path_factory, "client-keys")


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
    """Encrypt history under the pre-migration (password) DEK."""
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


def test_status_before_migration(
    client: TestClient, owner: dict, account_id: int
) -> None:
    """A fresh account reports unmigrated; password wrap exists."""
    if envelope_row(account_id) is not None:
        pytest.skip("module owner already migrated by a prior test")
    response = client.get(f"{BASE}/status", headers=bearer(owner))
    assert response.status_code == 200, response.text
    assert response.json()["migrated"] is False
    assert password_wrap(account_id) is not None


def test_wrong_password_migrates_nothing(
    client: TestClient, owner: dict, account_id: int
) -> None:
    """§7 failure rule: wrong old password changes nothing."""
    if envelope_row(account_id) is not None:
        pytest.skip("module owner already migrated by a prior test")
    before = password_wrap(account_id)
    response = client.post(
        f"{BASE}/migrate",
        headers=bearer(owner),
        json=migrate_body(password="not the password"),
    )
    assert response.status_code == 400, response.text
    assert envelope_row(account_id) is None
    assert password_wrap(account_id) == before


def test_migration_deletes_password_wrap(
    account_id: int, migrated: dict
) -> None:
    """After §7.4 the old password wrap is gone; A3 row exists."""
    assert migrated["migrated"] is True
    assert password_wrap(account_id) is None
    row = envelope_row(account_id)
    assert row is not None
    assert row.unlock_wrapped_dek
    assert row.recovery_wrapped_dek
    assert row.unlock_kdf_salt != row.recovery_kdf_salt


def test_history_decrypts_with_unlock_secret(
    client: TestClient,
    migrated: dict,
    account_id: int,
    history_ciphertext: bytes,
) -> None:
    """The same DEK survives migration: history still decrypts."""
    cache_evict(account_id)
    response = unlock(client, migrated, UNLOCK)
    assert response.status_code == 200, response.text
    dek = cache_get(account_id)
    assert dek is not None
    assert Fernet(dek).decrypt(history_ciphertext) == (
        b"pre-migration history"
    )


def test_login_password_cannot_unlock_after_migration(
    client: TestClient, migrated: dict, account_id: int
) -> None:
    """§3: the login credential no longer unwraps anything."""
    cache_evict(account_id)
    response = unlock(client, migrated, PASSWORD)
    assert response.status_code == 400, response.text
    assert cache_get(account_id) is None


def test_login_alone_does_not_populate_dek_cache(
    client: TestClient, migrated: dict, account_id: int
) -> None:
    """§7.6: password login must not cache a migrated DEK."""
    cache_evict(account_id)
    login = client.post(
        "/api/v1/auth/login",
        json={"email": _EMAIL, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    assert cache_get(account_id) is None
    assert password_wrap(account_id) is None


def test_migrate_twice_is_rejected(
    client: TestClient, migrated: dict, account_id: int
) -> None:
    """Re-running migration on a migrated account is a safe 409."""
    response = client.post(
        f"{BASE}/migrate",
        headers=bearer(migrated),
        json=migrate_body(),
    )
    assert response.status_code == 409, response.text


def test_locked_write_fails_closed_on_node(
    migrated: dict, account_id: int
) -> None:
    """§1.3: with no DEK in context the node's writes refuse."""
    cache_evict(account_id)
    column = UserEncryptedText()
    with pytest.raises(
        DataEncryptionError, match="local node is locked"
    ):
        column.process_bind_param("must not be stored", None)
