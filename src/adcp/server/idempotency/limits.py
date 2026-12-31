"""Limit on how fast one agent can create idempotency keys (AdCP L1 rule 8)."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class IdempotencyInsertLimit:
    """How many new keys one agent may store on one account, per server process.

    The defaults are the spec's recommended ceiling: 60 a second sustained, and
    300 a second over any 10 seconds (2,400 at once, plus 60 a second).

    :param per_second: Sustained rate.
    :param burst: Keys that can be stored at once before ``per_second`` applies.
    """

    per_second: float = 60
    burst: int = 2400

    def __post_init__(self) -> None:
        if not (math.isfinite(self.per_second) and self.per_second > 0):
            raise ValueError(f"per_second must be a positive number, got {self.per_second}")
        if self.burst < 1:
            raise ValueError(f"burst must be at least 1, got {self.burst}")


class InsertBudget:
    """One token bucket per scope, held in this process."""

    def __init__(self, limit: IdempotencyInsertLimit) -> None:
        self._limit = limit
        self._buckets: dict[str, tuple[float, float]] = {}  # scope -> (tokens, updated)
        self._refill_seconds = limit.burst / limit.per_second
        self._swept = 0.0

    def take(self, scope: str, now: float) -> int | None:
        """Spend one insert. Returns whole seconds to wait when none is left."""
        self._drop_full_buckets(now)
        tokens, updated = self._buckets.get(scope, (float(self._limit.burst), now))
        tokens = min(
            float(self._limit.burst), tokens + max(0.0, now - updated) * self._limit.per_second
        )
        if tokens < 1:
            self._buckets[scope] = (tokens, now)
            wait = math.ceil((1 - tokens) / self._limit.per_second)
            return min(3600, max(1, wait))  # The range error.retry_after allows.
        self._buckets[scope] = (tokens - 1, now)
        return None

    def refund(self, scope: str) -> None:
        """Return an insert that stored nothing."""
        if scope in self._buckets:
            tokens, updated = self._buckets[scope]
            self._buckets[scope] = (min(float(self._limit.burst), tokens + 1), updated)

    def _drop_full_buckets(self, now: float) -> None:
        # An idle bucket has refilled, which is how an unknown scope starts.
        if 0 <= now - self._swept < self._refill_seconds:
            return
        self._swept = now
        self._buckets = {
            scope: bucket
            for scope, bucket in self._buckets.items()
            if now - bucket[1] < self._refill_seconds
        }
