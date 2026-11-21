"""Per-agent rate limiting with a token bucket (FR-10).

Each agent has a bucket that holds up to ``burst`` tokens and refills at ``per_minute / 60``
tokens per second. A call takes one token; with an empty bucket the call is refused with HTTP 429
and a ``Retry-After`` header. Short bursts are allowed, sustained floods are not — a hijacked
agent cannot, for example, page through the whole CRM in a loop.

In-memory and per process; a shared store (Redis) is only needed when several gateway
instances run side by side.
"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass


@dataclass
class _Bucket:
    tokens: float
    updated: float


class RateLimiter:
    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._buckets: dict[str, _Bucket] = {}
        self._lock = threading.Lock()

    def acquire(self, key: str, per_minute: float, burst: int) -> float:
        """Take one token for `key`. Returns 0 if allowed, else seconds until the next token."""
        rate = per_minute / 60.0
        now = self._clock()
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = self._buckets[key] = _Bucket(float(burst), now)
            bucket.tokens = min(float(burst), bucket.tokens + (now - bucket.updated) * rate)
            bucket.updated = now
            if bucket.tokens >= 1.0:
                bucket.tokens -= 1.0
                return 0.0
            return (1.0 - bucket.tokens) / rate

    @staticmethod
    def retry_after(wait_s: float) -> str:
        """Value for the Retry-After header: whole seconds, at least 1."""
        return str(max(1, math.ceil(wait_s)))
