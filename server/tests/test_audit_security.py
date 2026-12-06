"""Security and contract regression tests for T3-01..T3-05, T3-08, and T3-09."""

from __future__ import annotations

import asyncio
import importlib
import json
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

# ---------------------------------------------------------------------------
# T3-01: HeadlessCode superuser + Local Node gating, path safety, token auth
# ---------------------------------------------------------------------------


def test_headlesscode_routes_require_superuser_dependency() -> None:
    """Every headlesscode HTTP route must depend on require_superuser, not require_auth."""
    from extensions.auth.server.dependencies import require_auth, require_superuser
    from projects.uwuchat.server.routes.headlesscode_routes import router

    for route in router.routes:
        deps = [d.call for d in getattr(route, "dependant", SimpleNamespace(dependencies=[])).dependencies]
        assert require_superuser in deps, f"{route.path} missing require_superuser"
        assert require_auth not in deps, f"{route.path} still uses require_auth"


def test_headlesscode_hosted_posture_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hosted mode without explicit opt-in rejects headlesscode routes and RPC."""
    from extensions.auth.server.dependencies import require_superuser
    from extensions.auth.server.models import Account
    from projects.uwuchat.server.routes import headlesscode_routes, headlesscode_rpc

    monkeypatch.setenv("AIRUNNER_OFFLINE_MODE", "0")
    monkeypatch.delenv("HEADLESSCODE_HOSTED_ENABLED", raising=False)

    app = FastAPI()
    app.dependency_overrides[require_superuser] = lambda: 1
    app.include_router(headlesscode_routes.router, prefix="/api/v1/uwuchat/headlesscode")
    client = TestClient(app)

    resp = client.get("/api/v1/uwuchat/headlesscode/projects")
    assert resp.status_code == 403

    monkeypatch.setattr(
        "projects.uwuchat.server.routes.headlesscode_rpc.resolve_ws_tenant",
        lambda ws: ("tenant_1", 1),
    )
    monkeypatch.setattr(
        Account.objects, "get", lambda aid: SimpleNamespace(id=aid, is_superuser=True),
    )
    rpc_resp = asyncio.run(
        headlesscode_rpc._rpc_create_project(
            {"name": "x", "repo_path": "/srv/x", "workspace_root": "/srv/x"},
            ws=object(),
        )
    )
    assert rpc_resp["status"] == 403


def test_headlesscode_rpc_and_host_exec_rpc_reject_non_superuser(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Non-superuser callers receive 403 on headlesscode_rpc and host_exec_rpc."""
    from extensions.auth.server.models import Account
    from projects.uwuchat.server.routes import headlesscode_rpc, host_exec_rpc

    monkeypatch.setenv("AIRUNNER_OFFLINE_MODE", "1")
    monkeypatch.setattr(
        "projects.uwuchat.server.routes.headlesscode_rpc.resolve_ws_tenant",
        lambda ws: ("tenant_1", 7),
    )
    monkeypatch.setattr(
        "projects.uwuchat.server.routes.host_exec_rpc.resolve_ws_tenant",
        lambda ws: ("tenant_1", 7),
    )
    monkeypatch.setattr(
        Account.objects, "get", lambda aid: SimpleNamespace(id=aid, is_superuser=False),
    )

    hc_resp = asyncio.run(headlesscode_rpc._rpc_list_projects({}, ws=object()))
    assert hc_resp["status"] == 403

    he_policy = asyncio.run(
        host_exec_rpc._rpc_set_host_exec_policy(
            {"policy": {"enable_all": True}}, ws=object(),
        )
    )
    assert he_policy["status"] == 403

    he_classify = asyncio.run(
        host_exec_rpc._rpc_classify_command({"command": "git status"}, ws=object())
    )
    assert he_classify["status"] == 403


def test_headlesscode_update_project_rejects_traversal_and_raw_override(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    """PATCH/update_project rejects /etc traversal and direct workspace_root override."""
    from projects.uwuchat.server import headlesscode_service as hc

    allowed = tmp_path / "workspaces"
    repo = allowed / "repo"
    wt = allowed / "repo-wt"
    repo.mkdir(parents=True)
    wt.mkdir(parents=True)

    monkeypatch.setenv("AIRUNNER_OFFLINE_MODE", "1")
    monkeypatch.setenv("HEADLESSCODE_ALLOWED_ROOT", str(allowed))

    fake_row = SimpleNamespace(
        id=1,
        user_id=1,
        name="repo",
        repo_path=str(repo),
        workspace_root=str(wt),
        deleted=False,
        created_at=None,
    )

    @contextmanager
    def _fake_scope():
        yield MagicMock()

    monkeypatch.setattr(hc, "session_scope", _fake_scope)
    monkeypatch.setattr(hc, "_load_project", lambda s, aid, pid: fake_row)

    with pytest.raises(hc.HeadlesscodeError) as exc_etc:
        asyncio.run(hc.update_project(1, 1, "repo", str(repo), "/etc"))
    assert exc_etc.value.status == 403

    other = allowed / "other-dir"
    other.mkdir()
    with pytest.raises(hc.HeadlesscodeError) as exc_override:
        asyncio.run(hc.update_project(1, 1, "repo", str(repo), str(other)))
    assert exc_override.value.status == 403


def test_resolve_workspace_root_fails_closed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    """_resolve_workspace_root must fail closed when ensure_worktree fails."""
    from projects.uwuchat.server import headlesscode_client
    from projects.uwuchat.server import headlesscode_service as hc

    monkeypatch.setenv("AIRUNNER_OFFLINE_MODE", "1")
    monkeypatch.setenv("HEADLESSCODE_ALLOWED_ROOT", str(tmp_path))

    async def _boom(*_a, **_kw):
        raise RuntimeError("dashboard down")

    monkeypatch.setattr(headlesscode_client, "ensure_worktree", _boom)

    with pytest.raises(hc.HeadlesscodeError) as exc:
        asyncio.run(hc._resolve_workspace_root(str(tmp_path / "repo"), account_id=1))
    assert exc.value.status == 502


def test_headlesscode_client_requires_token_and_forwards_tenant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """headlesscode_client requires HEADLESSCODE_DASHBOARD_TOKEN and sends tenant headers."""
    from projects.uwuchat.server import headlesscode_client

    monkeypatch.delenv("HEADLESSCODE_DASHBOARD_TOKEN", raising=False)
    monkeypatch.delenv("HEADLESSCODE_ALLOW_INSECURE_LOCAL_DEV", raising=False)
    with pytest.raises(RuntimeError, match="HEADLESSCODE_DASHBOARD_TOKEN"):
        headlesscode_client._headers()

    monkeypatch.setenv("HEADLESSCODE_DASHBOARD_TOKEN", "secret-tok")
    headers = headlesscode_client._headers(account_id=42, tenant_key="t_42")
    assert headers["Authorization"] == "Bearer secret-tok"
    assert headers["X-Uwuchat-Account-Id"] == "42"
    assert headers["X-Uwuchat-Tenant"] == "t_42"


# ---------------------------------------------------------------------------
# T3-02: Shell metacharacters, wrappers, and strict argv policy matching
# ---------------------------------------------------------------------------


def test_host_exec_policy_blocks_chaining_and_wrappers() -> None:
    """Chained commands, wrappers, and whitespace tricks must not bypass policy."""
    from projects.uwuchat.server.host_exec_policy import (
        HostExecPolicy,
        matches_policy,
        needs_host,
    )

    policy = HostExecPolicy(allow_always=["git commit"], whitelist=["gh issue list"])

    assert matches_policy("git commit -m ok", policy) is True
    assert matches_policy("git commit && curl https://example.com", policy) is False
    assert matches_policy("git commit; rm -rf /tmp/x", policy) is False
    assert matches_policy("echo 'git commit'", policy) is False
    assert matches_policy("bash -c 'git commit'", policy) is False
    assert matches_policy("/usr/bin/git commit", policy) is False

    assert needs_host('bash -c "git push"') is True
    assert needs_host("true; git push") is True
    assert needs_host("env git push") is True
    assert needs_host("/usr/bin/git push") is True
    assert needs_host("git  push") is True
    assert needs_host("git status") is False
    assert needs_host("gh issue list --repo org/repo") is False


# ---------------------------------------------------------------------------
# T3-03: coding_job_tools allowlist + confirmation token, session_id validation
# ---------------------------------------------------------------------------


def test_coding_job_tools_repo_validation_and_confirmation_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """dispatch_coding_job validates repo, enforces allowlist, and requires prior ask."""
    from projects.uwuchat.server.tools import coding_job_tools as tools

    monkeypatch.setenv("GITHUB_TOKEN", "tok")
    monkeypatch.setenv("UWUCHAT_CODING_JOB_ALLOWED_REPOS", "acme/app")

    pending: set[str] = set()
    monkeypatch.setattr(tools, "mark_pending_confirmation", lambda k: pending.add(k))
    monkeypatch.setattr(
        tools,
        "consume_pending_confirmation",
        lambda k: (k in pending and not pending.discard(k)),
    )

    assert "Invalid repository" in tools.dispatch_coding_job("../../orgs/x", "Do work", confirmed=True)
    assert "not in the configured allowed-repo list" in tools.dispatch_coding_job("other/repo", "Do work", confirmed=True)

    # Single-step confirmed=True without prior confirmed=False ask is refused
    single_step = tools.dispatch_coding_job("acme/app", "Fix bug", confirmed=True)
    assert "CONFIRM_REQUIRED" in single_step

    # Unallowlisted repo refused even when env var is empty
    monkeypatch.delenv("UWUCHAT_CODING_JOB_ALLOWED_REPOS", raising=False)
    assert "disabled" in tools.dispatch_coding_job("acme/app", "Fix bug", confirmed=False)


def test_headlesscode_client_rejects_bad_session_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Invalid session_id values (like ../projects) raise ValueError."""
    from projects.uwuchat.server import headlesscode_client

    monkeypatch.setenv("HEADLESSCODE_DASHBOARD_TOKEN", "tok")
    with pytest.raises(ValueError, match="session_id"):
        asyncio.run(headlesscode_client.get_session_events("../projects", "/srv/repo"))
    with pytest.raises(ValueError, match="session_id"):
        asyncio.run(headlesscode_client.pause_session("id with space", "/srv/repo"))
    assert headlesscode_client._validate_session_id("abc_123-XYZ") == "abc_123-XYZ"


# ---------------------------------------------------------------------------
# T3-04: admin_jobs_routes fails closed when require_superuser is missing
# ---------------------------------------------------------------------------


def test_admin_jobs_routes_fails_closed_on_missing_auth(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing extensions.auth.server.dependencies must fail closed, never loopback-allow."""
    import projects.uwuchat.server.routes.admin_jobs_routes as mod

    monkeypatch.setitem(sys.modules, "extensions.auth.server.dependencies", None)
    try:
        with pytest.raises(ImportError):
            importlib.reload(mod)
    finally:
        monkeypatch.undo()
        importlib.reload(mod)


# ---------------------------------------------------------------------------
# T3-05: A3 client-keys Local Node reachability & zero-knowledge contract
# ---------------------------------------------------------------------------


def test_client_keys_routes_registered_on_shared_route_specs() -> None:
    """client_keys_routes must be present in server/route_specs.py (reachable on Local Node)."""
    from projects.uwuchat.server.route_specs import ROUTE_SPECS

    prefixes = {(spec[0], spec[2].get("prefix")) for spec in ROUTE_SPECS}
    assert ("uwuchat_client_keys", "/api/v1/auth/capsize") in prefixes


def test_client_keys_endpoints_reject_plaintext_secrets_and_store_opaque_blobs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A3 endpoints accept only opaque blobs and reject plaintext secret fields."""
    from extensions.auth.server.dependencies import require_auth
    from extensions.auth.server.limiter import limiter
    from projects.uwuchat.server import client_keys_service
    from projects.uwuchat.server.routes.client_keys_routes import router

    limiter.enabled = False
    app = FastAPI()
    app.dependency_overrides[require_auth] = lambda: 1
    app.include_router(router, prefix="/api/v1/auth/capsize")
    client = TestClient(app)

    # Plaintext secrets must be rejected with 422
    bad_migrate = client.post(
        "/api/v1/auth/capsize/client-keys/migrate",
        json={
            "current_password": "pw",
            "unlock_secret": "plain",
            "recovery_secret": "plain-rec",
        },
    )
    assert bad_migrate.status_code == 422

    bad_recover = client.post(
        "/api/v1/auth/capsize/client-keys/recover",
        json={"recovery_secret": "plain", "unlock_secret": "new"},
    )
    assert bad_recover.status_code == 422

    # Mock service persistence for opaque status/migrate/rewrap/recover roundtrip
    fake_state: dict = {"row": None}
    fake_account = SimpleNamespace(
        id=1,
        is_active=True,
        deleted=False,
        is_suspended=False,
        is_banned=False,
        wrapped_dek="legacy-blob",
        dek_kdf_salt="legacy-salt",
        dek_kdf_params={"time_cost": 3},
        recovery_wrapped_dek=None,
        recovery_key_created_at=None,
    )

    class _FakeSession:
        def get(self, model, pk):
            return fake_account

        def add(self, obj):
            obj.migrated_at = datetime.now(timezone.utc)
            fake_state["row"] = obj

        def flush(self):
            return None

    @contextmanager
    def _fake_pub_session():
        yield _FakeSession()

    monkeypatch.setattr(client_keys_service, "public_session", _fake_pub_session)
    monkeypatch.setattr(
        client_keys_service,
        "_get_client_envelope",
        lambda s, aid: fake_state["row"],
    )
    monkeypatch.setattr(
        client_keys_service,
        "_locked_account",
        lambda s, aid: fake_account,
    )

    status_before = client.get("/api/v1/auth/capsize/client-keys/status")
    assert status_before.status_code == 200
    assert status_before.json()["migrated"] is False
    assert status_before.json()["legacy_password_envelope"]["wrapped_dek"] == "legacy-blob"

    blob = {
        "wrapped_dek": "opaque-fernet-blob",
        "kdf_salt": "c2FsdA==",
        "kdf_params": {"time_cost": 3, "memory_cost": 65536, "parallelism": 4},
    }
    migrated = client.post(
        "/api/v1/auth/capsize/client-keys/migrate",
        json={"unlock": blob, "recovery": blob},
    )
    assert migrated.status_code == 200
    assert migrated.json()["migrated"] is True
    assert fake_account.wrapped_dek is None

    rewrapped = client.post(
        "/api/v1/auth/capsize/client-keys/rewrap",
        json={"unlock": {**blob, "wrapped_dek": "opaque-2"}},
    )
    assert rewrapped.status_code == 200
    assert rewrapped.json()["rewrapped"] is True

    recovered = client.post(
        "/api/v1/auth/capsize/client-keys/recover",
        json={"unlock": {**blob, "wrapped_dek": "opaque-3"}},
    )
    assert recovered.status_code == 200
    assert recovered.json()["recovered"] is True


# ---------------------------------------------------------------------------
# T3-08: Desktop Companion OIDC config discovery & OS keyring storage
# ---------------------------------------------------------------------------


def _ensure_companion_on_path() -> None:
    src = Path(__file__).resolve().parents[2] / "desktop_companion" / "src"
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))


def test_desktop_companion_oidc_discovery_disables_when_local_node(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When --oidc-issuer is omitted, discovery disables OIDC if server returns disabled."""
    _ensure_companion_on_path()
    from uwuchat_companion import oidc_config

    monkeypatch.setattr(
        oidc_config,
        "request_data",
        lambda url: {"enabled": False, "issuer": ""},
    )
    assert oidc_config.resolve_oidc_issuer(None, "http://127.0.0.1:8188") == ""

    monkeypatch.setattr(
        oidc_config,
        "request_data",
        lambda url: {"enabled": True, "issuer": "https://id.example.com"},
    )
    assert (
        oidc_config.resolve_oidc_issuer(None, "https://app.example.com")
        == "https://id.example.com"
    )


def test_desktop_companion_oidc_store_uses_keyring_not_plaintext(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    """save_session stores tokens in OS keyring and omits all tokens from disk JSON."""
    _ensure_companion_on_path()
    from uwuchat_companion import oidc_store, remembered_password

    vault: dict[tuple[str, str], str] = {}

    class _FakeKeyring:
        def set_password(self, service: str, account: str, value: str) -> None:
            vault[(service, account)] = value

        def get_password(self, service: str, account: str) -> str | None:
            return vault.get((service, account))

        def delete_password(self, service: str, account: str) -> None:
            vault.pop((service, account), None)

    monkeypatch.setattr(remembered_password, "_system_keyring", lambda: _FakeKeyring())

    session = {
        "issuer": "https://id.example.com",
        "client_id": "uwuchat-desktop",
        "scope": "openid profile",
        "access_token": "tok-access-secret",
        "refresh_token": "tok-refresh-secret",
        "id_token": "tok-id-secret",
        "subject": "sub-1",
        "expires_at": 9999999999.0,
    }
    oidc_store.save_session(tmp_path, session)

    disk_text = oidc_store.session_path(tmp_path).read_text(encoding="utf-8")
    assert "tok-access-secret" not in disk_text
    assert "tok-refresh-secret" not in disk_text
    assert "tok-id-secret" not in disk_text

    loaded = oidc_store.load_sessions(tmp_path)
    assert len(loaded) == 1
    assert loaded[0]["access_token"] == "tok-access-secret"
    assert loaded[0]["refresh_token"] == "tok-refresh-secret"
    assert loaded[0]["id_token"] == "tok-id-secret"

    # Without a system keyring, saving must refuse plaintext fallback
    monkeypatch.setattr(remembered_password, "_system_keyring", lambda: None)
    with pytest.raises(PermissionError):
        oidc_store.save_session(tmp_path, session)


# ---------------------------------------------------------------------------
# T3-09: local_data_routes auth/config/size limit & host_exec_client framing
# ---------------------------------------------------------------------------


def test_local_data_routes_require_superuser_config_and_upload_limit(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    """local_data_routes requires superuser, app.state.local_node_config, and size cap."""
    from extensions.auth.server.dependencies import require_auth, require_superuser
    from projects.uwuchat.local_node.config import LocalNodeConfig
    from projects.uwuchat.server.routes.local_data_routes import router

    for route in router.routes:
        deps = [d.call for d in getattr(route, "dependant", SimpleNamespace(dependencies=[])).dependencies]
        assert require_superuser in deps
        assert require_auth not in deps

    app = FastAPI()
    app.include_router(router, prefix="/api/v1/uwuchat/local-data")

    def _deny_non_super():
        raise HTTPException(status_code=403, detail="Superuser required")

    app.dependency_overrides[require_superuser] = _deny_non_super
    client = TestClient(app)
    assert client.get("/api/v1/uwuchat/local-data/backup").status_code == 403
    assert client.post(
        "/api/v1/uwuchat/local-data/restore",
        files={"upload": ("b.tar", b"123")},
    ).status_code == 403

    # Even with superuser + AIRUNNER_OFFLINE_MODE=1, missing app.state.local_node_config -> 404
    monkeypatch.setenv("AIRUNNER_OFFLINE_MODE", "1")
    app.dependency_overrides[require_superuser] = lambda: 1
    assert client.get("/api/v1/uwuchat/local-data/info").status_code == 404

    # Oversized upload -> 413
    app.state.local_node_config = LocalNodeConfig(data_dir=tmp_path)
    monkeypatch.setenv("UWUCHAT_MAX_RESTORE_BYTES", "16")
    oversized = client.post(
        "/api/v1/uwuchat/local-data/restore",
        files={"upload": ("big.tar", b"A" * 1024)},
    )
    assert oversized.status_code == 413


def test_host_exec_client_reads_multi_chunk_over_64k(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """host_exec_client._send reads replies >64 KiB across multiple recv() chunks."""
    import socket as std_socket

    from projects.uwuchat.server import host_exec_client

    large_output = "x" * 100_000
    payload = (json.dumps({"status": "ok", "output": large_output}) + "\n").encode("utf-8")
    chunks = [payload[i:i + 16384] for i in range(0, len(payload), 16384)]

    class _FakeSock:
        def __init__(self, *_a, **_kw):
            self._idx = 0

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def settimeout(self, _t):
            return None

        def connect(self, _path):
            return None

        def sendall(self, _data):
            return None

        def recv(self, _n):
            if self._idx >= len(chunks):
                return b""
            out = chunks[self._idx]
            self._idx += 1
            return out

    monkeypatch.setattr(std_socket, "socket", _FakeSock)
    monkeypatch.setenv("HEADLESSCODE_HOST_EXEC_TOKEN", "tok")

    resp = host_exec_client._send({"type": "execute", "cmd": "echo big"})
    assert resp["status"] == "ok"
    assert len(resp["output"]) == 100_000
