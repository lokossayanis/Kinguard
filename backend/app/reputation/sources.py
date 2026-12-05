"""Clients for the three reputation sources (#13).

Rules shared by all three:

- **Look up only, never submit.** None of these calls adds the URL to a public
  database (VirusTotal's ``POST /urls`` would: we never call it).
- **Keys travel in headers**, never in the query string, so they cannot leak through
  ``httpx`` request logs or proxies.
- **Never raise for a source problem**: timeouts, HTTP errors and malformed answers
  become ``SourceResult(error=...)`` with an ``unknown`` verdict, and the chain moves on.
- **Never log a URL**: only counts and hash prefixes.

Safe Browsing and the VirusTotal public API are licensed for non-commercial use only.
"""

from __future__ import annotations

import asyncio
import base64
import logging
from collections.abc import Sequence
from typing import Any, Protocol

import httpx

from app.reputation.limits import QuotaGuard
from app.reputation.models import SourceResult, Verdict

logger = logging.getLogger("kinguard.reputation")


class Source(Protocol):
    name: str
    # Last-resort sources only see URLs no earlier source had an opinion on.
    last_resort: bool

    async def lookup(self, urls: Sequence[str]) -> dict[str, SourceResult]: ...


def _error_for(exc: Exception) -> str:
    if isinstance(exc, httpx.TimeoutException):
        return "timeout"
    if isinstance(exc, httpx.HTTPStatusError):
        return f"http_{exc.response.status_code}"
    if isinstance(exc, httpx.TransportError):
        return "network"
    return "bad_response"


def _all_failed(name: str, urls: Sequence[str], error: str) -> dict[str, SourceResult]:
    logger.warning(
        "%s unavailable (%s) for %d url(s), continuing without it", name, error, len(urls)
    )
    return {u: SourceResult(name, Verdict.UNKNOWN, error=error) for u in urls}


# --- Google Safe Browsing, Lookup API v4 ------------------------------------------------

SAFE_BROWSING_URL = "https://safebrowsing.googleapis.com/v4/threatMatches:find"
SAFE_BROWSING_THREATS = {
    "SOCIAL_ENGINEERING": Verdict.MALICIOUS,  # phishing, the main case for us
    "MALWARE": Verdict.MALICIOUS,
    "UNWANTED_SOFTWARE": Verdict.SUSPICIOUS,
    "POTENTIALLY_HARMFUL_APPLICATION": Verdict.SUSPICIOUS,
}
SAFE_BROWSING_BATCH = 500  # API limit per request


class SafeBrowsing:
    name = "safe_browsing"
    last_resort = False

    def __init__(self, client: httpx.AsyncClient, api_key: str, client_version: str = "0.1.0"):
        self._client = client
        self._key = api_key
        self._version = client_version

    async def lookup(self, urls: Sequence[str]) -> dict[str, SourceResult]:
        results: dict[str, SourceResult] = {}
        for start in range(0, len(urls), SAFE_BROWSING_BATCH):
            results.update(await self._batch(urls[start : start + SAFE_BROWSING_BATCH]))
        return results

    async def _batch(self, urls: Sequence[str]) -> dict[str, SourceResult]:
        body = {
            "client": {"clientId": "kinguard", "clientVersion": self._version},
            "threatInfo": {
                "threatTypes": list(SAFE_BROWSING_THREATS),
                "platformTypes": ["ANY_PLATFORM"],
                "threatEntryTypes": ["URL"],
                "threatEntries": [{"url": u} for u in urls],
            },
        }
        try:
            response = await self._client.post(
                SAFE_BROWSING_URL, json=body, headers={"X-Goog-Api-Key": self._key}
            )
            response.raise_for_status()
            matches = response.json().get("matches", [])
            if not isinstance(matches, list):
                raise ValueError("matches is not a list")
        except (httpx.HTTPError, ValueError) as exc:
            return _all_failed(self.name, urls, _error_for(exc))

        results = {u: SourceResult(self.name, Verdict.UNKNOWN) for u in urls}
        for match in matches:
            url = (match.get("threat") or {}).get("url")
            threat = match.get("threatType")
            verdict = SAFE_BROWSING_THREATS.get(threat)
            if url not in results or verdict is None:
                continue
            if verdict.severity > results[url].verdict.severity:
                results[url] = SourceResult(self.name, verdict, detail=threat)
        return results


# --- abuse.ch URLhaus ---------------------------------------------------------------------

URLHAUS_URL = "https://urlhaus-api.abuse.ch/v1/url/"


class UrlHaus:
    """URLhaus lists URLs that distribute malware. A listed URL that is now offline may
    have been a compromised site since cleaned up: suspicious, not malicious."""

    name = "urlhaus"
    last_resort = False

    def __init__(self, client: httpx.AsyncClient, auth_key: str, concurrency: int = 4):
        self._client = client
        self._key = auth_key
        self._semaphore = asyncio.Semaphore(concurrency)

    async def lookup(self, urls: Sequence[str]) -> dict[str, SourceResult]:
        answers = await asyncio.gather(*(self._one(u) for u in urls))
        failed = [r for r in answers if r.error]
        if failed:
            logger.warning(
                "urlhaus failed for %d/%d url(s): %s", len(failed), len(urls), failed[0].error
            )
        return dict(zip(urls, answers, strict=True))

    async def _one(self, url: str) -> SourceResult:
        async with self._semaphore:
            try:
                response = await self._client.post(
                    URLHAUS_URL, data={"url": url}, headers={"Auth-Key": self._key}
                )
                response.raise_for_status()
                payload: dict[str, Any] = response.json()
            except (httpx.HTTPError, ValueError) as exc:
                return SourceResult(self.name, Verdict.UNKNOWN, error=_error_for(exc))
        status = payload.get("query_status")
        if status == "ok":
            online = payload.get("url_status") != "offline"
            verdict = Verdict.MALICIOUS if online else Verdict.SUSPICIOUS
            return SourceResult(self.name, verdict, detail=str(payload.get("threat") or "listed"))
        if status in ("no_results", "invalid_url"):
            return SourceResult(self.name, Verdict.UNKNOWN)
        return SourceResult(self.name, Verdict.UNKNOWN, error=f"status_{status}")


# --- VirusTotal API v3 (public API) ------------------------------------------------------

VIRUSTOTAL_URL = "https://www.virustotal.com/api/v3/urls/{id}"
# One engine alone flags many harmless sites: it takes two to call it malicious.
VT_MALICIOUS_ENGINES = 2


def virustotal_url_id(url: str) -> str:
    return base64.urlsafe_b64encode(url.encode()).decode().rstrip("=")


class VirusTotal:
    """Last resort: 4 requests/min and 500/day on the public API. Reads the existing
    report only (``GET /urls/{id}``); a URL VirusTotal never saw stays ``unknown``."""

    name = "virustotal"
    last_resort = True

    def __init__(self, client: httpx.AsyncClient, api_key: str, quota: QuotaGuard | None = None):
        self._client = client
        self._key = api_key
        self.quota = quota or QuotaGuard("virustotal", per_minute=4, per_day=500)

    async def lookup(self, urls: Sequence[str]) -> dict[str, SourceResult]:
        results: dict[str, SourceResult] = {}
        for url in urls:  # sequential on purpose: the quota is per minute
            refused = self.quota.take()
            if refused:
                results[url] = SourceResult(self.name, Verdict.UNKNOWN, error=refused)
                continue
            results[url] = await self._one(url)
        refused = [r.error for r in results.values() if r.error in ("rate_limited", "daily_budget")]
        if refused:
            logger.warning("virustotal skipped %d url(s): %s", len(refused), refused[0])
        return results

    async def _one(self, url: str) -> SourceResult:
        try:
            response = await self._client.get(
                VIRUSTOTAL_URL.format(id=virustotal_url_id(url)), headers={"x-apikey": self._key}
            )
            if response.status_code == 404:
                return SourceResult(self.name, Verdict.UNKNOWN)
            response.raise_for_status()
            stats = response.json()["data"]["attributes"]["last_analysis_stats"]
            malicious = int(stats.get("malicious", 0))
            suspicious = int(stats.get("suspicious", 0))
            total = sum(int(v) for v in stats.values())
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
            return SourceResult(self.name, Verdict.UNKNOWN, error=_error_for(exc))
        detail = f"{malicious}/{total} engines"
        if malicious >= VT_MALICIOUS_ENGINES:
            return SourceResult(self.name, Verdict.MALICIOUS, detail=detail)
        if malicious or suspicious:
            return SourceResult(self.name, Verdict.SUSPICIOUS, detail=detail)
        return SourceResult(self.name, Verdict.UNKNOWN, detail=detail)
