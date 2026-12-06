"""Optional runtime hook registry for prepaid code credits.

Core UwUChat (and the Local Node) never hard-import ``hosted/``. Hosted
deployments register their credit-check and debit callbacks via
:func:`register_code_credits_hooks` (for example from
``UwuchatHostedExtension.ready()``).
"""

from __future__ import annotations

import importlib
import logging
from decimal import Decimal
from typing import Callable

logger = logging.getLogger(__name__)

HasCreditsFn = Callable[[int], bool]
DebitUsageFn = Callable[[int, str, Decimal], Decimal]

_has_credits_hook: HasCreditsFn | None = None
_debit_usage_hook: DebitUsageFn | None = None


def register_code_credits_hooks(
    has_credits_fn: HasCreditsFn | None,
    debit_usage_fn: DebitUsageFn | None,
) -> None:
    """Register hosted code-credit callbacks at runtime."""
    global _has_credits_hook, _debit_usage_hook
    _has_credits_hook = has_credits_fn
    _debit_usage_hook = debit_usage_fn


def clear_code_credits_hooks() -> None:
    """Clear registered code-credit callbacks (primarily for tests)."""
    register_code_credits_hooks(None, None)


def _optional_hosted_module():
    """Return the optional hosted credits module if installed, else None."""
    try:
        return importlib.import_module(
            "projects.uwuchat_hosted.server.code_credits_service"
        )
    except ImportError:
        return None


def has_credits(account_id: int) -> bool:
    """Check whether *account_id* has prepaid code credits."""
    if _has_credits_hook is not None:
        return bool(_has_credits_hook(account_id))
    mod = _optional_hosted_module()
    if mod is not None:
        return bool(mod.has_credits(account_id))
    return False


def debit_session_usage(
    account_id: int, session_id: str, cost_usd: Decimal,
) -> Decimal:
    """Debit *cost_usd* for a completed session if a credits hook exists."""
    if _debit_usage_hook is not None:
        return _debit_usage_hook(account_id, session_id, cost_usd)
    mod = _optional_hosted_module()
    if mod is not None:
        return mod.debit_session_usage(account_id, session_id, cost_usd)
    logger.debug(
        "No code-credits provider registered; skipping debit for session %s",
        session_id,
    )
    return Decimal("0")


__all__ = [
    "clear_code_credits_hooks",
    "debit_session_usage",
    "has_credits",
    "register_code_credits_hooks",
]
