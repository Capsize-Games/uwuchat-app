"""Usage reporting for UwUchat accounts.

UwUchat is local software with no subscriptions, tiers, or quotas
for sale (see ``projects/uwuchat/LOCAL_ARCHITECTURE.md``). Core chat
is therefore never gated by a billing provider: every account is
reported as unlimited with access, and the quota checks the
framework streaming route loads from this module always allow the
send. Turn counting stays, so usage remains visible to the account
that produced it; counting is reporting, not enforcement. Local
abuse limits that are not billing (per-tool and per-action rate
limits elsewhere in this project) are unaffected.
"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import TypedDict

from airunner_engine.database.models.pipeline_token_usage import (
    PipelineTokenUsage,
)
from airunner_engine.database.session import public_session_scope
from sqlalchemy import distinct, func, select

from extensions.auth.server.models import Account


class QuotaResult(TypedDict):
    turns_used: int
    turns_used_today: int
    turns_cap: int | None
    daily_cap: int | None
    pct: float
    pct_today: float
    period_start: str
    period_end: str | None
    period_days_remaining: int | None
    tier: str | None
    is_unlimited: bool
    has_access: bool


def _utcnow() -> datetime:
    """Return the current UTC time (naive, matching the DB columns)."""
    return datetime.now(tz=UTC).replace(tzinfo=None)


def _load_tenant_key(account_id: int) -> str:
    """Return the tenant schema key for *account_id*."""
    with public_session_scope() as session:
        acct: Account | None = session.get(Account, account_id)
        if acct is None:
            raise ValueError(f"Account {account_id} not found")
        return acct.tenant_schema


def _period_start() -> datetime:
    """Return the start of the current calendar month (UTC)."""
    now = _utcnow()
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def _count_turns_after(session, tenant_key: str, after: datetime) -> int:
    """Count distinct call chains recorded for a tenant after *after*."""
    result = session.execute(
        select(
            func.count(distinct(PipelineTokenUsage.call_chain_id))
        ).where(
            PipelineTokenUsage.tenant_key == tenant_key,
            PipelineTokenUsage.recorded_at >= after,
            PipelineTokenUsage.skipped.is_(False),
            PipelineTokenUsage.call_chain_id.isnot(None),
        )
    )
    return result.scalar_one() or 0


def _count_turns(tenant_key: str, period_start: datetime) -> tuple[int, int]:
    """Return ``(turns_used, turns_used_today)`` for one tenant."""
    today_start = _utcnow().replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    with public_session_scope() as session:
        return (
            _count_turns_after(session, tenant_key, period_start),
            _count_turns_after(session, tenant_key, today_start),
        )


def _unlimited_result(
    turns_used: int, today: int, period_start: datetime
) -> QuotaResult:
    """Build the tierless, uncapped result for counted usage."""
    return QuotaResult(
        turns_used=turns_used,
        turns_used_today=today,
        turns_cap=None,
        daily_cap=None,
        pct=0.0,
        pct_today=0.0,
        period_start=period_start.isoformat(),
        period_end=None,
        period_days_remaining=None,
        tier=None,
        is_unlimited=True,
        has_access=True,
    )


def get_quota(account_id: int) -> QuotaResult:
    """Return usage state for *account_id*.

    There are no tiers and no caps: ``tier`` is always ``None``,
    ``is_unlimited`` and ``has_access`` are always true, and the
    counted turns are reported for visibility only.
    """
    tenant_key = _load_tenant_key(account_id)
    period_start = _period_start()
    used, today = _count_turns(tenant_key, period_start)
    return _unlimited_result(used, today, period_start)


def is_over_quota(account_id: int) -> bool:
    """Return whether *account_id* may be blocked from chatting.

    Always ``False``: core chat is not gated by paid tiers, caps, or
    subscription state, whatever billing provider a deployment may
    still have registered for other products on the framework.
    """
    del account_id
    return False


def is_over_daily_token_limit(account_id: int) -> bool:
    """Return whether *account_id* is over a daily token ceiling.

    Always ``False`` for the same reason as :func:`is_over_quota`:
    the daily token ceiling was a billing cap, not a local abuse
    limit, and UwUchat sells no quotas.
    """
    del account_id
    return False
