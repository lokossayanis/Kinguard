import asyncio
import logging
from datetime import date

import pytest

from app.entities import extract_entities
from app.reputation import ReputationConfig, Verdict, build_chain, queryable_urls, url_hash
from app.reputation.cache import VerdictCache
from app.reputation.chain import ReputationChain
from app.reputation.limits import QuotaGuard
from app.reputation.sources import SafeBrowsing, UrlHaus, VirusTotal
from tests.reputation.fakes import (
    MALWARE_DROP,
    OLD_DROP,
    PHISHING,
    UNKNOWN,
    VT_ONE_ENGINE,
    VT_ONLY,
    FakeApis,
)


class Clock:
    def __init__(self):
        self.now = 1000.0
        self.day = date(2026, 12, 5)

    def __call__(self):
        return self.now


def make(apis=None, clock=None, **kwargs):
    apis = apis or FakeApis()
    clock = clock or Clock()
    client = apis.client()
    quota = QuotaGuard(
        "virustotal", per_minute=4, per_day=500, monotonic=clock, today=lambda: clock.day
    )
    sources = [
        SafeBrowsing(client, "sb-key"),
        UrlHaus(client, "uh-key"),
        VirusTotal(client, "vt-key", quota),
    ]
    chain = ReputationChain(sources, cache=VerdictCache(monotonic=clock), **kwargs)
    return chain, apis, clock


def check(chain, urls):
    return asyncio.run(chain.check(urls))


def by_url(report, urls):
    return dict(zip(urls, report.urls, strict=True))


# --- verdicts ------------------------------------------------------------------------------


def test_known_test_phishing_url_is_flagged_by_safe_browsing():
    chain, apis, _ = make()
    report = check(chain, [PHISHING])
    assert report.verdict is Verdict.MALICIOUS
    assert report.verdicts == {"malicious"}
    (rep,) = report.urls
    assert rep.results[0].source == "safe_browsing"
    assert rep.results[0].detail == "SOCIAL_ENGINEERING"
    # Already malicious: the next sources are not asked, no quota spent.
    assert not apis.calls("urlhaus") and not apis.calls("virustotal")


def test_each_source_gets_its_say_and_the_worst_verdict_wins():
    chain, _, _ = make()
    urls = [PHISHING, MALWARE_DROP, OLD_DROP, VT_ONLY, VT_ONE_ENGINE]
    reps = by_url(check(chain, urls), urls)
    assert reps[PHISHING].verdict is Verdict.MALICIOUS
    assert reps[MALWARE_DROP].verdict is Verdict.MALICIOUS
    assert reps[OLD_DROP].verdict is Verdict.SUSPICIOUS  # listed but offline
    assert reps[VT_ONLY].verdict is Verdict.MALICIOUS
    assert reps[VT_ONE_ENGINE].verdict is Verdict.SUSPICIOUS  # one engine alone is not enough


def test_unknown_url_is_never_called_safe():
    chain, _, _ = make()
    report = check(chain, [UNKNOWN])
    assert report.verdict is Verdict.UNKNOWN
    assert report.verdicts == frozenset()  # nothing for the trajectory, not a "clean" fact
    assert {v.value for v in Verdict} == {"malicious", "suspicious", "unknown"}


def test_empty_input_makes_no_request():
    chain, apis, _ = make()
    report = check(chain, [])
    assert report.urls == () and report.verdict is Verdict.UNKNOWN
    assert not apis.requests


def test_safe_browsing_is_one_batched_request():
    chain, apis, _ = make()
    check(chain, [UNKNOWN, VT_ONLY, OLD_DROP, MALWARE_DROP])
    assert len(apis.calls("safebrowsing")) == 1


# --- degraded mode -------------------------------------------------------------------------


@pytest.mark.parametrize("service", ["safebrowsing", "urlhaus", "virustotal"])
def test_one_source_down_does_not_break_the_others(service):
    apis = FakeApis()
    apis.down.add(service)
    chain, _, _ = make(apis)
    urls = [PHISHING, MALWARE_DROP, VT_ONLY]
    reps = by_url(check(chain, urls), urls)
    expected = {
        "safebrowsing": {
            PHISHING: Verdict.UNKNOWN,
            MALWARE_DROP: Verdict.MALICIOUS,
            VT_ONLY: Verdict.MALICIOUS,
        },
        "urlhaus": {
            PHISHING: Verdict.MALICIOUS,
            MALWARE_DROP: Verdict.UNKNOWN,
            VT_ONLY: Verdict.MALICIOUS,
        },
        "virustotal": {
            PHISHING: Verdict.MALICIOUS,
            MALWARE_DROP: Verdict.MALICIOUS,
            VT_ONLY: Verdict.UNKNOWN,
        },
    }[service]
    assert {u: r.verdict for u, r in reps.items()} == expected


def test_all_sources_down_gives_unknown_and_marks_degraded():
    apis = FakeApis()
    apis.down |= {"safebrowsing", "urlhaus", "virustotal"}
    chain, _, _ = make(apis)
    report = check(chain, [PHISHING])
    assert report.verdict is Verdict.UNKNOWN
    assert report.degraded
    assert {r.error for r in report.urls[0].results} == {"timeout"}


def test_garbage_answers_are_errors_not_crashes():
    apis = FakeApis()
    apis.garbage |= {"safebrowsing", "urlhaus", "virustotal"}
    chain, _, _ = make(apis)
    report = check(chain, [PHISHING])
    assert report.verdict is Verdict.UNKNOWN
    assert all(r.error == "bad_response" for r in report.urls[0].results)


def test_wrong_key_is_an_http_error():
    apis = FakeApis()
    client = apis.client()
    chain = ReputationChain([SafeBrowsing(client, "wrong")])
    report = check(chain, [PHISHING])
    assert report.urls[0].results[0].error == "http_403"


def test_a_crashing_source_is_contained():
    class Broken:
        name = "broken"
        last_resort = False

        async def lookup(self, urls):
            raise RuntimeError("bug")

    chain = ReputationChain([Broken()])
    report = check(chain, [PHISHING])
    assert report.urls[0].results[0].error == "internal"


def test_a_hanging_source_is_cut_by_the_timeout():
    class Hangs:
        name = "hangs"
        last_resort = False

        async def lookup(self, urls):
            await asyncio.sleep(10)

    chain = ReputationChain([Hangs()], source_timeout=0.05)
    report = check(chain, [PHISHING])
    assert report.urls[0].results[0].error == "timeout"


# --- quota ---------------------------------------------------------------------------------


def test_virustotal_only_sees_urls_still_unknown():
    chain, apis, _ = make()
    check(chain, [PHISHING, MALWARE_DROP, OLD_DROP, VT_ONLY])
    vt_ids = [r.url.path.rsplit("/", 1)[-1] for r in apis.calls("virustotal")]
    assert len(vt_ids) == 1  # PHISHING, MALWARE_DROP and OLD_DROP were already rated


def test_one_message_full_of_links_cannot_burn_the_virustotal_quota():
    chain, apis, _ = make()
    urls = [f"https://link{i}.com/" for i in range(15)]
    report = check(chain, urls)
    assert len(apis.calls("virustotal")) == 2
    over = [r for u in report.urls for r in u.results if r.error == "over_cap"]
    assert len(over) == 13


def test_virustotal_respects_four_per_minute_and_resets():
    chain, apis, clock = make()
    for i in range(3):
        check(chain, [f"https://a{i}.com/", f"https://b{i}.com/"])
    assert len(apis.calls("virustotal")) == 4
    clock.now += 61
    check(chain, ["https://later.com/"])
    assert len(apis.calls("virustotal")) == 5


def test_virustotal_daily_budget():
    clock = Clock()
    quota = QuotaGuard(
        "virustotal", per_minute=1000, per_day=3, monotonic=clock, today=lambda: clock.day
    )
    assert [quota.take() for _ in range(4)] == [None, None, None, "daily_budget"]
    clock.day = date(2026, 12, 6)
    assert quota.take() is None


def test_quota_counters_are_logged(caplog):
    caplog.set_level(logging.INFO, logger="kinguard.reputation")
    chain, _, _ = make()
    check(chain, [VT_ONLY])
    assert "virustotal quota: 1/4 this minute, 1/500 today" in caplog.text


def test_too_many_urls_are_capped_and_counted():
    chain, apis, _ = make(max_urls=3)
    report = check(chain, [f"https://x{i}.com/" for i in range(5)])
    assert len(report.urls) == 3 and report.skipped == 2


# --- cache ---------------------------------------------------------------------------------


def test_cache_saves_requests_until_the_ttl_expires():
    chain, apis, clock = make()
    check(chain, [MALWARE_DROP])
    n = len(apis.requests)
    again = check(chain, [MALWARE_DROP])
    assert again.urls[0].cached and again.verdict is Verdict.MALICIOUS
    assert len(apis.requests) == n
    clock.now += 6 * 3600 + 1
    check(chain, [MALWARE_DROP])
    assert len(apis.requests) > n


def test_degraded_unknown_results_are_not_cached():
    apis = FakeApis()
    apis.down.add("safebrowsing")
    chain, _, _ = make(apis)
    check(chain, [PHISHING])
    apis.down.clear()
    assert check(chain, [PHISHING]).verdict is Verdict.MALICIOUS


def test_cache_keeps_hashes_not_urls():
    chain, _, _ = make()
    check(chain, [PHISHING])
    keys = list(chain.cache._entries)
    assert keys == [url_hash(PHISHING)]
    assert PHISHING not in repr(chain.cache._entries)


def test_cache_is_bounded():
    cache = VerdictCache(max_entries=2)
    chain = ReputationChain([], cache=cache)
    check(chain, ["https://a.com/", "https://b.com/", "https://c.com/"])
    assert len(cache) == 2


# --- privacy -------------------------------------------------------------------------------


def test_keys_go_in_headers_and_urls_never_reach_the_logs(caplog):
    caplog.set_level(logging.DEBUG)
    chain, apis, _ = make()
    check(chain, [PHISHING, MALWARE_DROP, VT_ONLY])
    for request in apis.requests:
        assert "key" not in str(request.url).lower()
    for url in (PHISHING, MALWARE_DROP, VT_ONLY):
        assert url not in caplog.text


def test_virustotal_is_only_read_never_submitted():
    chain, apis, _ = make()
    check(chain, [UNKNOWN, VT_ONLY])
    assert {r.method for r in apis.calls("virustotal")} == {"GET"}


def test_queryable_urls_skips_test_domains_private_hosts_and_invites():
    text = (
        "Lien : https://bonus-momo.xyz/claim?utm_source=wa et aussi gains.test/x, "
        "http://192.168.1.10:8000/admin, wa.me/22961000000, HXXPS://bonus-momo[.]xyz/claim"
    )
    entities = extract_entities(text, channel="sms").entities
    assert queryable_urls(entities) == ["https://bonus-momo.xyz/claim"]


# --- configuration -------------------------------------------------------------------------


def test_config_from_env_and_missing_keys_disable_sources():
    config = ReputationConfig.from_env(
        {
            "KINGUARD_SAFE_BROWSING_API_KEY": "sb",
            "KINGUARD_URLHAUS_AUTH_KEY": "  ",
            "KINGUARD_VIRUSTOTAL_API_KEY": "",
        }
    )
    assert config == ReputationConfig(safe_browsing_key="sb")
    chain = build_chain(config, client=FakeApis().client())
    assert [s.name for s in chain.sources] == ["safe_browsing"]


def test_no_keys_means_no_sources_and_unknown():
    chain = build_chain(ReputationConfig())
    try:
        assert chain.sources == ()
        assert check(chain, [PHISHING]).verdict is Verdict.UNKNOWN
    finally:
        asyncio.run(chain.aclose())
