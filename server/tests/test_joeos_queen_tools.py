"""Tests for the scoped UwUchat JoeOS queen tool."""

from __future__ import annotations

import inspect
import json
from types import SimpleNamespace

import pytest
from airunner_engine.data.tenant import account_id_scope
from airunner_engine.llm.core.tool_registry import ToolCategory, ToolRegistry

import projects.uwuchat.server.tools.joeos_queen_tools as tools
from projects.uwuchat.server.tools.joeos_queen_rate_limit import (
    AccountMissionLimiter,
)


class _Response:
    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return {
            "answer_text": json.dumps(
                {
                    "claims": [
                        {
                            "field": "architecture",
                            "value": "x86_64",
                            "confidence": 1.0,
                            "evidence_ids": ["a" * 64],
                        }
                    ]
                }
            ),
            "score": {"outcome": "accepted", "accuracy": 1.0},
            "mission_report": {
                "missions": [{"mission": {"report_hash": "b" * 64}}],
                "worker_lineage": [{"worker_id": "remote-worker-0"}],
                "cleanup": [{"mission_id": "m", "removed": True}],
            },
        }


def _agent() -> SimpleNamespace:
    return SimpleNamespace(
        user=SimpleNamespace(id=7), chatbot=SimpleNamespace(id=11)
    )


def _authz(monkeypatch: pytest.MonkeyPatch, account: str = "3") -> None:
    monkeypatch.setenv(
        "UWUCHAT_JOEOS_QUEEN_AUTHZ_JSON",
        json.dumps(
            {
                account: {
                    "fields": ["architecture", "load_1m"],
                    "goal_prefixes": ["Report ", "Check "],
                    "decision_policies": ["none", "reobserve_if_load_1m_gt"],
                }
            }
        ),
    )


def _configure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "UWUCHAT_JOEOS_QUEEN_URL", "http://host.docker.internal:8787"
    )
    monkeypatch.setenv("UWUCHAT_JOEOS_QUEEN_TOKEN", "test-token")


def test_unconfigured_tool_does_not_make_a_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("UWUCHAT_JOEOS_QUEEN_URL", raising=False)
    monkeypatch.delenv("UWUCHAT_JOEOS_QUEEN_TOKEN", raising=False)
    output = tools.run_joeos_queen_mission(
        "Report architecture.", ["architecture"]
    )
    assert "not enabled" in output


def test_scoped_tool_posts_contract_and_returns_citations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict = {}
    _configure(monkeypatch)
    _authz(monkeypatch)

    def fake_post(url: str, **kwargs: object) -> _Response:
        captured["url"] = url
        captured.update(kwargs)
        return _Response()

    monkeypatch.setattr(tools.requests, "post", fake_post)
    with account_id_scope(3):
        output = json.loads(
            tools.run_joeos_queen_mission(
                "Report architecture.", ["architecture"], agent=_agent()
            )
        )
    assert captured["url"].endswith("/v1/operator")
    assert captured["json"] == {
        "goal": "Report architecture.", "fields": ["architecture"]
    }
    assert captured["headers"] == {"Authorization": "Bearer test-token"}
    assert output["verified"] is True
    assert output["citations"] == ["a" * 64]
    assert output["report_hashes"] == ["b" * 64]


def test_policy_is_forwarded_and_changed_fields_are_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure(monkeypatch)
    _authz(monkeypatch)
    posts: list[object] = []

    def fake_post(*args: object, **kwargs: object) -> _Response:
        posts.append((args, kwargs))
        return _Response()

    monkeypatch.setattr(tools.requests, "post", fake_post)
    policy = {
        "kind": "reobserve_if_load_1m_gt",
        "field": "load_1m",
        "threshold": 0.5,
    }
    with account_id_scope(3):
        output = json.loads(
            tools.run_joeos_queen_mission(
                "Report load.", ["load_1m"], policy, agent=_agent()
            )
        )
        rejected = tools.run_joeos_queen_mission(
            "Check changed load.", ["load_1m", "changed:load_1m"], policy,
            agent=_agent(),
        )
        malformed = tools.run_joeos_queen_mission(
            "Report load.", ["load_1m"], ["not-a-policy"], agent=_agent()
        )
    assert (
        posts[0][1]["json"]["decision_policy"] == policy  # type: ignore[index]
    )
    assert output["verified"] is True
    assert "compatible load decision policy" in rejected
    assert "compatible load decision policy" in malformed
    assert len(posts) == 1


def test_unauthorized_account_cannot_contact_queen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure(monkeypatch)
    _authz(monkeypatch, account="3")
    monkeypatch.setattr(
        tools.requests,
        "post",
        lambda *args, **kwargs: pytest.fail(
            "unauthorized account contacted queen"
        ),
    )
    with account_id_scope(99):
        output = tools.run_joeos_queen_mission(
            "Report architecture.", ["architecture"], agent=_agent()
        )
    assert "not authorized" in output


def test_self_confirming_argument_is_not_an_authorization_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure(monkeypatch)
    _authz(monkeypatch)
    monkeypatch.setattr(
        tools.requests,
        "post",
        lambda *args, **kwargs: pytest.fail(
            "self-confirming call contacted queen"
        ),
    )
    with account_id_scope(3):
        with pytest.raises(TypeError):
            tools.run_joeos_queen_mission(  # type: ignore[call-arg]
                "Report architecture.",
                ["architecture"],
                confirmed=True,
                agent=_agent(),
            )


def test_tool_rejects_missing_authenticated_context_before_post(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure(monkeypatch)
    _authz(monkeypatch)
    monkeypatch.setattr(
        tools.requests,
        "post",
        lambda *args, **kwargs: pytest.fail("queen must not be contacted"),
    )
    output = tools.run_joeos_queen_mission(
        "Report architecture.", ["architecture"]
    )
    assert "authenticated" in output


def test_tool_is_registered_without_confirmation_parameter() -> None:
    info = ToolRegistry.get("run_joeos_queen_mission")
    assert info is not None
    assert info.category is ToolCategory.SYSTEM
    assert info.defer_loading is False
    assert info.requires_agent is True
    assert "confirmed" not in inspect.signature(
        tools.run_joeos_queen_mission
    ).parameters


def test_mission_limits_are_per_account_and_release_active_slot() -> None:
    limiter = AccountMissionLimiter(
        max_concurrent=1, max_per_window=2, window_seconds=60
    )
    assert limiter.acquire(3) == (True, None)
    assert limiter.acquire(3) == (False, "concurrency")
    assert limiter.acquire(4) == (True, None)
    limiter.release(3)
    assert limiter.acquire(3) == (True, None)
    limiter.release(3)
    assert limiter.acquire(3) == (False, "rate")


def test_rate_limit_prevents_queen_contact(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure(monkeypatch)
    _authz(monkeypatch)
    monkeypatch.setattr(
        tools,
        "_MISSION_LIMITER",
        AccountMissionLimiter(max_concurrent=1, max_per_window=0),
    )
    monkeypatch.setattr(
        tools.requests,
        "post",
        lambda *args, **kwargs: pytest.fail(
            "rate-limited mission contacted queen"
        ),
    )
    with account_id_scope(3):
        output = tools.run_joeos_queen_mission(
            "Report architecture.", ["architecture"], agent=_agent()
        )
    assert "rate limit" in output
