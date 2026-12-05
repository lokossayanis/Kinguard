"""In-memory verdict cache, keyed by the URL's sha256 (the URL itself is never kept).

Saves quota: the same scam link usually arrives many times. Per-process for now; a
shared table can replace it behind the same two methods.
"""

from __future__ import annotations

import time
from collections import OrderedDict
from collections.abc import Callable

from app.reputation.models import UrlReputation, Verdict

# A listed URL stays listed for a while; an unknown one may get listed within the hour.
DEFAULT_TTL = {Verdict.MALICIOUS: 6 * 3600, Verdict.SUSPICIOUS: 3600, Verdict.UNKNOWN: 3600}


class VerdictCache:
    def __init__(
        self,
        *,
        max_entries: int = 10_000,
        ttl: dict[Verdict, float] | None = None,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_entries = max_entries
        self.ttl = ttl or DEFAULT_TTL
        self._monotonic = monotonic
        self._entries: OrderedDict[str, tuple[float, UrlReputation]] = OrderedDict()

    def get(self, url_hash: str) -> UrlReputation | None:
        entry = self._entries.get(url_hash)
        if entry is None:
            return None
        expires, value = entry
        if self._monotonic() >= expires:
            del self._entries[url_hash]
            return None
        self._entries.move_to_end(url_hash)
        return value

    def put(self, value: UrlReputation) -> None:
        expires = self._monotonic() + self.ttl[value.verdict]
        self._entries[value.url_hash] = (expires, value)
        self._entries.move_to_end(value.url_hash)
        while len(self._entries) > self.max_entries:
            self._entries.popitem(last=False)

    def __len__(self) -> int:
        return len(self._entries)
