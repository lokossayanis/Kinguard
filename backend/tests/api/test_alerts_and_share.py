"""Signed incident links and the relative's SMS (#75), on memory and Postgres."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.core import sharelinks
from app.incidents import alerts, dispatch, states
from tests.api.conftest import PG_URL, SETTINGS, make_client, pair, pg_store
from tests.api.test_dispatch import phone, unit
from tests.api.test_reports import report

WEB = "https://kinguard-web.example"
RELATIVE = SETTINGS["trusted_person"]["phone"]


@pytest.fixture(
    params=[
        "memory",
        pytest.param("postgres", marks=pytest.mark.skipif(not PG_URL, reason="no test database")),
    ]
)
def client(request):
    if request.param == "memory":
        yield make_client(public_web_url=WEB)
        return
    store = pg_store()
    yield make_client(store=store, public_web_url=WEB)
    store.close()


def state(client):
    return client.app.state.kinguard


def victim(client, name: str = "Kofi") -> dict[str, str]:
    """A paired phone whose owner saved a relative."""
    headers = pair(client, name)
    r = client.put("/devices/me/settings", json=SETTINGS, headers=headers)
    assert r.status_code == 200, r.text
    return headers


def sos(client, headers) -> str:
    r = client.post("/reports", json=report(role="victim", client_id=None), headers=headers)
    assert r.status_code == 201, r.text
    return r.json()["incident_id"]


def token_of(sms_text: str) -> str:
    return sms_text.rsplit("/i/", 1)[1]


# the relative's SMS ------------------------------------------------------------------------
def test_the_relative_gets_one_sms_with_a_working_link_on_confirmation(client):
    inc = sos(client, victim(client))
    assert state(client).sms.outbox == []  # reported, not confirmed yet

    dispatcher, _ = phone(client, "dispatcher")
    assert client.post(f"/incidents/{inc}/confirm", headers=dispatcher).status_code == 200
    [sms] = state(client).sms.outbox
    assert sms.to == RELATIVE
    assert sms.text.startswith("KinGuard: alerte confirmee pour Kofi (accident).")
    assert f"{WEB}/i/" in sms.text

    r = client.get(f"/share/{token_of(sms.text)}")
    assert r.status_code == 200, r.text
    assert r.json()["audience"] == "relative"
    assert r.json()["incident"]["state"] == "confirmed"

    unit(client)
    client.post(f"/incidents/{inc}/confirm", headers=dispatcher)
    client.post(f"/incidents/{inc}/assign", json={"unit_id": "amb-1"}, headers=dispatcher)
    assert len(state(client).sms.outbox) == 1  # still one


def test_confirmation_by_fusion_alerts_too(client):
    inc = sos(client, victim(client))
    r = client.post("/reports", json=report(client_id="pwa_second_witness"))
    assert (r.json()["incident_id"], r.json()["incident_state"]) == (inc, "confirmed")
    assert [m.to for m in state(client).sms.outbox] == [RELATIVE]


def test_assigning_a_reported_incident_alerts(client):
    inc = sos(client, victim(client))
    dispatcher, _ = phone(client, "dispatcher")
    unit(client)
    r = client.post(f"/incidents/{inc}/assign", json={"unit_id": "amb-1"}, headers=dispatcher)
    assert r.status_code == 200, r.text
    assert [m.to for m in state(client).sms.outbox] == [RELATIVE]


def test_a_witness_relative_is_never_alerted(client):
    headers = victim(client)
    r = client.post("/reports", json=report(client_id=None), headers=headers)  # witness
    inc = r.json()["incident_id"]
    dispatcher, _ = phone(client, "dispatcher")
    client.post(f"/incidents/{inc}/confirm", headers=dispatcher)
    assert state(client).sms.outbox == []


def test_no_relative_saved_no_sms(client):
    inc = sos(client, pair(client, "Ama"))
    dispatcher, _ = phone(client, "dispatcher")
    client.post(f"/incidents/{inc}/confirm", headers=dispatcher)
    assert state(client).sms.outbox == []


def test_no_web_url_no_sms():
    client = make_client()
    inc = sos(client, victim(client))
    dispatcher, _ = phone(client, "dispatcher")
    client.post(f"/incidents/{inc}/confirm", headers=dispatcher)
    assert state(client).sms.outbox == []


def test_an_old_confirmation_is_not_replayed(client):
    inc = sos(client, victim(client))
    _, dispatcher_id = phone(client, "dispatcher")
    # Confirmed without the route's background task, as if just before a restart.
    device = state(client).store.get_device(dispatcher_id)
    dispatch.act(state(client), inc, states.Confirm(), device)
    later = datetime.now(UTC) + alerts.ALERT_WINDOW + timedelta(minutes=1)
    assert alerts.alert_relatives(state(client), inc, now=later) == 0
    assert alerts.alert_relatives(state(client), inc) == 1


# links -------------------------------------------------------------------------------------
def test_a_dispatcher_issues_links_for_both_audiences(client):
    inc = client.post("/reports", json=report()).json()["incident_id"]
    dispatcher, _ = phone(client, "dispatcher")
    for audience in ("facility", "relative"):
        r = client.post(f"/incidents/{inc}/share", json={"audience": audience}, headers=dispatcher)
        assert r.status_code == 201, r.text
        assert r.json()["path"].startswith("/i/v1.")
        view = client.get("/share/" + r.json()["path"].removeprefix("/i/")).json()
        assert view["audience"] == audience
        assert view["time_zone"] == "Africa/Porto-Novo"


def test_a_link_shows_the_incident_and_nobody_s_identity(client):
    inc = client.post("/reports", json=report()).json()["incident_id"]
    dispatcher, _ = phone(client, "dispatcher")
    unit(client)
    client.post(f"/incidents/{inc}/assign", json={"unit_id": "amb-1"}, headers=dispatcher)
    path = client.post(
        f"/incidents/{inc}/share", json={"audience": "relative"}, headers=dispatcher
    ).json()["path"]
    r = client.get("/share/" + path.removeprefix("/i/"))
    shared = r.json()["incident"]
    assert shared["type"] == "road_crash"
    assert shared["state"] == "assigned"
    assert shared["landmark"].startswith("Carrefour")
    assert shared["unit"] == {"name": "Ambulance 1"}
    assert shared["confirmed_at"] is not None
    assert shared["position"]["fixed_at"] is None  # the centroid, not one report
    for secret in ("reporter_key", "device_id", "pwa_", "dev:", "web:"):
        assert secret not in r.text


def test_only_dispatchers_issue_links(client):
    inc = client.post("/reports", json=report()).json()["incident_id"]
    witness, _ = phone(client)
    body = {"audience": "relative"}
    assert client.post(f"/incidents/{inc}/share", json=body).status_code == 401
    assert client.post(f"/incidents/{inc}/share", json=body, headers=witness).status_code == 403
    dispatcher, _ = phone(client, "dispatcher")
    r = client.post("/incidents/inc_0000000000000000/share", json=body, headers=dispatcher)
    assert r.status_code == 404
    r = client.post(f"/incidents/{inc}/share", json={"audience": "press"}, headers=dispatcher)
    assert r.status_code == 422


def test_bad_expired_and_foreign_links(client):
    inc = client.post("/reports", json=report()).json()["incident_id"]
    key = state(client).share_key
    now = datetime.now(UTC)
    expired = sharelinks.sign(key, inc, "relative", now - timedelta(seconds=1))
    unknown = sharelinks.sign(key, "inc_0000000000000000", "relative", now + timedelta(hours=1))
    other = sharelinks.sign(key, inc, "usr_someone", now + timedelta(hours=1))
    forged = sharelinks.sign(b"x" * 32, inc, "relative", now + timedelta(hours=1))
    assert client.get(f"/share/{expired}").status_code == 410
    for token in (unknown, other, forged, "v1.junk.junk", "nope"):
        r = client.get(f"/share/{token}")
        assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found"), token
