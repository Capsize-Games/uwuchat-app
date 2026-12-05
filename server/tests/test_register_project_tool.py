"""Unit tests for register_headlesscode_project (confirmed signup).

Covers: the confirm-first gate (ask text + marker), rejection of
unasked confirmations, path shape validation, dashboard preflight
(accept/reject/unreachable), name defaulting, duplicate and
service-error handling, and the missing-user case. Redis markers,
the dashboard client, and the service layer are mocked — no real
Redis, dashboard, or database needed.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

import projects.uwuchat.server.headlesscode_client as hc_client
import projects.uwuchat.server.headlesscode_service as hc_service
import projects.uwuchat.server.tools.code_tools.register_project as mod
from projects.uwuchat.server.headlesscode_service import HeadlesscodeError

AGENT = SimpleNamespace(
    user=SimpleNamespace(id=7),
    chatbot=SimpleNamespace(id=3),
)
REPO = "/home/user/Projects/demo"


def _patch_markers(
    monkeypatch: pytest.MonkeyPatch, consume_result: bool,
) -> tuple[list[str], list[str]]:
    """Stub the Redis confirmation markers; return (marked, consumed)."""
    marked: list[str] = []
    consumed: list[str] = []

    def fake_mark(key: str) -> None:
        marked.append(key)

    def fake_consume(key: str) -> bool:
        consumed.append(key)
        return consume_result

    monkeypatch.setattr(mod, "mark_pending_confirmation", fake_mark)
    monkeypatch.setattr(mod, "consume_pending_confirmation", fake_consume)
    return marked, consumed


def _patch_create(
    monkeypatch: pytest.MonkeyPatch, result=None, error=None,
):
    """Stub headlesscode_service.create_project; return the mock."""
    fake = AsyncMock()
    if error is not None:
        fake.side_effect = error
    else:
        fake.return_value = result
    monkeypatch.setattr(hc_service, "create_project", fake)
    return fake


def _patch_worktree(
    monkeypatch: pytest.MonkeyPatch, result="/wt/demo", error=None,
):
    """Stub headlesscode_client.ensure_worktree; return the mock."""
    fake = AsyncMock()
    if error is not None:
        fake.side_effect = error
    else:
        fake.return_value = result
    monkeypatch.setattr(hc_client, "ensure_worktree", fake)
    return fake


def _status_error(status: int, body: dict) -> httpx.HTTPStatusError:
    """Build an HTTPStatusError with a JSON dashboard body."""
    request = httpx.Request(
        "POST", "http://dashboard/api/projects/ensure-worktree",
    )
    response = httpx.Response(status, json=body, request=request)
    return httpx.HTTPStatusError("bad", request=request, response=response)


def test_unconfirmed_call_asks_and_marks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """First call asks for confirmation and records the marker."""
    marked, _ = _patch_markers(monkeypatch, True)
    fake_create = _patch_create(monkeypatch, result={})
    result = mod.register_headlesscode_project(
        repo_path=REPO, agent=AGENT,
    )
    assert "CONFIRM_REQUIRED" in result
    assert REPO in result
    assert len(marked) == 1
    fake_create.assert_not_awaited()


def test_confirmed_without_ask_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """confirmed=true with no prior ask is refused, not registered."""
    _, consumed = _patch_markers(monkeypatch, False)
    fake_create = _patch_create(monkeypatch, result={})
    result = mod.register_headlesscode_project(
        repo_path=REPO, confirmed=True, agent=AGENT,
    )
    assert "CONFIRM_REQUIRED" in result
    assert len(consumed) == 1
    fake_create.assert_not_awaited()


def test_confirmed_registers_with_explicit_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A consumed marker registers and reports the new project."""
    _patch_markers(monkeypatch, True)
    _patch_worktree(monkeypatch)
    fake_create = _patch_create(
        monkeypatch,
        result={"id": 9, "name": "demo", "repo_path": REPO},
    )
    result = mod.register_headlesscode_project(
        repo_path=REPO, name="demo", confirmed=True, agent=AGENT,
    )
    assert "Registered 'demo'" in result
    fake_create.assert_awaited_once_with(7, "demo", REPO, REPO)


def test_name_defaults_to_directory_basename(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An omitted name falls back to the repo directory name."""
    _patch_markers(monkeypatch, True)
    _patch_worktree(monkeypatch)
    fake_create = _patch_create(
        monkeypatch,
        result={"id": 9, "name": "demo", "repo_path": REPO},
    )
    mod.register_headlesscode_project(
        repo_path=REPO, confirmed=True, agent=AGENT,
    )
    fake_create.assert_awaited_once_with(7, "demo", REPO, REPO)


def test_relative_path_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Relative paths fail validation before any marker or write."""
    marked, _ = _patch_markers(monkeypatch, True)
    fake_create = _patch_create(monkeypatch, result={})
    result = mod.register_headlesscode_project(
        repo_path="Projects/demo", confirmed=True, agent=AGENT,
    )
    assert "can't register" in result
    assert "absolute path" in result
    assert marked == []
    fake_create.assert_not_awaited()


def test_tilde_path_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """~ paths are refused: server-side expansion hits the wrong home."""
    marked, _ = _patch_markers(monkeypatch, True)
    fake_create = _patch_create(monkeypatch, result={})
    result = mod.register_headlesscode_project(
        repo_path="~/Projects/demo", confirmed=True, agent=AGENT,
    )
    assert "can't register" in result
    assert "absolute path" in result
    assert marked == []
    fake_create.assert_not_awaited()


def test_preflight_rejection_blocks_registration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A dashboard 500 on the path fails closed with its detail."""
    _patch_markers(monkeypatch, True)
    fake_worktree = _patch_worktree(
        monkeypatch, error=_status_error(500, {"error": "not a git repo"}),
    )
    fake_create = _patch_create(monkeypatch, result={})
    result = mod.register_headlesscode_project(
        repo_path=REPO, confirmed=True, agent=AGENT,
    )
    assert "can't register" in result
    assert "not a git repo" in result
    fake_worktree.assert_awaited_once_with(REPO)
    fake_create.assert_not_awaited()


def test_preflight_unavailable_falls_through(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Dashboard down/unconfigured keeps settings parity: register."""
    _patch_markers(monkeypatch, True)
    _patch_worktree(
        monkeypatch, error=httpx.ConnectError("down"),
    )
    fake_create = _patch_create(
        monkeypatch,
        result={"id": 9, "name": "demo", "repo_path": REPO},
    )
    result = mod.register_headlesscode_project(
        repo_path=REPO, confirmed=True, agent=AGENT,
    )
    assert "Registered 'demo'" in result
    fake_create.assert_awaited_once_with(7, "demo", REPO, REPO)


def test_duplicate_name_reports_already_registered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A 409 from the service reads as already-done, not an error."""
    _patch_markers(monkeypatch, True)
    _patch_worktree(monkeypatch)
    _patch_create(
        monkeypatch,
        error=HeadlesscodeError(
            "A project named 'demo' already exists", status=409,
        ),
    )
    result = mod.register_headlesscode_project(
        repo_path=REPO, name="demo", confirmed=True, agent=AGENT,
    )
    assert "already registered" in result


def test_service_error_is_reported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Unexpected service failures surface their reason to the model."""
    _patch_markers(monkeypatch, True)
    _patch_worktree(monkeypatch)
    _patch_create(
        monkeypatch, error=HeadlesscodeError("boom", status=500),
    )
    result = mod.register_headlesscode_project(
        repo_path=REPO, confirmed=True, agent=AGENT,
    )
    assert "can't register" in result
    assert "boom" in result


def test_missing_user_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without an agent user there is no account to register under."""
    marked, _ = _patch_markers(monkeypatch, True)
    fake_create = _patch_create(monkeypatch, result={})
    result = mod.register_headlesscode_project(
        repo_path=REPO, confirmed=True, agent=None,
    )
    assert "can't register" in result
    assert marked == []
    fake_create.assert_not_awaited()


def test_tmp_path_accepts_real_directories(tmp_path: Path) -> None:
    """Shape validation passes absolute paths (existence is preflight)."""
    validated, error = mod._validate_repo_path(str(tmp_path))
    assert error is None
    assert validated == str(tmp_path)
