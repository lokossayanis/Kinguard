"""Hoax test suite (#72): the attacks and the honest cases of scripts/hoax_bench.py, on both
stores, and the details the benchmark does not show."""

from __future__ import annotations

import pytest

from scripts.hoax_bench import (
    ATTACKS,
    ETOILE_ROUGE,
    HOME_WIFI,
    HONEST,
    MOBILE,
    OTHER_MOBILE,
    Scenario,
    Town,
    grid,
    offset,
    run,
)
from tests.api.conftest import PG_URL, pg_store


@pytest.fixture(
    params=[
        "memory",
        pytest.param("postgres", marks=pytest.mark.skipif(not PG_URL, reason="no test database")),
    ]
)
def store(request):
    if request.param == "memory":
        yield None
        return
    s = pg_store()
    yield s
    s.close()


@pytest.mark.parametrize("scenario", [*ATTACKS, *HONEST], ids=lambda s: s.run.__name__)
def test_scenario(store, scenario: Scenario):
    assert run(scenario, store).confirmed == scenario.confirmed


# reports -----------------------------------------------------------------------------------
def test_confirmations_count_people_everywhere(store):
    town = Town(store)
    windows = [town.browser(HOME_WIFI) for _ in range(3)]
    out = [w.report() for w in windows][-1]
    assert (out["incident_state"], out["confirmations"]) == ("reported", 1)
    out = town.phone(MOBILE).report()
    assert (out["incident_state"], out["confirmations"]) == ("confirmed", 2)
    detail = town.confirm(out["incident_id"])
    assert (detail["confirmations"], detail["reports_count"]) == (2, 4)  # the map shows all


def test_the_address_of_a_sender_is_never_stored_and_its_hash_is_forgotten(store):
    from datetime import timedelta

    town = Town(store)
    out = town.browser(HOME_WIFI).report()
    (report,) = town.state.store.reports_of(out["incident_id"])
    assert report.network_key.startswith("net:") and HOME_WIFI not in repr(report)

    # A day later, the next report of anyone clears it.
    from dataclasses import replace

    from app.core.security import new_id

    later = report.received_at + timedelta(days=1, seconds=1)
    incident = town.state.store.get_incident(out["incident_id"])
    town.state.store.record_report(
        replace(report, id=new_id("rep"), reporter_key="web:x", received_at=later),
        replace(incident, id=new_id("inc")),
        town.state.fusion,
    )
    (report,) = town.state.store.reports_of(out["incident_id"])
    assert report.network_key is None


def test_two_web_witnesses_on_one_network_when_the_rule_is_off(store):
    town = Town(store, fusion_one_witness_per_network=False)
    town.browser(HOME_WIFI).report()
    assert town.browser(HOME_WIFI).report()["incident_state"] == "confirmed"


# limits on new incidents -------------------------------------------------------------------
def test_a_limited_sender_still_joins_an_incident_others_opened(store):
    town = Town(store)
    places = grid(5)
    town.browser(HOME_WIFI).report(places[4])
    phone = town.phone(MOBILE)
    assert all(phone.report(p) for p in places[:3])
    assert phone.report(places[3]) == {}  # a fourth incident: 429
    assert phone.report(places[4])["incident_state"] == "confirmed"


def test_a_refused_report_stores_nothing_and_can_be_retried(store):
    town = Town(store, incidents_per_10_min_reporter=1)
    phone = town.phone(MOBILE)
    here, there = grid(2)
    phone.report(here)
    assert phone.report(there) == {}
    assert len(town.incidents()) == 1
    town.browser(HOME_WIFI).report(there)  # someone else opens it
    assert phone.report(there)["incident_state"] == "confirmed"


def test_a_paired_phone_is_not_silenced_by_a_spammer_on_its_carrier_address(store):
    town = Town(store, reports_per_10_min_ip=2)
    phone = town.phone(MOBILE)
    for _ in range(2):
        assert town.browser(MOBILE).report()
    assert town.browser(MOBILE).report() == {}
    assert phone.report()


# dismissals --------------------------------------------------------------------------------
def hoax(town: Town, phone, place) -> None:
    town.dismiss(phone.report(place)["incident_id"])


def test_each_hoax_halves_the_weight_of_a_phone(store):
    town = Town(store, incidents_per_10_min_reporter=10)
    phone, places = town.phone(MOBILE), grid(4)
    for place, expected in zip(places, (0.5, 0.25, 0.125, 0.0625), strict=True):
        out = phone.report(place)
        assert town.state.store.get_incident(out["incident_id"]).confidence == expected
        town.dismiss(out["incident_id"])


def test_a_duplicate_costs_nothing(store):
    town = Town(store)
    phone = town.phone(MOBILE)
    here, there = grid(2)
    town.dismiss(phone.report(here)["incident_id"], reason="duplicate")
    phone.report(there)
    assert town.browser(HOME_WIFI).report(there)["incident_state"] == "confirmed"


def test_dismissing_twice_counts_once_and_a_spammer_is_not_struck_per_report(store):
    town = Town(store)
    phone = town.phone(MOBILE)
    here, there = grid(2)
    for _ in range(5):
        out = phone.report(here)
    town.dismiss(out["incident_id"])
    town.dismiss(out["incident_id"], reason="duplicate")  # already dismissed: no change
    out = phone.report(there)
    assert town.state.store.get_incident(out["incident_id"]).confidence == 0.25


def test_a_dismissal_never_touches_the_phone_of_another_driver_of_the_fleet(store):
    town = Town(store)
    liar = town.phone(MOBILE)
    colleague = town.phone(HOME_WIFI, account=liar.account)
    here, there = grid(2)
    hoax(town, liar, here)
    out = colleague.report(there)
    assert town.state.store.get_incident(out["incident_id"]).confidence == 0.5


def test_a_trusted_phone_stops_confirming_alone_after_two_hoaxes(store):
    town = Town(store, incidents_per_10_min_reporter=10)
    driver = town.phone(MOBILE, role="partner")
    places = grid(3)
    for place in places[:2]:
        assert driver.report(place)["incident_state"] == "confirmed"
        hoax(town, driver, place)
    assert driver.report(places[2])["incident_state"] == "reported"


def test_the_dispatcher_says_why(store):
    town = Town(store)
    out = town.phone(MOBILE).report()
    town.dismiss(out["incident_id"], reason="duplicate")
    incident = town.state.store.get_incident(out["incident_id"])
    assert (incident.state, incident.dismissed_as) == ("dismissed", "duplicate")


def test_an_unknown_reason_is_refused_and_no_body_means_hoax(store):
    town = Town(store)
    inc = town.phone(MOBILE).report()["incident_id"]
    headers = town.phone(OTHER_MOBILE, role="dispatcher").headers
    http = town.http(OTHER_MOBILE)
    r = http.post(f"/incidents/{inc}/dismiss", json={"reason": "boring"}, headers=headers)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "invalid_payload")
    assert http.post(f"/incidents/{inc}/dismiss", headers=headers).status_code == 200
    assert town.state.store.get_incident(inc).dismissed_as == "hoax"


# position ----------------------------------------------------------------------------------
def test_a_better_fix_of_the_same_witness_replaces_the_first(store):
    town = Town(store)
    phone = town.phone(MOBILE)
    phone.report(ETOILE_ROUGE, accuracy=200)
    phone.report(offset(ETOILE_ROUGE, north_m=100), accuracy=8)
    (incident,) = town.incidents()
    assert incident.lat == pytest.approx(offset(ETOILE_ROUGE, north_m=100)[0])
    assert incident.radius_m == pytest.approx(8)
