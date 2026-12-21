"""Sliding-window rate limiter.

Process-local: counters are wrong with several replicas. Fine for the hackathon (one
instance on Deployxa); move to Postgres or Redis before scaling out.
"""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from collections.abc import Callable


class SlidingWindow:
    def __init__(self, limit: int, window_s: float, clock: Callable[[], float] = time.monotonic):
        self.limit = limit
        self.window_s = window_s
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._next_sweep = 0.0
        self._lock = threading.Lock()

    def _sweep(self, now: float) -> None:
        """Once per window, forget the keys that went quiet: callers choose some of them
        (a browser id), so they must not pile up in memory."""
        if now < self._next_sweep:
            return
        self._hits = {k: h for k, h in self._hits.items() if h and h[-1] > now - self.window_s}
        self._next_sweep = now + self.window_s

    def _prune(self, key: str, now: float) -> deque[float]:
        self._sweep(now)
        hits = self._hits.setdefault(key, deque())
        while hits and hits[0] <= now - self.window_s:
            hits.popleft()
        return hits

    def retry_after(self, key: str) -> int | None:
        """Seconds to wait if ``key`` is over the limit, else None. Does not count a hit."""
        with self._lock:
            now = self._clock()
            hits = self._prune(key, now)
            if len(hits) < self.limit:
                return None
            return max(1, math.ceil(hits[0] + self.window_s - now))

    def hit(self, key: str) -> None:
        with self._lock:
            now = self._clock()
            self._prune(key, now).append(now)

    def take(self, key: str) -> int | None:
        """Count a hit if allowed; otherwise return the seconds to wait."""
        with self._lock:
            now = self._clock()
            hits = self._prune(key, now)
            if len(hits) >= self.limit:
                return max(1, math.ceil(hits[0] + self.window_s - now))
            hits.append(now)
            return None
