"""Hosted-parity gate tests for the A3 client-keys service.

With the Local Node (offline) gate off, every client-keys
entry point refuses with 404 before touching the database,
so a hosted process behaves exactly as before A3 existed.
"""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from projects.uwuchat_hosted.server.capsize_identity.client_keys_service import (
    client_keys_status,
    migrate_client_keys,
    recover_client_keys,
    require_local_node,
    rewrap_client_keys,
)


@pytest.fixture()
def _hosted(monkeypatch: pytest.MonkeyPatch) -> None:
    """Force the Local Node gate off (hosted posture)."""
    monkeypatch.setenv("AIRUNNER_OFFLINE_MODE", "0")


@pytest.mark.usefixtures("_hosted")
def test_gate_refuses_when_hosted() -> None:
    """The gate helper itself 404s outside the Local Node."""
    with pytest.raises(HTTPException) as excinfo:
        require_local_node()
    assert excinfo.value.status_code == 404


@pytest.mark.usefixtures("_hosted")
def test_status_refuses_when_hosted() -> None:
    """Status is unavailable in a hosted process."""
    with pytest.raises(HTTPException) as excinfo:
        client_keys_status(1)
    assert excinfo.value.status_code == 404


@pytest.mark.usefixtures("_hosted")
def test_migrate_refuses_when_hosted() -> None:
    """Migration is unavailable in a hosted process."""
    with pytest.raises(HTTPException) as excinfo:
        migrate_client_keys(1, "pw", "unlock", "recovery")
    assert excinfo.value.status_code == 404


@pytest.mark.usefixtures("_hosted")
def test_rewrap_refuses_when_hosted() -> None:
    """Rewrap is unavailable in a hosted process."""
    with pytest.raises(HTTPException) as excinfo:
        rewrap_client_keys(1, "cur", "unlock", "recovery")
    assert excinfo.value.status_code == 404


@pytest.mark.usefixtures("_hosted")
def test_recover_refuses_when_hosted() -> None:
    """Recovery is unavailable in a hosted process."""
    with pytest.raises(HTTPException) as excinfo:
        recover_client_keys(1, "recovery", "unlock")
    assert excinfo.value.status_code == 404
