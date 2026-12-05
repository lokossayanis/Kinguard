"""Reputation result types (#13). The vocabulary never contains "safe": a URL no source
knows about is ``unknown``, not clean."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum


class Verdict(StrEnum):
    UNKNOWN = "unknown"
    SUSPICIOUS = "suspicious"
    MALICIOUS = "malicious"

    @property
    def severity(self) -> int:
        return _SEVERITY[self]


_SEVERITY = {Verdict.UNKNOWN: 0, Verdict.SUSPICIOUS: 1, Verdict.MALICIOUS: 2}


def worst(verdicts: Iterable[Verdict]) -> Verdict:
    return max(verdicts, key=lambda v: v.severity, default=Verdict.UNKNOWN)


@dataclass(frozen=True, slots=True)
class SourceResult:
    """What one source said about one URL.

    ``detail`` is a short machine label from the source (``SOCIAL_ENGINEERING``,
    ``malware_download``, ``3/94 engines``). ``error`` is set when the source could not
    answer (``timeout``, ``http_503``, ``rate_limited``, ``daily_budget``...): the verdict
    is then ``unknown`` and the result is not cached.
    """

    source: str
    verdict: Verdict
    detail: str | None = None
    error: str | None = None


@dataclass(frozen=True, slots=True)
class UrlReputation:
    url_hash: str  # sha256 of the queried URL: what logs and the cache use, never the URL
    verdict: Verdict
    results: tuple[SourceResult, ...] = ()
    cached: bool = False

    @property
    def degraded(self) -> bool:
        return any(r.error for r in self.results)


@dataclass(frozen=True, slots=True)
class ReputationReport:
    urls: tuple[UrlReputation, ...] = ()
    skipped: int = 0  # URLs never sent out: reserved TLDs, private hosts, over the cap

    @property
    def verdict(self) -> Verdict:
        return worst(u.verdict for u in self.urls)

    @property
    def verdicts(self) -> frozenset[str]:
        """What the trajectory code reads (``Evidence.url_verdicts``): only real signals."""
        return frozenset(str(u.verdict) for u in self.urls if u.verdict is not Verdict.UNKNOWN)

    @property
    def degraded(self) -> bool:
        return any(u.degraded for u in self.urls)
