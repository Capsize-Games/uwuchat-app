"""Opt-in UwUchat access to a verified local JoeOS queen mission."""

from __future__ import annotations

import json
import os
from typing import Annotated, Any
from urllib.parse import urlparse

import requests

from airunner_engine.data.tenant import get_account_id
from airunner_engine.llm.core.tool_registry import ToolCategory, tool

from projects.uwuchat.server.tools.joeos_queen_authorization import (
    authorize,
)
from projects.uwuchat.server.tools.joeos_queen_rate_limit import (
    AccountMissionLimiter,
)


_QUEEN_URL_ENV = "UWUCHAT_JOEOS_QUEEN_URL"
_QUEEN_TOKEN_ENV = "UWUCHAT_JOEOS_QUEEN_TOKEN"
_QUEEN_TIMEOUT_SECONDS = 55.0
_MAX_FIELDS = 16
_MISSION_LIMITER = AccountMissionLimiter.from_environment()


def _queen_config() -> tuple[str, str] | None:
    """Return the explicitly configured local queen endpoint and token."""
    url = os.environ.get(_QUEEN_URL_ENV, "").strip().rstrip("/")
    token = os.environ.get(_QUEEN_TOKEN_ENV, "").strip()
    if not url or not token:
        return None
    parsed = urlparse(url)
    allowed_hosts = {"127.0.0.1", "localhost", "host.docker.internal"}
    if parsed.scheme != "http" or parsed.hostname not in allowed_hosts:
        return None
    return url, token


def _valid_request(
    goal: str,
    fields: list[str],
    decision_policy: dict[str, Any] | None,
) -> bool:
    """Keep the tool request within the queen's explicit API envelope."""
    return (
        isinstance(goal, str)
        and bool(goal.strip())
        and len(goal) <= 2000
        and isinstance(fields, list)
        and 1 <= len(fields) <= _MAX_FIELDS
        and all(
            isinstance(field, str) and 0 < len(field) <= 128
            for field in fields
        )
        and len(set(fields)) == len(fields)
        and (
            decision_policy is None
            or (
                isinstance(decision_policy, dict)
                and set(decision_policy) == {"kind", "field", "threshold"}
                and decision_policy["kind"] == "reobserve_if_load_1m_gt"
                and decision_policy["field"] == "load_1m"
                and isinstance(decision_policy["threshold"], (int, float))
                and not isinstance(decision_policy["threshold"], bool)
                and 0.0 <= float(decision_policy["threshold"]) <= 1000.0
                and "load_1m" in fields
                and not any(field.startswith("changed:") for field in fields)
            )
        )
    )


def _authenticated_context(agent: Any) -> tuple[int, int, int] | None:
    """Require request-scoped account and framework-injected user identity."""

    account_id = get_account_id()
    user = getattr(agent, "user", None) if agent is not None else None
    chatbot = getattr(agent, "chatbot", None) if agent is not None else None
    user_id = getattr(user, "id", None)
    chatbot_id = getattr(chatbot, "id", None)
    values = (account_id, user_id, chatbot_id)
    if any(
        isinstance(value, bool) or not isinstance(value, int) or value < 1
        for value in values
    ):
        return None
    return account_id, user_id, chatbot_id


def _queen_response(
    url: str,
    token: str,
    goal: str,
    fields: list[str],
    decision_policy: dict[str, Any] | None,
) -> dict[str, Any]:
    """Call the queen's bearer-protected operator endpoint once."""
    response = requests.post(
        f"{url}/v1/operator",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "goal": goal.strip(),
            "fields": fields,
            **(
                {}
                if decision_policy is None
                else {"decision_policy": decision_policy}
            ),
        },
        timeout=_QUEEN_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("queen response is not an object")
    return payload


def _citation_ids(answer_text: Any) -> list[str]:
    """Extract cited evidence identities from a strict claim answer."""
    try:
        claims = json.loads(answer_text).get("claims", [])
        return [
            item_id for claim in claims for item_id in claim["evidence_ids"]
        ]
    except (AttributeError, KeyError, TypeError, json.JSONDecodeError):
        return []


def _repair_count(report: dict[str, Any]) -> int:
    """Project supervisor-recorded retries without returning raw prompts."""

    attempts: list[Any] = []
    decisions = report.get("decisions")
    if isinstance(decisions, list):
        attempts.extend(
            item.get("attempts", [])
            for item in decisions
            if isinstance(item, dict)
        )
    answer = report.get("answer")
    if isinstance(answer, dict):
        attempts.append(answer.get("attempts", []))
    return sum(len(item) - 1 for item in attempts if isinstance(item, list))


def _verified_summary(payload: dict[str, Any]) -> str:
    """Return the compact result, score, hashes, lineage, and citations."""
    report = payload.get("mission_report")
    score = payload.get("score")
    if not isinstance(report, dict) or not isinstance(score, dict):
        raise ValueError("queen response omitted its verified mission report")
    outcome = score.get("outcome")
    if outcome not in {"accepted", "abstained"}:
        raise ValueError("queen response is not a terminal verified outcome")
    missions = report.get("missions", [])
    answer = payload.get("answer_text")
    if not isinstance(answer, str) or not isinstance(missions, list):
        raise ValueError(
            "queen response has an invalid answer or mission list"
        )
    try:
        hashes = [item["mission"]["report_hash"] for item in missions]
    except (KeyError, TypeError) as exc:
        raise ValueError(
            "queen response has an invalid mission report"
        ) from exc
    if not all(
        isinstance(value, str) and len(value) == 64 for value in hashes
    ):
        raise ValueError("queen response has an invalid report hash")
    return json.dumps(
        {
            "verified": True,
            "outcome": outcome,
            "answer": answer,
            "score": score,
            "report_hashes": hashes,
            "citations": _citation_ids(payload.get("answer_text")),
            "worker_lineage": report.get("worker_lineage"),
            "cleanup": report.get("cleanup"),
            "timing": report.get("timing"),
            "repair_count": _repair_count(report),
        },
        sort_keys=True,
    )


@tool(
    name="run_joeos_queen_mission",
    category=ToolCategory.SYSTEM,
    description=(
        "Run the opt-in read-only JoeOS home-host mission through its local "
        "queen when the request-scoped account policy grants this exact "
        "scope. "
        "Use for authorized home-host inventory or a bounded load decision. "
        "Returns verified claims, "
        "report hashes, worker lineage, cleanup status, and citations."
    ),
    return_direct=True,
    requires_agent=True,
    # This opt-in tool is intentionally included in the initial system-tool
    # set once the server is configured.  Deferred discovery caused local
    # Qwen to miss it during the real chat path even when the user named it.
    defer_loading=False,
    keywords=[
        "joeos", "home host", "home server", "host inventory",
        "authorized host", "host change", "queen mission",
    ],
    input_examples=[
        {"goal": "Report the host architecture.", "fields": ["architecture"]},
        {
            "goal": "Check whether CPU count changed.",
            "fields": ["changed:cpu_count"],
        },
        {
            "goal": (
                "Report the current load and finish or re-observe by policy."
            ),
            "fields": ["load_1m"],
            "decision_policy": {
                "kind": "reobserve_if_load_1m_gt",
                "field": "load_1m",
                "threshold": 1.0,
            },
        },
    ],
)
def run_joeos_queen_mission(
    goal: Annotated[str, "The user's bounded read-only host question."],
    fields: Annotated[
        list[str], "Explicit evidence fields requested from the queen."
    ],
    decision_policy: Annotated[
        dict[str, Any] | None,
        "Optional bounded policy: kind reobserve_if_load_1m_gt, field "
        "load_1m, threshold 0..1000.",
    ] = None,
    agent: Any = None,
) -> str:
    """Return a cited result only within the account's configured scope."""
    config = _queen_config()
    if config is None:
        return "The JoeOS queen tool is not enabled for this UwUchat server."
    if not _valid_request(goal, fields, decision_policy):
        return (
            "Provide a short goal, distinct explicit field names, and—when "
            "used—"
            "a compatible load decision policy without changed: fields."
        )
    context = _authenticated_context(agent)
    if context is None:
        return "The JoeOS queen tool requires an authenticated UwUchat user."
    if not authorize(context[0], goal, fields, decision_policy):
        return (
            "The authenticated account is not authorized for this JoeOS "
            "queen scope."
        )
    allowed, reason = _MISSION_LIMITER.acquire(context[0])
    if not allowed:
        if reason == "concurrency":
            return (
                "The JoeOS queen mission is already running for this "
                "account; wait for it to finish."
            )
        return (
            "The JoeOS queen mission rate limit for this account has been "
            "reached; try again later."
        )
    try:
        return _verified_summary(
            _queen_response(*config, goal, fields, decision_policy)
        )
    except requests.RequestException:
        return "The configured JoeOS queen is not reachable."
    except ValueError as exc:
        return f"The JoeOS queen returned an unusable result: {exc}"
    finally:
        _MISSION_LIMITER.release(context[0])
