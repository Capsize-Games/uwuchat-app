"""Small account-keyed limits for the bounded JoeOS queen mission."""

from __future__ import annotations

import os
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass


@dataclass
class _AccountState:
    active: int = 0
    started: deque[float] | None = None


class AccountMissionLimiter:
    """Enforce concurrent and rolling-window mission limits per account.

    The limiter intentionally lives at the UwUchat process boundary.  A
    deployment with multiple workers should put the same policy in its
    shared gateway; this class still prevents one account from consuming a
    single worker's bounded queen capacity.
    """

    def __init__(
        self,
        *,
        max_concurrent: int = 1,
        max_per_window: int = 3,
        window_seconds: float = 300.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_concurrent = max(0, int(max_concurrent))
        self.max_per_window = max(0, int(max_per_window))
        self.window_seconds = max(1.0, float(window_seconds))
        self._clock = clock
        self._lock = threading.Lock()
        self._states: defaultdict[int, _AccountState] = defaultdict(
            lambda: _AccountState(started=deque())
        )

    @classmethod
    def from_environment(cls) -> AccountMissionLimiter:
        """Build bounded limits, falling back safely on bad configuration."""

        def _int(name: str, default: int) -> int:
            try:
                value = int(os.environ.get(name, str(default)))
            except (TypeError, ValueError):
                return default
            return value if value >= 0 else default

        def _float(name: str, default: float) -> float:
            try:
                value = float(os.environ.get(name, str(default)))
            except (TypeError, ValueError):
                return default
            return value if value >= 1.0 else default

        return cls(
            max_concurrent=_int(
                "UWUCHAT_JOEOS_QUEEN_MAX_CONCURRENT", 1
            ),
            max_per_window=_int(
                "UWUCHAT_JOEOS_QUEEN_MAX_MISSIONS_PER_WINDOW", 3
            ),
            window_seconds=_float(
                "UWUCHAT_JOEOS_QUEEN_RATE_WINDOW_SECONDS", 300.0
            ),
        )

    def acquire(self, account_id: int) -> tuple[bool, str | None]:
        """Reserve one mission slot, returning ``(allowed, reason)``."""
        now = self._clock()
        with self._lock:
            state = self._states[account_id]
            started = state.started or deque()
            state.started = started
            cutoff = now - self.window_seconds
            while started and started[0] <= cutoff:
                started.popleft()
            if state.active >= self.max_concurrent:
                return False, "concurrency"
            if len(started) >= self.max_per_window:
                return False, "rate"
            state.active += 1
            started.append(now)
            return True, None

    def release(self, account_id: int) -> None:
        """Release one active slot without changing the rate reservation."""
        with self._lock:
            state = self._states.get(account_id)
            if state is None:
                return
            state.active = max(0, state.active - 1)

    def reset_for_tests(self) -> None:
        """Clear state for isolated unit tests."""
        with self._lock:
            self._states.clear()
