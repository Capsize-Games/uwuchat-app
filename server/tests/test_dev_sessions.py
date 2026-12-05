"""Tests for dev-mode gating, workspace safety, and freezing.

Unit layer (no database): the local-node gate, fail-closed
workspace resolution, deterministic change ids, and the worktree
freeze excluding harness state. Route layer (``_db``): the HTTP
surface refuses non-superusers and non-local processes with 403.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

import pytest
from airunner_engine.contract_enums import ModelService
from airunner_engine.data.tenant import (
    tenant_key_from_schema,
    tenant_scope,
)
from airunner_engine.database.session import (
    public_session_scope,
    session_scope,
)
from fastapi import FastAPI
from fastapi.testclient import TestClient

from extensions.auth.server.jwt import create_access_token
from extensions.auth.server.limiter import limiter
from extensions.auth.server.middleware import register as register_auth
from extensions.auth.server.models import Account
from projects.uwuchat.server.dev_common import (
    DevError,
    require_dev_node,
    resolve_workspace,
)
from projects.uwuchat.server.dev_pipeline import (
    derive_change_id,
    freeze_worktree,
)
from projects.uwuchat.server.models.headlesscode_project import (
    HeadlesscodeProject,
)
from projects.uwuchat.server.routes.dev_routes import router

PREFIX = "/api/v1/uwuchat/dev"
_START = {"project_id": 1, "harness": "headlesscode", "task": "x"}


@pytest.fixture()
def _hosted(monkeypatch: pytest.MonkeyPatch) -> None:
    """Force the Local Node gate off (hosted posture)."""
    monkeypatch.setenv("AIRUNNER_OFFLINE_MODE", "0")


@pytest.fixture()
def _local(monkeypatch: pytest.MonkeyPatch) -> None:
    """Force the Local Node gate on."""
    monkeypatch.setenv("AIRUNNER_OFFLINE_MODE", "1")


@pytest.mark.usefixtures("_hosted")
def test_gate_refuses_when_hosted() -> None:
    """The dev gate 403s outside the Local Node posture."""
    with pytest.raises(DevError) as excinfo:
        require_dev_node()
    assert excinfo.value.status == 403


@pytest.mark.usefixtures("_local")
def test_gate_passes_when_local() -> None:
    """The dev gate passes on a Local Node."""
    require_dev_node()


def _stub_project(repo: str, workspace: str) -> HeadlesscodeProject:
    """Return an unpersisted project row for workspace checks."""
    return HeadlesscodeProject(
        user_id=1, name="p", repo_path=repo,
        workspace_root=workspace,
    )


def test_workspace_refuses_primary_checkout(tmp_path: Path) -> None:
    """workspace == repo_path (fallback) is refused, not used."""
    repo = tmp_path / "repo"
    repo.mkdir()
    with pytest.raises(DevError) as excinfo:
        resolve_workspace(_stub_project(str(repo), str(repo)))
    assert excinfo.value.status == 409


def test_workspace_refuses_missing_dir(tmp_path: Path) -> None:
    """A workspace that does not exist on disk is refused."""
    missing = tmp_path / "gone"
    project = _stub_project(str(tmp_path / "repo"), str(missing))
    with pytest.raises(DevError) as excinfo:
        resolve_workspace(project)
    assert excinfo.value.status == 409


def test_workspace_refuses_blank() -> None:
    """An empty workspace_root is refused."""
    with pytest.raises(DevError) as excinfo:
        resolve_workspace(_stub_project("/srv/repo", ""))
    assert excinfo.value.status == 409


def test_workspace_accepts_resolved_worktree(tmp_path: Path) -> None:
    """A real, distinct worktree directory resolves."""
    repo = tmp_path / "repo"
    work = tmp_path / "worktree"
    repo.mkdir()
    work.mkdir()
    project = _stub_project(str(repo), str(work))
    assert resolve_workspace(project) == str(work)


def test_derive_change_id_is_deterministic_and_safe() -> None:
    """Change ids are stable per session and conductor-safe."""
    first = derive_change_id("hc-session-1")
    assert first == derive_change_id("hc-session-1")
    assert first != derive_change_id("hc-session-2")
    assert first.startswith("uwu-")
    assert all(c.isalnum() or c == "-" for c in first)


def test_freeze_excludes_harness_state(tmp_path: Path) -> None:
    """The freeze copies the tree minus .headlesscode/."""
    workspace = tmp_path / "ws"
    (workspace / ".headlesscode").mkdir(parents=True)
    (workspace / "code.py").write_text("x = 1\n")
    (workspace / ".headlesscode" / "state.json").write_text("{}")
    repo = tmp_path / "repo"
    repo.mkdir()
    dest = freeze_worktree(str(workspace), str(repo), "uwu-test123")
    assert dest == repo / ".conductor-worktrees" / "uwu-test123"
    assert (dest / "code.py").is_file()
    assert not (dest / ".headlesscode").exists()


def test_freeze_replaces_prior_freeze(tmp_path: Path) -> None:
    """A re-freeze under the same id replaces the stale copy."""
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "v1.txt").write_text("one")
    repo = tmp_path / "repo"
    repo.mkdir()
    freeze_worktree(str(workspace), str(repo), "uwu-test123")
    (workspace / "v1.txt").unlink()
    (workspace / "v2.txt").write_text("two")
    dest = freeze_worktree(str(workspace), str(repo), "uwu-test123")
    assert (dest / "v2.txt").is_file()
    assert not (dest / "v1.txt").exists()


@dataclass
class _TestAccount:
    """Lightweight value object to avoid DetachedInstanceError."""

    id: int
    tenant_schema: str


def _make_account(is_superuser: bool) -> _TestAccount:
    """Create a test Account (plus tenant User row) and return it."""
    with public_session_scope() as session:
        acct = Account(
            email=f"dev-{uuid.uuid4().hex[:8]}@example.com",
            username=f"u_{uuid.uuid4().hex[:8]}",
            password_hash="unused",
            tenant_schema=f"tenant_{uuid.uuid4().hex}",
            auth_provider=ModelService.LOCAL.value,
            is_superuser=is_superuser,
        )
        session.add(acct)
        session.flush()
        result = _TestAccount(
            id=int(acct.id),
            tenant_schema=str(acct.tenant_schema),
        )
    from airunner_engine.database.models.user import User

    key = tenant_key_from_schema(result.tenant_schema)
    with tenant_scope(key), session_scope() as session:
        session.add(User(id=result.id, username=f"u_{result.id}"))
        session.commit()
    return result


def _client() -> TestClient:
    """A test app with auth middleware and the dev router."""
    limiter.enabled = False
    app = FastAPI()
    register_auth(app)
    app.include_router(router, prefix=PREFIX)
    return TestClient(app)


def _headers(account: _TestAccount) -> dict:
    """Return Bearer [REDACTED] headers for *account*."""
    token = create_access_token(account.id, account.tenant_schema)
    return {"Authorization": f"Bearer {token}"}


def test_dev_routes_require_auth(_db: str) -> None:
    """No token -> 401 on the dev endpoints."""
    client = _client()
    assert client.get(f"{PREFIX}/harnesses").status_code == 401
    post = client.post(f"{PREFIX}/sessions", json={})
    assert post.status_code == 401


@pytest.mark.usefixtures("_local")
def test_dev_routes_refuse_non_superuser(_db: str) -> None:
    """A logged-in non-superuser gets 403, even on a local node."""
    acct = _make_account(is_superuser=False)
    client = _client()
    resp = client.get(f"{PREFIX}/harnesses", headers=_headers(acct))
    assert resp.status_code == 403
    resp = client.post(
        f"{PREFIX}/sessions", json=_START, headers=_headers(acct),
    )
    assert resp.status_code == 403


@pytest.mark.usefixtures("_hosted")
def test_dev_routes_refuse_non_local(_db: str) -> None:
    """A superuser on a hosted process still gets 403."""
    acct = _make_account(is_superuser=True)
    client = _client()
    resp = client.get(f"{PREFIX}/harnesses", headers=_headers(acct))
    assert resp.status_code == 403
    resp = client.post(
        f"{PREFIX}/sessions", json=_START, headers=_headers(acct),
    )
    assert resp.status_code == 403


@pytest.mark.usefixtures("_local")
def test_harnesses_listed_for_local_superuser(_db: str) -> None:
    """Local superuser sees the registry with honest flags."""
    acct = _make_account(is_superuser=True)
    resp = _client().get(f"{PREFIX}/harnesses", headers=_headers(acct))
    assert resp.status_code == 200
    entries = {e["id"]: e for e in resp.json()["harnesses"]}
    assert entries["headlesscode"]["available"] is True
    assert entries["muse"]["available"] is False
    assert entries["codex"]["supports_pause"] is False
