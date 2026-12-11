"""Global bandwidth limiter and traffic counter shared by all running downloads."""
from __future__ import annotations

import asyncio
import time


class RateLimiter:
    """Smooth byte-rate limiter. Each call reserves a time slot after the previous one.

    A rate of 0 means unlimited. Only used from the engine's event-loop thread, so it
    needs no locking: no `await` happens between reading and updating `_next`.
    """

    def __init__(self, rate_bytes_per_s: float = 0.0):
        self.rate = float(rate_bytes_per_s)
        self._next = 0.0

    def set_rate(self, rate_bytes_per_s: float) -> None:
        self.rate = max(0.0, float(rate_bytes_per_s))

    async def acquire(self, nbytes: int) -> None:
        rate = self.rate
        if rate <= 0 or nbytes <= 0:
            return
        now = time.monotonic()
        start = max(self._next, now)
        self._next = start + nbytes / rate
        delay = start - now
        if delay > 0:
            await asyncio.sleep(delay)


class TrafficCounter:
    """Total payload bytes received by the engine since start-up (monotonic)."""

    def __init__(self) -> None:
        self.total = 0
