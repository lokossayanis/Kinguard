"""POST /sms/inbound: signed KG messages become pending reports, nothing else gets in."""

from __future__ import annotations

import json
import time

import pytest

from app.sms.signature import sign
from tests.api.conftest import make_client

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


@pytest.fixture
def client():
    return make_client(smsgate_signing_key=KEY, smsgate_sim_number=2)


def state(client):
    return client.app.state.kinguard


def test_a_kg_sms_becomes_a_pending_report_and_is_acknowledged(client):
    r = post(client, event())
    assert r.status_code == 200, r.text
    assert r.json() == {"status": "accepted", "type": "road_crash"}
    [pending] = state(client).sms_inbox.reports
    assert pending.client_report_id == "sms-msg-evt-1"
    assert pending.sender == SENDER
    assert pending.report.landmark == "carrefour Etoile Rouge"
    [reply] = state(client).sms.outbox
    assert reply.to == SENDER and "alerte recue (accident)" in reply.text


def test_a_retried_webhook_is_counted_once(client):
    assert post(client, event()).json()["status"] == "accepted"
    assert post(client, event()).json() == {"status": "duplicate"}
    assert len(state(client).sms_inbox.reports) == 1


def test_personal_sms_are_dropped_silently(client):
    other_sim = post(client, event(sim=1, event_id="a")).json()
    not_kg = post(client, event("On mange ensemble ce soir ?", event_id="b")).json()
    assert other_sim == not_kg == {"status": "ignored"}
    assert state(client).sms_inbox.reports == []
    assert state(client).sms.outbox == []


def test_an_unreadable_kg_sms_gets_the_help_text(client):
    r = post(client, event("KG VOLCAN 6FR49C89+4C"))
    assert r.json() == {"status": "rejected", "reason": "unknown_type"}
    [reply] = state(client).sms.outbox
    assert "KG <type> <plus code>" in reply.text
    assert state(client).sms_inbox.reports == []


def test_replies_are_capped_per_sender():
    client = make_client(smsgate_signing_key=KEY, sms_replies_per_hour=2)
    for i in range(4):
        assert post(client, event(event_id=f"e{i}", sim=None)).json()["status"] == "accepted"
    assert len(state(client).sms_inbox.reports) == 4  # reports are all kept
    assert len(state(client).sms.outbox) == 2  # replies are not


def test_old_local_numbers_are_normalised(client):
    post(client, event(sender="97000002"))
    assert state(client).sms_inbox.reports[0].sender == "+2290197000002"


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
    assert state(client).sms_inbox.reports == []


def test_a_signed_call_that_is_not_an_event_is_invalid(client):
    r = post(client, {"hello": "world"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_payload"


def test_the_route_is_off_without_a_signing_key():
    r = post(make_client(), event())
    assert r.status_code == 404
