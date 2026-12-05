"""Tierless accounts chat without caps or an upgrade prompt.

Supersedes the 2026-10-10 free-allowance decision: under
``LOCAL_ARCHITECTURE.md`` (2026-10-31) UwUchat is free local
software with no tiers for sale, so a tierless account is not on a
capped allowance and is never pointed at a paid trial. Even with
the Stripe billing provider registered (a legacy hosted setup),
the product's quota service must not gate core chat on it.

Tests are mock-only — no real database or Stripe calls.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from airunner_engine.billing import (
    reset_billing_provider,
    set_billing_provider,
)

from extensions.auth.server.billing_provider import StripeBillingProvider
from projects.uwuchat_hosted.server.quota_messages import (
    GENERIC_QUOTA_MESSAGE,
    quota_exceeded_message,
)
from projects.uwuchat_hosted.server.quota_service import (
    get_quota,
    is_over_daily_token_limit,
    is_over_quota,
)


@pytest.fixture(autouse=True)
def _stripe_billing():
    """Register the legacy Stripe provider; product must ignore it."""
    set_billing_provider(StripeBillingProvider())
    yield
    reset_billing_provider()


def _quota_for(period_used: int, today_used: int):
    """Return ``get_quota`` for a tierless account's usage counts."""
    acct = MagicMock()
    acct.tenant_schema = "tenant_test"
    session = MagicMock()
    session.get.return_value = acct
    session.__enter__ = MagicMock(return_value=session)
    session.__exit__ = MagicMock(return_value=False)
    target = "projects.uwuchat_hosted.server.quota_service"
    with patch(f"{target}.public_session_scope") as scope:
        scope.return_value = session
        session.execute.return_value.scalar_one.side_effect = [
            period_used,
            today_used,
        ]
        return get_quota(42)


def test_tierless_quota_has_no_caps_despite_stripe_provider() -> None:
    """No free-tier caps: unlimited, with access, no tier."""
    quota = _quota_for(0, 0)
    assert quota["tier"] is None
    assert quota["turns_cap"] is None
    assert quota["daily_cap"] is None
    assert quota["has_access"] is True
    assert quota["is_unlimited"] is True


def test_fresh_tierless_account_may_chat() -> None:
    assert is_over_quota(42) is False


def test_tierless_account_past_old_free_caps_may_chat() -> None:
    """Usage past the retired 20/month and 5/day caps still chats."""
    quota = _quota_for(500, 500)
    assert quota["turns_used"] == 500
    assert is_over_quota(42) is False
    assert is_over_daily_token_limit(42) is False


def test_quota_message_has_no_trial_or_upgrade_prompt() -> None:
    """Fallback copy sells nothing: no trial, upgrade, or price."""
    message = quota_exceeded_message(42)
    assert message == GENERIC_QUOTA_MESSAGE
    assert "trial" not in message
    assert "upgrade" not in message
    assert "$" not in message
