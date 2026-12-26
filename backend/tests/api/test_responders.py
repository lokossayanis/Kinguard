"""Trained responders alerted near a confirmed incident, on memory and Postgres."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest

from app.incidents import alerts, retention
from app.sms.sender import SmsError
from tests.api.conftest import make_client
from tests.api.test_dispatch import ADMIN_H, confirmed_incident, phone, unit
from tests.api.test_reports import report

LAT, LON = 6.3654, 2.4183  # where report() places the crash
M = 1 / 111_000  # about one metre of latitude
HOUR = timedelta(hours=1)


def state(client):
    return client.app.state.kinguard


def zem(client, n: int, metres: float, **body) -> str:
    """Register responder ``zem-n`` that far north of the crash; returns their number."""
    number = f"+22901970001{n:02d}"
    r = client.put(
        f"/admin/responders/zem-{n}",
        json={"name": f"Zem {n}", "phone": number, "lat": LAT + metres * M, "lon": LON}
        | {"on_duty": True}
        | body,
        headers=ADMIN_H,
    )
    assert r.status_code == 200, r.text
    return number


def outbox(client) -> list[str]:
    return [m.to for m in state(client).sms.outbox]


def seen(client, incident_id: str) -> list[dict]:
    dispatcher, _ = phone(client, "dispatcher")
    r = client.get(f"/incidents/{incident_id}", headers=dispatcher)
    assert r.status_code == 200, r.text
    return r.json()["responders"]


# who is alerted ----------------------------------------------------------------------------
def test_the_nearest_on_duty_are_alerted_at_confirmation(client):
    zem(client, 1, 900)
    second = zem(client, 2, 400)
    first = zem(client, 3, 250)
    third = zem(client, 4, 600)
    zem(client, 5, 1_200)  # too far
    zem(client, 6, 50, on_duty=False)

    client.post("/reports", json=report())
    assert outbox(client) == []  # one witness: nobody is sent to a possible hoax
    inc = client.post("/reports", json=report(client_id="pwa_second_witness")).json()["incident_id"]
    assert outbox(client) == [first, second, third]

    rows = seen(client, inc)
    assert [r["id"] for r in rows] == ["zem-3", "zem-2", "zem-4"]
    assert rows[0]["distance_m"] == pytest.approx(250, rel=0.03)
    assert (rows[0]["accepted"], rows[0]["answered_at"]) == (None, None)
    assert "phone" not in rows[0]


def test_the_sms_fits_one_segment_without_links_or_phone_numbers(client):
    zem(client, 1, 250)
    client.post("/reports", json=report(landmark="Étoile Rouge, http://x.co appelez 01 97 00 00 01 "
                                        + "près de la grande pharmacie " * 5))  # fmt: skip
    client.post("/reports", json=report(client_id="pwa_second_witness"))
    [sms] = state(client).sms.outbox
    assert sms.text.startswith("KG ALERTE: accident a 250 m, Etoile Rouge, http x co appelez")
    assert sms.text.endswith(". Ne deplacez pas la victime. Repondez OUI ou NON")
    assert sms.text.isascii() and len(sms.text) <= 160
    assert "97 00" not in sms.text and "://" not in sms.text


def test_without_a_landmark_the_sms_carries_a_map_link(client):
    zem(client, 1, 250)
    client.post("/reports", json=report(landmark=None))
    client.post("/reports", json=report(landmark=None, client_id="pwa_second_witness"))
    [sms] = state(client).sms.outbox
    assert "https://maps.google.com/?q=6.365" in sms.text
    assert len(sms.text) <= 160


def test_a_dispatcher_s_confirmation_or_assignment_alerts_too(client):
    number = zem(client, 1, 100)
    dispatcher, _ = phone(client, "dispatcher")
    unit(client)
    inc = client.post("/reports", json=report()).json()["incident_id"]
    client.post(f"/incidents/{inc}/assign", json={"unit_id": "amb-1"}, headers=dispatcher)
    assert outbox(client) == [number]


def test_only_crashes_and_injuries(client):
    zem(client, 1, 100)
    client.post("/reports", json=report(type="fire"))
    r = client.post("/reports", json=report(type="fire", client_id="pwa_second_witness"))
    assert r.json()["incident_state"] == "confirmed"
    assert outbox(client) == []


# once ----------------------------------------------------------------------------------------
def test_an_incident_alerts_its_responders_once(client):
    zem(client, 1, 100)
    inc = confirmed_incident(client)
    zem(client, 2, 50)  # on duty later: the incident already has its responders
    client.post("/reports", json=report(client_id="pwa_third_witness_"))
    assert alerts.alert_responders(state(client), inc) == 0
    assert len(outbox(client)) == 1


def test_two_confirmations_at_once_alert_once(client):
    inc = confirmed_incident(client)
    for n in range(1, 6):
        zem(client, n, 100 * n)
    now = datetime.now(UTC)
    with ThreadPoolExecutor(4) as pool:
        claims = list(
            pool.map(lambda _: state(client).store.claim_responders(inc, 1_000, 3, now), range(4))
        )
    assert sorted(len(c) for c in claims) == [0, 0, 0, 3]


def test_an_old_confirmation_is_not_replayed(client):
    inc = confirmed_incident(client)
    zem(client, 1, 100)
    later = datetime.now(UTC) + alerts.ALERT_WINDOW + timedelta(minutes=1)
    assert alerts.alert_responders(state(client), inc, now=later) == 0
    assert alerts.alert_responders(state(client), inc) == 1


def test_a_failed_sms_is_not_shown_and_is_tried_again(client, monkeypatch):
    zem(client, 1, 100)

    def refuse(to, text):
        raise SmsError("down")

    with monkeypatch.context() as m:
        m.setattr(state(client).sms, "send", refuse, raising=False)
        inc = confirmed_incident(client)
    assert seen(client, inc) == []
    client.post("/reports", json=report(client_id="pwa_third_witness_"))
    assert [r["id"] for r in seen(client, inc)] == ["zem-1"]


def test_zero_responders_turns_it_off():
    client = make_client(responder_max=0)
    zem(client, 1, 100)
    confirmed_incident(client)
    assert outbox(client) == []


# answers -----------------------------------------------------------------------------------
def test_an_answer_shows_on_the_map_and_the_last_one_wins(client):
    number = zem(client, 1, 100)
    inc = confirmed_incident(client)
    store, now = state(client).store, datetime.now(UTC)
    assert store.answer_responder_alert(number, True, now - HOUR, now) == inc
    [row] = seen(client, inc)
    assert row["accepted"] is True and row["answered_at"] is not None
    assert store.answer_responder_alert(number, False, now - HOUR, now) == inc
    assert seen(client, inc)[0]["accepted"] is False


def test_an_answer_needs_a_recent_alert_on_an_open_incident(client):
    number = zem(client, 1, 100)
    inc = confirmed_incident(client)
    store, now = state(client).store, datetime.now(UTC)
    assert store.answer_responder_alert("+2290197000199", True, now - HOUR, now) is None
    assert store.answer_responder_alert(number, True, now + HOUR, now) is None
    dispatcher, _ = phone(client, "dispatcher")
    client.post(f"/incidents/{inc}/dismiss", headers=dispatcher)
    assert store.answer_responder_alert(number, True, now - HOUR, now) is None


# registration and retention ------------------------------------------------------------------
def test_registration_is_for_the_team_and_checks_the_phone(client):
    body = {"name": "Zem", "phone": "01 97 00 01 01", "lat": LAT, "lon": LON}
    assert client.put("/admin/responders/zem-1", json=body).status_code == 401
    r = client.put("/admin/responders/zem-1", json=body, headers=ADMIN_H)
    assert (r.json()["phone"], r.json()["on_duty"]) == ("+2290197000101", False)
    r = client.put("/admin/responders/zem-2", json=body, headers=ADMIN_H)
    assert r.status_code == 422  # same phone
    r = client.put("/admin/responders/zem-2", json=body | {"phone": "12"}, headers=ADMIN_H)
    assert r.status_code == 422


def test_who_was_alerted_is_forgotten_after_thirty_days(client):
    zem(client, 1, 100)
    inc = confirmed_incident(client)
    assert retention.purge(state(client), datetime.now(UTC) + timedelta(days=29)).alerts == 0
    assert retention.purge(state(client), datetime.now(UTC) + timedelta(days=31)).alerts == 1
    assert state(client).store.incident_detail(inc).responders == []
