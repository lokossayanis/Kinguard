"""Webhook ids already handled: SMSGate retries a call until it gets a 2xx (#76)."""

from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import dataclass, field

MAX_SEEN_EVENTS = 10_000


@dataclass
class SeenEvents:
    """Webhook ids already handled: the gateway retries until it gets a 2xx."""

    _seen: OrderedDict[str, None] = field(default_factory=OrderedDict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def first_time(self, event_id: str) -> bool:
        with self._lock:
            if event_id in self._seen:
                return False
            self._seen[event_id] = None
            if len(self._seen) > MAX_SEEN_EVENTS:
                self._seen.popitem(last=False)
            return True
