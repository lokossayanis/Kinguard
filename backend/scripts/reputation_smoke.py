"""Check the reputation chain against the real APIs with Google's public test URL.

Needs at least one of KINGUARD_SAFE_BROWSING_API_KEY, KINGUARD_URLHAUS_AUTH_KEY,
KINGUARD_VIRUSTOTAL_API_KEY. Costs at most 2 VirusTotal requests.
Usage, from backend/:  uv run python -m scripts.reputation_smoke
"""

from __future__ import annotations

import asyncio
import logging

from app.reputation import ReputationConfig, build_chain

URLS = [
    # Google's official test page: always listed as phishing by Safe Browsing.
    "http://testsafebrowsing.appspot.com/s/phishing.html",
    # Should come back unknown: never "safe".
    "https://www.wikipedia.org/",
]


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    chain = build_chain(ReputationConfig.from_env())
    try:
        report = await chain.check(URLS)
    finally:
        await chain.aclose()
    for url, rep in zip(URLS, report.urls, strict=True):
        sources = ", ".join(
            f"{r.source}={r.verdict}"
            + (f"({r.detail})" if r.detail else "")
            + (f"[{r.error}]" if r.error else "")
            for r in rep.results
        )
        print(f"{rep.verdict:10} {url}\n           {sources or 'no source enabled'}")
    ok = report.urls[0].verdict == "malicious"
    print(
        "\nOK: the test phishing URL is flagged"
        if ok
        else "\nFAIL: the test phishing URL was not flagged"
    )


if __name__ == "__main__":
    asyncio.run(main())
