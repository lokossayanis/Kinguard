"""POST /sms/inbound: signed KG messages become reports, nothing else gets in.

The main fixture runs on both stores (Postgres when KINGUARD_TEST_DATABASE_URL is set)."""

from __future__ import annotations

import json
import time

import pytest

from app.sms.signature import sign
from tests.api.conftest import PG_URL, make_client, pg_store

OPEN = ("reported", "confirmed", "assigned", "en_route", "arrived")

KEY = "signing-key-from-the-app"
SENDER = "+2290197000002"
MESSAGE = "KG ACCIDENT 6FR49C89+4C carrefour Etoile Rouge"


def event(message: str = MESSAGE, *, event_id: str = "evt-1", sim: int | None = 2,
          sender: str = SENDER, kind: str = "sms:received") -> dict:  # fmt: skip
    return {
        "deviceId": "dev-1",
        "event": kind,
        "id": event_id,
        "webhookId": "wh-1",
        "payload": {
            "messageId": f"msg-{event_id}",
            "message": message,
            "sender": sender,
            "recipient": None,
            "simNumber": sim,
            "receivedAt": "2026-12-12T18:04:31.000+01:00",
        },
    }


def post(client, payload: dict, *, key: str = KEY, ts: int | None = None):
    body = json.dumps(payload).encode()
    stamp = str(ts if ts is not None else int(time.time()))
    headers = {
        "Content-Type": "application/json",
        "X-Timestamp": stamp,
        "X-Signature": sign(key.encode(), body, stamp),
    }
    return client.post("/sms/inbound", content=body, headers=headers)


@pytest.fixture(
    params=[
        "memory",
        pytest.param("postgres", marks=pytest.mark.skipif(not PG_URL, reason="no test database")),
    ]
)
def client(request):
    if request.param == "memory":
        yield make_client(smsgate_signing_key=KEY, smsgate_sim_number=2)
        return
    store = pg_store()
    yield make_client(store=store, smsgate_signing_key=KEY, smsgate_sim_number=2)
    store.close()


def state(client):
    return client.app.state.kinguard


def reports(client):
    store = state(client).store
    return [r for d in store.list_incidents(OPEN, 100) for r in store.reports_of(d.incident.id)]


def test_a_kg_sms_becomes_a_report_and_is_acknowledged(client):
    r = post(client, event())
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "accepted" and body["type"] == "road_crash"
    [report] = state(client).store.reports_of(body["incident_id"])
    assert report.landmark == "carrefour Etoile Rouge"
    assert report.position.source == "manual"
    assert report.reporter_key.startswith("sms:")
    assert SENDER not in report.reporter_key  # only a keyed hash of the number is stored
    [reply] = state(client).sms.outbox
    assert reply.to == SENDER and "alerte recue (accident)" in reply.text


def test_a_retried_webhook_is_counted_once(client):
    assert post(client, event()).json()["status"] == "accepted"
    assert post(client, event()).json() == {"status": "duplicate"}
    assert len(reports(client)) == 1


def test_two_numbers_at_one_place_make_one_incident_with_two_witnesses(client):
    a = post(client, event(event_id="a")).json()
    b = post(client, event(event_id="b", sender="+2290197000003")).json()
    assert a["incident_id"] == b["incident_id"]
    detail = state(client).store.incident_detail(a["incident_id"])
    assert len({r.reporter_key for r in detail.reports}) == 2


def test_one_number_texting_twice_is_still_one_witness(client):
    a = post(client, event(event_id="a")).json()
    b = post(client, event(event_id="b")).json()
    detail = state(client).store.incident_detail(a["incident_id"])
    assert a["incident_id"] == b["incident_id"]
    assert len({r.reporter_key for r in detail.reports}) == 1


def test_a_flood_of_sms_from_one_number_is_rate_limited():
    client = make_client(smsgate_signing_key=KEY, reports_per_10_min_reporter=2)
    statuses = [post(client, event(event_id=f"e{i}", sim=None)).json()["status"] for i in range(3)]
    assert statuses == ["accepted", "accepted", "rate_limited"]


def test_personal_sms_are_dropped_silently(client):
    other_sim = post(client, event(sim=1, event_id="a")).json()
    not_kg = post(client, event("On mange ensemble ce soir ?", event_id="b")).json()
    assert other_sim == not_kg == {"status": "ignored"}
    assert reports(client) == []
    assert state(client).sms.outbox == []


def test_an_unreadable_kg_sms_gets_the_help_text(client):
    r = post(client, event("KG VOLCAN 6FR49C89+4C"))
    assert r.json() == {"status": "rejected", "reason": "unknown_type"}
    [reply] = state(client).sms.outbox
    assert "KG <type> <plus code>" in reply.text
    assert reports(client) == []


def test_replies_are_capped_per_sender():
    client = make_client(smsgate_signing_key=KEY, sms_replies_per_hour=2)
    for i in range(4):
        assert post(client, event(event_id=f"e{i}", sim=None)).json()["status"] == "accepted"
    assert len(reports(client)) == 4  # reports are all kept
    assert len(state(client).sms.outbox) == 2  # replies are not


def test_old_local_numbers_are_normalised(client):
    old = post(client, event(event_id="a", sender="97000002")).json()
    new = post(client, event(event_id="b")).json()
    detail = state(client).store.incident_detail(old["incident_id"])
    assert old["incident_id"] == new["incident_id"]
    assert len({r.reporter_key for r in detail.reports}) == 1  # same person, same key
    assert state(client).sms.outbox[0].to == "+2290197000002"


def test_other_gateway_events_are_ignored(client):
    assert post(client, event(kind="sms:sent")).json() == {"status": "ignored"}


@pytest.mark.parametrize(
    "tamper",
    [
        lambda c: post(c, event(), key="wrong-key"),
        lambda c: post(c, event(), ts=int(time.time()) - 3600),
        lambda c: c.post("/sms/inbound", json=event()),  # unsigned
    ],
)
def test_unsigned_or_forged_calls_are_refused(client, tamper):
    r = tamper(client)
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "unauthorized"
    assert reports(client) == []


def test_a_signed_call_that_is_not_an_event_is_invalid(client):
    r = post(client, {"hello": "world"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_payload"


def test_the_route_is_off_without_a_signing_key():
    r = post(make_client(), event())
    assert r.status_code == 404
