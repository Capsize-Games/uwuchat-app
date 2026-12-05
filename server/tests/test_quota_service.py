"""Unit tests for UwUchat usage reporting.

UwUchat has no subscriptions, tiers, or quotas for sale
(``LOCAL_ARCHITECTURE.md``), so every account — tierless included —
is unlimited with access, and the chat gates never block. Tests are
mock-only — no real database.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from projects.uwuchat_hosted.server.quota_service import (
    get_quota,
    is_over_daily_token_limit,
    is_over_quota,
)

_TARGET = "projects.uwuchat_hosted.server.quota_service"


def _mock_session(account: MagicMock | None) -> MagicMock:
    """Build a mock session returning *account* from get()."""
    session = MagicMock()
    session.get.return_value = account
    session.__enter__ = MagicMock(return_value=session)
    session.__exit__ = MagicMock(return_value=False)
    return session


def _account() -> MagicMock:
    """Build a mock Account row with a tenant schema only."""
    acct = MagicMock()
    acct.tenant_schema = "tenant_test"
    return acct


def _quota_with_counts(period_used: int, today_used: int):
    """Return ``get_quota`` for scripted usage counts."""
    session = _mock_session(_account())
    with patch(f"{_TARGET}.public_session_scope") as scope:
        scope.return_value = session
        session.execute.return_value.scalar_one.side_effect = [
            period_used,
            today_used,
        ]
        return get_quota(42)


def test_get_quota_returns_structure() -> None:
    """get_quota returns every key the client reads."""
    result = _quota_with_counts(0, 0)
    assert result["turns_used"] == 0
    assert result["turns_cap"] is None
    assert result["daily_cap"] is None
    assert result["tier"] is None
    assert result["is_unlimited"] is True
    assert result["has_access"] is True


def test_tierless_account_is_unlimited_with_access() -> None:
    """A tierless account can chat: no caps, no subscription gate."""
    result = _quota_with_counts(10_000, 10_000)
    assert result["has_access"] is True
    assert result["is_unlimited"] is True
    assert result["pct"] == 0.0
    assert result["pct_today"] == 0.0


def test_turns_used_is_counted_for_reporting() -> None:
    """Counting stays for visibility; it enforces nothing."""
    result = _quota_with_counts(12, 3)
    assert result["turns_used"] == 12
    assert result["turns_used_today"] == 3


def test_get_quota_account_not_found_raises() -> None:
    """get_quota raises ValueError when the account is missing."""
    session = _mock_session(None)
    with patch(f"{_TARGET}.public_session_scope") as scope:
        scope.return_value = session
        with pytest.raises(ValueError, match="not found"):
            get_quota(999)


def test_period_is_the_calendar_month() -> None:
    """With no billing period the window is the current month."""
    result = _quota_with_counts(0, 0)
    assert result["period_end"] is None
    assert result["period_days_remaining"] is None
    assert result["period_start"].endswith("T00:00:00")


def test_is_over_quota_never_blocks() -> None:
    """Core chat is not gated, at any usage level."""
    assert is_over_quota(42) is False


def test_daily_token_limit_never_blocks() -> None:
    """The billing token ceiling no longer gates chat."""
    assert is_over_daily_token_limit(42) is False


def test_gates_do_not_consult_the_database() -> None:
    """A broken usage store cannot lock anyone out of chat."""
    with patch(
        f"{_TARGET}.public_session_scope",
        side_effect=RuntimeError("DB connection lost"),
    ):
        assert is_over_quota(42) is False
        assert is_over_daily_token_limit(42) is False
