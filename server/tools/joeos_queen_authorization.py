"""Explicit per-account authorization for the JoeOS queen tool.

The model cannot grant itself access.  Deployments that want autonomous
access must provide a small, fail-closed JSON policy keyed by the
request-scoped account id.  The policy is configuration, not a tool
argument, and is checked before the queen endpoint is contacted.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any


_POLICY_ENV = "UWUCHAT_JOEOS_QUEEN_AUTHZ_JSON"
_MAX_GOAL_PREFIXES = 16
_ALLOWED_POLICIES = frozenset({"none", "reobserve_if_load_1m_gt"})


@dataclass(frozen=True)
class QueenAuthorization:
    """One account's explicit queen scope."""

    fields: frozenset[str]
    goal_prefixes: tuple[str, ...]
    decision_policies: frozenset[str]


def _string_list(
    value: Any, *, limit: int, max_length: int
) -> list[str] | None:
    if not isinstance(value, list) or not 1 <= len(value) <= limit:
        return None
    if any(
        not isinstance(item, str) or not item.strip() or len(item) > max_length
        for item in value
    ):
        return None
    if len(set(value)) != len(value):
        return None
    return value


def load_authorizations() -> dict[int, QueenAuthorization]:
    """Parse the deployment policy; malformed or missing config denies all."""
    raw = os.environ.get(_POLICY_ENV, "").strip()
    if not raw:
        return {}
    try:
        document = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    if not isinstance(document, dict):
        return {}
    result: dict[int, QueenAuthorization] = {}
    for account_key, value in document.items():
        if not isinstance(account_key, str) or not account_key.isdigit():
            return {}
        account_id = int(account_key)
        if account_id < 1 or not isinstance(value, dict):
            return {}
        if set(value) != {"fields", "goal_prefixes", "decision_policies"}:
            return {}
        fields = _string_list(value["fields"], limit=64, max_length=128)
        prefixes = _string_list(
            value["goal_prefixes"],
            limit=_MAX_GOAL_PREFIXES,
            max_length=2000,
        )
        policies = _string_list(
            value["decision_policies"], limit=8, max_length=64
        )
        if fields is None or prefixes is None or policies is None:
            return {}
        if any(policy not in _ALLOWED_POLICIES for policy in policies):
            return {}
        result[account_id] = QueenAuthorization(
            fields=frozenset(fields),
            goal_prefixes=tuple(prefixes),
            decision_policies=frozenset(policies),
        )
    return result


def authorize(
    account_id: int,
    goal: str,
    fields: list[str],
    decision_policy: dict[str, Any] | None,
) -> bool:
    """Return whether this exact request is inside the account's policy."""
    policy = load_authorizations().get(account_id)
    if policy is None:
        return False
    if not all(field in policy.fields for field in fields):
        return False
    normalized_goal = goal.strip()
    if not any(
        normalized_goal.startswith(prefix) for prefix in policy.goal_prefixes
    ):
        return False
    policy_kind = (
        "none" if decision_policy is None else decision_policy.get("kind")
    )
    return (
        isinstance(policy_kind, str)
        and policy_kind in policy.decision_policies
    )
