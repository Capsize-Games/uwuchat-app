"""Access is not decided by any registered billing provider.

The framework keeps its billing-provider interface for other
products, but UwUchat core chat must stay open whatever provider a
deployment has registered — including one that requires a
subscription and grants tierless accounts nothing.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from airunner_engine.billing import (
    reset_billing_provider,
    set_billing_provider,
)

from projects.uwuchat_hosted.server.quota_service import (
    QuotaResult,
    get_quota,
    is_over_daily_token_limit,
    is_over_quota,
)

_TARGET = "projects.uwuchat_hosted.server.quota_service"


class _RequiringProvider:
    """Provider that would deny every tierless account if consulted."""

    def requires_subscription(self) -> bool:
        """Return True — a tier is required under this provider."""
        return True

    def turns_cap(self, tier: str | None) -> int | None:
        """Return a zero allowance for every tier."""
        del tier
        return 0

    def daily_turns_cap(self, tier: str | None) -> int | None:
        """Return a zero daily allowance for every tier."""
        del tier
        return 0

    def daily_token_cap(self, tier: str | None) -> int | None:
        """Return a zero token allowance for every tier."""
        del tier
        return 0

    def period_days(self, tier: str | None) -> int:
        """Return a nominal period length."""
        del tier
        return 30


@pytest.fixture(autouse=True)
def _clean_registry():
    """Never leak an installed provider between tests."""
    reset_billing_provider()
    yield
    reset_billing_provider()


def _get_quota() -> QuotaResult:
    """Return get_quota with a mocked account and zero counts."""
    acct = MagicMock()
    acct.tenant_schema = "tenant_test"
    session = MagicMock()
    session.get.return_value = acct
    session.__enter__ = MagicMock(return_value=session)
    session.__exit__ = MagicMock(return_value=False)
    with patch(f"{_TARGET}.public_session_scope") as scope:
        scope.return_value = session
        session.execute.return_value.scalar_one.return_value = 0
        return get_quota(42)


def test_requiring_provider_cannot_block_tierless_chat() -> None:
    """A subscription-requiring provider does not gate UwUchat."""
    set_billing_provider(_RequiringProvider())
    assert is_over_quota(42) is False
    assert is_over_daily_token_limit(42) is False


def test_quota_ignores_provider_caps() -> None:
    """Reported quota is unlimited even under zero provider caps."""
    set_billing_provider(_RequiringProvider())
    result = _get_quota()
    assert result["has_access"] is True
    assert result["is_unlimited"] is True
    assert result["turns_cap"] is None
    assert result["tier"] is None


def test_result_shape_keeps_client_keys() -> None:
    """The response keeps every key the client reads."""
    expected = {
        "turns_used",
        "turns_used_today",
        "turns_cap",
        "daily_cap",
        "pct",
        "pct_today",
        "period_start",
        "period_end",
        "period_days_remaining",
        "tier",
        "is_unlimited",
        "has_access",
    }
    assert expected.issubset(QuotaResult.__annotations__)
