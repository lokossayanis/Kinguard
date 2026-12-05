"""Fake Safe Browsing, URLhaus and VirusTotal servers behind ``httpx.MockTransport``."""

from __future__ import annotations

import json
from urllib.parse import parse_qs

import httpx

from app.reputation.sources import virustotal_url_id

PHISHING = "http://testsafebrowsing.appspot.com/s/phishing.html"
MALWARE_DROP = "http://free-apk-mirror.top/bins/payload.apk"
OLD_DROP = "http://cleaned-up-blog.com/wp-content/x.exe"
VT_ONLY = "https://bonus-momo-gift.xyz/claim"
VT_ONE_ENGINE = "https://small-shop.com/promo"
UNKNOWN = "https://example-unknown-site.com/"


class FakeApis:
    """Records every request; each service can be switched to "down" or "slow"."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.down: set[str] = set()
        self.garbage: set[str] = set()

    def calls(self, host_part: str) -> list[httpx.Request]:
        return [r for r in self.requests if host_part in r.url.host]

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        host = request.url.host
        if any(name in host for name in self.down):
            raise httpx.ConnectTimeout("down", request=request)
        if any(name in host for name in self.garbage):
            return httpx.Response(200, text="<html>maintenance</html>")
        if "safebrowsing" in host:
            return self._safe_browsing(request)
        if "urlhaus" in host:
            return self._urlhaus(request)
        if "virustotal" in host:
            return self._virustotal(request)
        return httpx.Response(404)

    def _safe_browsing(self, request: httpx.Request) -> httpx.Response:
        if request.headers.get("X-Goog-Api-Key") != "sb-key":
            return httpx.Response(403)
        entries = json.loads(request.content)["threatInfo"]["threatEntries"]
        matches = [
            {"threatType": "SOCIAL_ENGINEERING", "threat": {"url": e["url"]}}
            for e in entries
            if e["url"] == PHISHING
        ]
        return httpx.Response(200, json={"matches": matches} if matches else {})

    def _urlhaus(self, request: httpx.Request) -> httpx.Response:
        if request.headers.get("Auth-Key") != "uh-key":
            return httpx.Response(401)
        url = parse_qs(request.content.decode())["url"][0]
        if url == MALWARE_DROP:
            body = {"query_status": "ok", "url_status": "online", "threat": "malware_download"}
        elif url == OLD_DROP:
            body = {"query_status": "ok", "url_status": "offline", "threat": "malware_download"}
        else:
            body = {"query_status": "no_results"}
        return httpx.Response(200, json=body)

    def _virustotal(self, request: httpx.Request) -> httpx.Response:
        if request.headers.get("x-apikey") != "vt-key":
            return httpx.Response(401)
        stats = {
            virustotal_url_id(VT_ONLY): {
                "malicious": 7,
                "suspicious": 1,
                "harmless": 60,
                "undetected": 26,
            },
            virustotal_url_id(VT_ONE_ENGINE): {
                "malicious": 1,
                "suspicious": 0,
                "harmless": 70,
                "undetected": 23,
            },
            virustotal_url_id(UNKNOWN): {
                "malicious": 0,
                "suspicious": 0,
                "harmless": 70,
                "undetected": 24,
            },
        }.get(request.url.path.rsplit("/", 1)[-1])
        if stats is None:
            return httpx.Response(404, json={"error": {"code": "NotFoundError"}})
        return httpx.Response(200, json={"data": {"attributes": {"last_analysis_stats": stats}}})

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self.handler))
