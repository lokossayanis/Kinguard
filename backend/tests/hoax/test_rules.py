"""Witness grouping, strikes over time, limiter memory and the client address, as units."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

import pytest

from app.core.ratelimit import SlidingWindow
from app.incidents.fusion import FusionParams, weight_of
from app.incidents.states import Dismiss
from app.incidents.witnesses import count, independent, network_of, witness_of
from scripts.hoax_bench import ADMIN, HOME_WIFI, MOBILE, Town
from tests.incidents.test_fusion import ETOILE_ROUGE, T0, City


@dataclass(frozen=True)
class R:
    witness: str
    network_key: str | None = None


# who is who --------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("reports", "people"),
    [
        ([], 0),
        ([R("web:a"), R("web:b")], 2),  # unknown networks: the old rule
        ([R("web:a", "n1"), R("web:b", "n1")], 1),
        ([R("web:a", "n1"), R("web:b", "n2")], 2),
        ([R("usr:1", "n1"), R("usr:2", "n1")], 2),  # two accounts on one Wi-Fi
        ([R("usr:1", "n1"), R("web:a", "n1")], 1),
        ([R("web:a", "n1"), R("usr:1", "n1")], 1),  # in any order
        ([R("usr:1", "n1"), R("usr:1", "n2"), R("web:a", "n2")], 1),
        ([R("sms:1"), R("web:a", "n1"), R("usr:1", "n2")], 3),
        # A browser seen on two networks does not join two other people.
        ([R("web:x", "n1"), R("web:x", "n2"), R("web:a", "n1"), R("web:b", "n2")], 2),
    ],
)
def test_people_behind_the_reports(reports, people):
    assert count(reports) == people
    assert sum(len(g) for g in independent(reports)) == len(reports)  # none is lost


def test_the_account_stands_for_an_ordinary_phone_only():
    assert witness_of("dev:1", "usr_1", vouched=False) == "usr:usr_1"
    assert witness_of("dev:1", "usr_1", vouched=True) == "dev:1"  # a fleet shares an account
    assert witness_of("web:a", None, vouched=False) == "web:a"


def test_networks():
    key = b"k"
    assert network_of(key, HOME_WIFI) == network_of(key, f"::ffff:{HOME_WIFI}")
    assert network_of(key, HOME_WIFI) != network_of(key, MOBILE)
    assert network_of(b"other", HOME_WIFI) != network_of(key, HOME_WIFI)
    # One subscriber owns the whole /64.
    a, b, c = "2c0f:f0f8:1:2::1", "2c0f:f0f8:1:2:aaaa::9", "2c0f:f0f8:1:3::1"
    assert network_of(key, a) == network_of(key, b) != network_of(key, c)
    for unknown in ("127.0.0.1", "10.0.0.7", "192.168.1.4", "100.64.0.1", "testclient", ""):
        assert network_of(key, unknown) is None


# strikes -----------------------------------------------------------------------------------
def test_weights_with_strikes():
    p = FusionParams()
    assert weight_of(None, None, None, p, 1) == (0.5, False)
    assert weight_of("dev_1", "public", 0.8, p, 2) == (pytest.approx(0.2), False)
    assert weight_of("dev_1", "partner", 1.0, p, 1) == (0.5, True)
    assert weight_of("dev_1", "partner", 1.0, p, 2) == (0.25, False)


@pytest.mark.parametrize(("days", "confidence"), [(29, 0.25), (31, 0.5)])
def test_a_hoax_is_forgiven_after_thirty_days(days, confidence):
    city = City()
    phone = city.phone()
    out = city.report(ETOILE_ROUGE, device=phone)
    city.store.apply(out.incident.id, Dismiss("hoax"), T0, None)
    out = city.report(ETOILE_ROUGE, minutes=timedelta(days=days).total_seconds() / 60, device=phone)
    assert out.incident.confidence == confidence


# limiter -----------------------------------------------------------------------------------
def test_the_limiter_forgets_quiet_keys():
    clock = [0.0]
    limiter = SlidingWindow(2, 600, clock=lambda: clock[0])
    for i in range(1_000):
        limiter.take(f"browser-{i}")
    clock[0] = 599
    limiter.take("busy")
    clock[0] = 601
    limiter.take("busy")
    assert set(limiter._hits) == {"busy"}
    assert limiter.take("busy") is not None  # the recent hit was kept


# client address ----------------------------------------------------------------------------
def seen(town: Town, forged: str | None) -> dict:
    r = town.http(HOME_WIFI, forwarded=forged).get(
        "/admin/client-address", headers={"X-Admin-Token": ADMIN}
    )
    assert r.status_code == 200, r.text
    return r.json()


def test_without_proxy_hops_a_client_can_write_its_own_address():
    # Why KINGUARD_PROXY_HOPS exists: uvicorn keeps the first entry of the header.
    assert seen(Town(), "8.8.8.8")["client_ip"] == "8.8.8.8"


def test_with_proxy_hops_the_forged_part_is_ignored():
    town = Town(proxy_hops=1)
    for forged in (None, "8.8.8.8", "8.8.8.8, 1.1.1.1"):
        assert seen(town, forged)["client_ip"] == HOME_WIFI


def test_the_client_address_route_is_for_the_team():
    assert Town().http(HOME_WIFI).get("/admin/client-address").status_code == 401
