"""The reputation chain (#13): Safe Browsing → URLhaus → VirusTotal.

For each URL of an item:

1. the cache answers if it can (keyed by the URL's sha256);
2. every regular source is asked about the URLs not yet ``malicious``;
3. the last-resort source (VirusTotal) only sees URLs still ``unknown``, at most
   ``last_resort_per_check`` of them, so one message full of links cannot burn the
   daily quota;
4. the verdict is the worst one any source gave. A source that fails is skipped
   (degraded mode); the result is then not cached unless it is already ``malicious``.

The chain is message-agnostic: it never sees the text, only URLs, and never decides the
alert. The trajectory (#12) and verdict fusion (#20) do that with ``report.verdicts``.
"""

from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import logging
import os
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

import httpx

from app.entities.models import Entity, EntityKind, Tag
from app.entities.urls import RESERVED_TLDS
from app.reputation.cache import VerdictCache
from app.reputation.models import ReputationReport, SourceResult, UrlReputation, Verdict, worst
from app.reputation.sources import SafeBrowsing, Source, UrlHaus, VirusTotal

logger = logging.getLogger("kinguard.reputation")

MAX_URLS_PER_CHECK = 20
LAST_RESORT_PER_CHECK = 2
HTTP_TIMEOUT = httpx.Timeout(4.0, connect=3.0)
SOURCE_TIMEOUT = 12.0  # whole-source budget, on top of the per-request timeout


def url_hash(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()


def _host_is_private(host: str) -> bool:
    try:
        ip = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False
    return not ip.is_global


def queryable_urls(entities: Iterable[Entity]) -> list[str]:
    """The URLs worth sending to the sources, as ``scheme://canonical``, deduplicated.

    Never sent out: reserved TLDs (our test scenarios), private or local IPs, and
    ``wa.me`` / ``t.me`` invites (they carry a phone number and no source rates them).
    """
    urls: list[str] = []
    for entity in entities:
        if entity.kind != EntityKind.URL or Tag.MESSAGING_INVITE in entity.tags:
            continue
        host = entity.details.get("host") or entity.value.split("/", 1)[0].rsplit(":", 1)[0]
        if host.rsplit(".", 1)[-1] in RESERVED_TLDS or _host_is_private(host):
            continue
        url = f"{entity.details.get('scheme', 'http')}://{entity.value}"
        if url not in urls:
            urls.append(url)
    return urls


class ReputationChain:
    def __init__(
        self,
        sources: Sequence[Source],
        *,
        cache: VerdictCache | None = None,
        max_urls: int = MAX_URLS_PER_CHECK,
        last_resort_per_check: int = LAST_RESORT_PER_CHECK,
        source_timeout: float = SOURCE_TIMEOUT,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.sources = tuple(sources)
        self.cache = cache if cache is not None else VerdictCache()
        self.max_urls = max_urls
        self.last_resort_per_check = last_resort_per_check
        self.source_timeout = source_timeout
        self._client = client  # owned: closed by ``aclose``

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()

    async def check_entities(self, entities: Iterable[Entity]) -> ReputationReport:
        return await self.check(queryable_urls(entities))

    async def check(self, urls: Sequence[str]) -> ReputationReport:
        unique = list(dict.fromkeys(urls))
        kept, skipped = unique[: self.max_urls], max(0, len(unique) - self.max_urls)
        if skipped:
            logger.warning("reputation: %d url(s) over the per-item cap, not checked", skipped)

        done: dict[str, UrlReputation] = {}
        pending: list[str] = []
        for url in kept:
            hit = self.cache.get(url_hash(url))
            if hit is not None:
                done[url] = replace(hit, cached=True)
            else:
                pending.append(url)

        results: dict[str, list[SourceResult]] = {u: [] for u in pending}
        for source in self.sources:
            if source.last_resort:
                candidates = [u for u in pending if _verdict(results[u]) is Verdict.UNKNOWN]
                todo = candidates[: self.last_resort_per_check]
                for url in candidates[self.last_resort_per_check :]:
                    results[url].append(
                        SourceResult(source.name, Verdict.UNKNOWN, error="over_cap")
                    )
            else:
                todo = [u for u in pending if _verdict(results[u]) is not Verdict.MALICIOUS]
            if not todo:
                continue
            answers = await self._ask(source, todo)
            for url in todo:
                results[url].append(
                    answers.get(url) or SourceResult(source.name, Verdict.UNKNOWN, error="missing")
                )

        for url in pending:
            rep = UrlReputation(url_hash(url), _verdict(results[url]), tuple(results[url]))
            if not rep.degraded or rep.verdict is Verdict.MALICIOUS:
                self.cache.put(rep)
            if rep.verdict is not Verdict.UNKNOWN:
                logger.info(
                    "reputation: url %s… is %s (%s)",
                    rep.url_hash[:12],
                    rep.verdict,
                    ", ".join(f"{r.source}:{r.detail}" for r in rep.results if r.detail),
                )
            done[url] = rep
        return ReputationReport(tuple(done[u] for u in kept), skipped)

    async def _ask(self, source: Source, urls: list[str]) -> Mapping[str, SourceResult]:
        try:
            return await asyncio.wait_for(source.lookup(urls), self.source_timeout)
        except Exception as exc:  # one broken source must never break ingestion
            error = "timeout" if isinstance(exc, TimeoutError) else "internal"
            logger.warning("%s failed (%s), continuing without it", source.name, error)
            return {u: SourceResult(source.name, Verdict.UNKNOWN, error=error) for u in urls}


def _verdict(results: Iterable[SourceResult]) -> Verdict:
    return worst(r.verdict for r in results)


# --- configuration ------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ReputationConfig:
    """API keys, from environment variables only. A missing key disables that source."""

    safe_browsing_key: str | None = None
    urlhaus_key: str | None = None
    virustotal_key: str | None = None

    @classmethod
    def from_env(cls, environ: Mapping[str, str] = os.environ) -> ReputationConfig:
        def get(name: str) -> str | None:
            return environ.get(name, "").strip() or None

        return cls(
            safe_browsing_key=get("KINGUARD_SAFE_BROWSING_API_KEY"),
            urlhaus_key=get("KINGUARD_URLHAUS_AUTH_KEY"),
            virustotal_key=get("KINGUARD_VIRUSTOTAL_API_KEY"),
        )


def build_chain(
    config: ReputationConfig, client: httpx.AsyncClient | None = None
) -> ReputationChain:
    """The production chain, in order. Call ``aclose()`` at shutdown."""
    owned = client is None
    client = client or httpx.AsyncClient(timeout=HTTP_TIMEOUT, follow_redirects=False)
    sources: list[Source] = []
    if config.safe_browsing_key:
        sources.append(SafeBrowsing(client, config.safe_browsing_key))
    if config.urlhaus_key:
        sources.append(UrlHaus(client, config.urlhaus_key))
    if config.virustotal_key:
        sources.append(VirusTotal(client, config.virustotal_key))
    enabled = [s.name for s in sources] or ["none"]
    logger.info("reputation sources enabled: %s", ", ".join(enabled))
    return ReputationChain(sources, client=client if owned else None)
