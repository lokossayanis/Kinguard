"""Incident fusion (#63) on synthetic Cotonou scenarios.

Scenarios run through ``MemoryStore.record_report``, which calls the same ``fuse`` as
Postgres (tests/api/test_postgres.py covers the concurrent case there).
"""

from __future__ import annotations

import math
import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from app.core.security import new_id
from app.incidents.fusion import (
    FusionParams,
    Sighting,
    compatible,
    confidence,
    distance_m,
    weight_of,
)
from app.store import Device, Incident, Position, Report
from app.store.memory import MemoryStore

T0 = datetime(2026, 12, 12, 18, 4, tzinfo=UTC)

# Synthetic places, approximate coordinates.
ETOILE_ROUGE = (6.3654, 2.4183)  # Carrefour Étoile Rouge
DANTOKPA = (6.3731, 2.4317)  # Dantokpa market, about 1.7 km away
HAIE_VIVE = (6.3540, 2.3910)


def offset(place: tuple[float, float], north_m: float = 0, east_m: float = 0):
    lat, lon = place
    return (
        lat + north_m / 111_320,
        lon + east_m / (111_320 * math.cos(math.radians(lat))),
    )


class City:
    """A memory store and a clock, to replay a scenario report by report."""

    def __init__(self, params: FusionParams | None = None) -> None:
        self.store = MemoryStore()
        self.params = params or FusionParams()

    def phone(self, role="public", reputation=1.0) -> str:
        device = Device(
            id=new_id("dev"), user_id="usr_x", token_hash=new_id("h"), model="TECNO",
            os_version=34, app_version="0.1.0", locale="fr-BJ", created_at=T0, role=role,
            reputation=reputation,
        )  # fmt: skip
        self.store.add_device(device)
        return device.id

    def report(
        self,
        place,
        *,
        minutes: float = 0,
        sender: str | None = None,
        device: str | None = None,
        accuracy: float = 15,
        kind="road_crash",
    ):
        at = T0 + timedelta(minutes=minutes)
        lat, lon = place
        key = f"dev:{device}" if device else f"web:{sender or uuid.uuid4().hex}"
        report = Report(
            id=new_id("rep"), reporter_key=key, client_report_id=str(uuid.uuid4()), type=kind,
            role="witness", position=Position(lat, lon, accuracy, "gps", at), received_at=at,
            device_id=device,
        )  # fmt: skip
        fresh = Incident(new_id("inc"), kind, "reported", lat, lon, accuracy, 0.0, at, at)
        return self.store.record_report(report, fresh, self.params)

    def states(self, incident_id: str) -> list[str]:
        return [s for s, _, _ in self.store.events_of(incident_id)]


# the issue's rules -------------------------------------------------------------------------
def test_two_witnesses_of_one_crash_confirm_one_incident():
    city = City()
    a = city.report(ETOILE_ROUGE, sender="awa")
    b = city.report(offset(ETOILE_ROUGE, north_m=60), minutes=3, sender="koffi")
    assert a.incident.id == b.incident.id
    assert (a.incident.state, a.confirmations) == ("reported", 1)
    assert (b.incident.state, b.confirmations) == ("confirmed", 2)
    assert b.incident.confidence == 1.0
    assert city.states(b.incident.id) == ["reported", "confirmed"]


def test_the_same_sender_never_counts_twice():
    city = City()
    phone = city.phone()
    outs = [city.report(ETOILE_ROUGE, minutes=m, device=phone) for m in (0, 1, 2, 5)]
    assert len({o.incident.id for o in outs}) == 1
    last = outs[-1]
    assert (last.incident.state, last.confirmations) == ("reported", 1)
    assert last.incident.confidence == 0.5


def test_far_apart_reports_are_two_incidents():
    city = City()
    a = city.report(ETOILE_ROUGE, sender="awa")
    b = city.report(DANTOKPA, minutes=1, sender="koffi")
    assert a.incident.id != b.incident.id
    assert b.incident.state == "reported"


@pytest.mark.parametrize(("accuracy", "joins"), [(10, False), (80, True)])
def test_the_radius_is_widened_by_the_reports_accuracy(accuracy, joins):
    city = City()
    a = city.report(ETOILE_ROUGE, sender="awa", accuracy=10)
    # 200 m away: beyond 150 m + 10 m, within 150 m + 80 m.
    b = city.report(offset(ETOILE_ROUGE, east_m=200), sender="koffi", accuracy=accuracy)
    assert (a.incident.id == b.incident.id) is joins


def test_a_very_imprecise_fix_widens_only_up_to_the_cap():
    city = City()
    a = city.report(ETOILE_ROUGE, sender="awa")
    # A 5 km "network" fix 1.7 km away: 150 + min(5000, 350) = 500 m < 1.7 km.
    b = city.report(DANTOKPA, sender="koffi", accuracy=5_000)
    assert a.incident.id != b.incident.id


def test_a_report_after_the_window_opens_a_new_incident():
    city = City()
    a = city.report(ETOILE_ROUGE, sender="awa")
    b = city.report(ETOILE_ROUGE, minutes=16, sender="koffi")
    assert a.incident.id != b.incident.id


def test_the_window_runs_from_the_last_report():
    city = City()
    outs = [city.report(ETOILE_ROUGE, minutes=m, sender=f"w{m}") for m in (0, 10, 20, 30)]
    assert len({o.incident.id for o in outs}) == 1
    assert outs[-1].confirmations == 4


def test_a_trusted_responder_confirms_alone():
    city = City()
    driver = city.phone(role="partner")
    out = city.report(HAIE_VIVE, device=driver)
    assert out.incident.state == "confirmed"
    assert city.states(out.incident.id) == ["reported", "confirmed"]
    events = city.store.events_of(out.incident.id)
    assert events[1][2] == driver  # who confirmed is logged


def test_a_low_reputation_phone_needs_more_witnesses():
    city = City()
    hoaxer = city.phone(reputation=0.2)
    a = city.report(ETOILE_ROUGE, device=hoaxer)
    b = city.report(ETOILE_ROUGE, minutes=1, sender="awa")
    assert (b.incident.state, b.confirmations) == ("reported", 2)
    assert b.incident.confidence == pytest.approx(0.6)
    c = city.report(ETOILE_ROUGE, minutes=2, sender="koffi")
    assert a.incident.id == c.incident.id
    assert c.incident.state == "confirmed"


def test_web_witnesses_can_be_weighted_down():
    city = City(FusionParams(web_weight=0.5))
    a = city.report(ETOILE_ROUGE, sender="awa")
    b = city.report(ETOILE_ROUGE, sender="koffi")
    assert (b.incident.state, b.confirmations) == ("reported", 2)
    phone = city.phone()
    c = city.report(ETOILE_ROUGE, device=phone)
    assert a.incident.id == c.incident.id
    assert c.incident.state == "confirmed"


def test_unrelated_emergencies_at_the_same_place_stay_apart():
    city = City()
    birth = city.report(HAIE_VIVE, sender="awa", kind="childbirth")
    fire = city.report(HAIE_VIVE, sender="koffi", kind="fire")
    assert birth.incident.id != fire.incident.id


def test_a_crash_and_an_injury_on_the_same_road_are_one_incident():
    city = City()
    a = city.report(ETOILE_ROUGE, sender="awa", kind="road_crash")
    b = city.report(ETOILE_ROUGE, sender="koffi", kind="injury")
    assert a.incident.id == b.incident.id
    assert b.incident.type == "road_crash"  # the first precise type stays


def test_a_precise_type_replaces_other():
    city = City()
    a = city.report(ETOILE_ROUGE, sender="awa", kind="other")
    b = city.report(ETOILE_ROUGE, sender="koffi", kind="fire")
    assert a.incident.id == b.incident.id
    assert b.incident.type == "fire"


def test_a_report_joins_the_nearest_of_two_open_incidents():
    city = City()
    west = city.report(ETOILE_ROUGE, sender="awa")
    east = city.report(offset(ETOILE_ROUGE, east_m=250), sender="koffi")
    assert west.incident.id != east.incident.id
    # 160 m east: within reach of both (150 + 40 m), nearer to the east one.
    c = city.report(offset(ETOILE_ROUGE, east_m=160), sender="ali", accuracy=40)
    assert c.incident.id == east.incident.id


@pytest.mark.parametrize("state", ["closed", "dismissed"])
def test_a_finished_incident_is_never_joined(state):
    city = City()
    a = city.report(ETOILE_ROUGE, sender="awa")
    store = city.store
    store._incidents[a.incident.id] = replace(a.incident, state=state)
    b = city.report(ETOILE_ROUGE, minutes=1, sender="koffi")
    assert b.incident.id != a.incident.id


def test_states_never_go_back_and_confirmation_is_logged_once():
    city = City()
    city.report(ETOILE_ROUGE, sender="awa")
    out = city.report(ETOILE_ROUGE, sender="koffi")
    store = city.store
    store._incidents[out.incident.id] = replace(out.incident, state="assigned")
    later = city.report(ETOILE_ROUGE, minutes=2, sender="ali")
    assert later.incident.id == out.incident.id
    assert later.incident.state == "assigned"
    assert city.states(out.incident.id) == ["reported", "confirmed"]


def test_the_centroid_leans_towards_the_precise_reports():
    city = City()
    city.report(ETOILE_ROUGE, sender="awa", accuracy=5)
    out = city.report(offset(ETOILE_ROUGE, north_m=100), sender="koffi", accuracy=100)
    inc = out.incident
    to_precise = distance_m(inc.lat, inc.lon, *ETOILE_ROUGE)
    assert to_precise < 5
    assert inc.radius_m == pytest.approx(100, abs=5)  # covers both reports


# pure helpers ------------------------------------------------------------------------------
def test_distance_matches_a_known_value():
    # 0.001° of latitude on the mean-radius sphere (the ellipsoid gives 110.6 m here; the
    # Postgres test checks the gap with PostGIS stays under 1 %).
    assert distance_m(6.0, 2.0, 6.001, 2.0) == pytest.approx(111.195, abs=0.01)
    assert distance_m(*ETOILE_ROUGE, *DANTOKPA) == pytest.approx(1_700, rel=0.05)


def test_weights():
    p = FusionParams(web_weight=0.4)
    assert weight_of(None, None, None, p) == (0.4, False)
    assert weight_of("dev_1", "public", 0.7, p) == (0.7, False)
    assert weight_of("dev_1", "responder", 0.1, p) == (1.0, True)
    assert weight_of("dev_1", None, None, p) == (1.0, False)  # deleted device row


def test_confidence_counts_each_sender_once_with_its_best_weight():
    p = FusionParams()

    def s(key, w):
        return Sighting(key, 0, 0, 10, T0, w)

    assert confidence([s("a", 1), s("a", 1), s("a", 1)], p) == 0.5
    assert confidence([s("a", 0.2), s("a", 0.8), s("b", 1)], p) == pytest.approx(0.9)


def test_type_compatibility():
    assert compatible("road_crash", "injury")
    assert compatible("fire", "other")
    assert not compatible("fire", "flood")
    assert not compatible("childbirth", "injury")
