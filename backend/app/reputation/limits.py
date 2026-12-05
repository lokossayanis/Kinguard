"""Quota guard for VirusTotal's public API: 4 requests per minute, 500 per day.

``take()`` never waits: items are analyzed in the background and a burst of links must
not queue up behind the limiter. A refused request just leaves the URL ``unknown``.
"""

from __future__ import annotations

import logging
import time
from collections import deque
from collections.abc import Callable
from datetime import UTC, date, datetime

logger = logging.getLogger("kinguard.reputation")


class QuotaGuard:
    def __init__(
        self,
        name: str,
        *,
        per_minute: int,
        per_day: int,
        monotonic: Callable[[], float] = time.monotonic,
        today: Callable[[], date] = lambda: datetime.now(UTC).date(),
    ) -> None:
        self.name = name
        self.per_minute = per_minute
        self.per_day = per_day
        self._monotonic = monotonic
        self._today = today
        self._window: deque[float] = deque()
        self._day = today()
        self.used_today = 0

    def take(self) -> str | None:
        """Reserve one request. Return None if allowed, else the reason it is refused."""
        now = self._monotonic()
        day = self._today()
        if day != self._day:
            self._day, self.used_today = day, 0
        while self._window and now - self._window[0] >= 60:
            self._window.popleft()
        if self.used_today >= self.per_day:
            return "daily_budget"
        if len(self._window) >= self.per_minute:
            return "rate_limited"
        self._window.append(now)
        self.used_today += 1
        logger.info(
            "%s quota: %d/%d this minute, %d/%d today",
            self.name,
            len(self._window),
            self.per_minute,
            self.used_today,
            self.per_day,
        )
        return None
