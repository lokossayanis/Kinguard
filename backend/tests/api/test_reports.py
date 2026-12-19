"""POST /reports (#62): who may report, idempotent retries, validation, rate limits."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from tests.api.conftest import make_client, pair

WEB_ID = "pwa_0123456789abcdef"


def report(**overrides) -> dict:
    body = {
        "type": "road_crash",
        "position": {
            "lat": 6.3654,
            "lon": 2.4183,
            "accuracy_m": 12,
            "source": "gps",
            "fixed_at": datetime.now(UTC).isoformat(),
        },
        "landmark": "Carrefour Étoile Rouge, side of the pharmacy",
        "saved_place": None,
        "role": "witness",
        "client_report_id": str(uuid.uuid4()),
        "client_id": WEB_ID,
    }
    position = overrides.pop("position", {})
    body["position"].update(position)
    body.update(overrides)
    return body


def stored(client, incident_id: str):
    return client.app.state.kinguard.store.reports_of(incident_id)


# who may report ----------------------------------------------------------------------------
def test_a_web_witness_opens_an_incident(client):
    r = client.post("/reports", json=report())
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["report_id"].startswith("rep_")
    assert body["incident_id"].startswith("inc_")
    assert body["incident_state"] == "reported"
    assert body["confirmations"] == 1

    (rep,) = stored(client, body["incident_id"])
    assert rep.reporter_key.startswith("web:")
    assert WEB_ID not in rep.reporter_key  # only a keyed hash of the browser id is kept
    assert rep.device_id is None
    assert rep.position.lat == pytest.approx(6.3654)
    assert rep.position.lon == pytest.approx(2.4183)
    assert rep.landmark == "Carrefour Étoile Rouge, side of the pharmacy"


def test_a_paired_phone_reports_with_its_token(client):
    headers = pair(client)
    r = client.post("/reports", json=report(client_id=None), headers=headers)
    assert r.status_code == 201, r.text
    (rep,) = stored(client, r.json()["incident_id"])
    assert rep.reporter_key == f"dev:{rep.device_id}"
    assert rep.device_id.startswith("dev_")


def test_the_web_must_send_its_client_id(client):
    r = client.post("/reports", json=report(client_id=None))
    assert r.status_code == 422
    assert r.json()["error"] == {"code": "invalid_payload", "message": "Invalid fields: client_id"}


def test_a_wrong_token_is_refused_not_downgraded_to_anonymous(client):
    for header in ("Bearer kgd_not-a-real-token", "Basic abc", ""):
        r = client.post("/reports", json=report(), headers={"Authorization": header})
        assert r.status_code == 401, header
        assert r.json()["error"]["code"] == "unauthorized"


def test_a_revoked_phone_cannot_report(client):
    headers = pair(client)
    assert client.delete("/devices/me", headers=headers).status_code == 204
    assert client.post("/reports", json=report(), headers=headers).status_code == 401


# retries -----------------------------------------------------------------------------------
def test_a_retry_returns_the_same_report_and_stores_nothing(client):
    body = report()
    first = client.post("/reports", json=body)
    again = client.post("/reports", json=body | {"landmark": "changed on retry"})
    assert first.status_code == 201
    assert again.status_code == 200
    assert again.json() == first.json()
    (rep,) = stored(client, first.json()["incident_id"])
    assert rep.landmark == "Carrefour Étoile Rouge, side of the pharmacy"


def test_the_same_client_report_id_from_two_senders_is_two_reports(client):
    shared = str(uuid.uuid4())
    a = client.post("/reports", json=report(client_report_id=shared))
    b = client.post(
        "/reports", json=report(client_report_id=shared, client_id="pwa_other_browser_01")
    )
    assert a.status_code == b.status_code == 201
    assert a.json()["report_id"] != b.json()["report_id"]


def test_a_retry_from_a_phone_is_keyed_on_the_device_not_the_client_id(client):
    headers = pair(client)
    body = report()
    first = client.post("/reports", json=body, headers=headers)
    again = client.post(
        "/reports", json=body | {"client_id": "pwa_something_else_9"}, headers=headers
    )
    assert (first.status_code, again.status_code) == (201, 200)
    assert again.json()["report_id"] == first.json()["report_id"]


# validation --------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"type": "scam"}, "type"),
        ({"role": "bystander"}, "role"),
        ({"client_report_id": "not-a-uuid"}, "client_report_id"),
        ({"client_id": "short"}, "client_id"),
        ({"landmark": "x" * 201}, "landmark"),
        ({"position": {"lat": 91}}, "position.lat"),
        ({"position": {"lon": -181}}, "position.lon"),
        ({"position": {"accuracy_m": 0}}, "position.accuracy_m"),
        ({"position": {"accuracy_m": 100_001}}, "position.accuracy_m"),
        ({"position": {"source": "wifi"}}, "position.source"),
        ({"position": {"fixed_at": "2026-12-12T18:04:31"}}, "position.fixed_at"),
        ({"position": {"lat": 0, "lon": 0}}, "position"),
    ],
)
def test_invalid_fields_are_named_and_never_echoed(client, overrides, field):
    r = client.post("/reports", json=report(**overrides))
    assert r.status_code == 422, r.text
    error = r.json()["error"]
    assert error["code"] == "invalid_payload"
    assert field in error["message"]
    assert "scam" not in error["message"] and "bystander" not in error["message"]


def test_a_missing_position_is_refused(client):
    body = report()
    del body["position"]
    assert client.post("/reports", json=body).status_code == 422


def test_a_saved_place_needs_its_label_and_only_with_that_source(client):
    no_label = report(position={"source": "saved_place", "accuracy_m": 50})
    assert client.post("/reports", json=no_label).status_code == 422
    label_with_gps = report(saved_place="Home")
    assert client.post("/reports", json=label_with_gps).status_code == 422
    ok = report(position={"source": "saved_place", "accuracy_m": 50}, saved_place="Home")
    r = client.post("/reports", json=ok)
    assert r.status_code == 201, r.text
    (rep,) = stored(client, r.json()["incident_id"])
    assert (rep.position.source, rep.saved_place) == ("saved_place", "Home")


def test_a_blank_landmark_is_no_landmark(client):
    r = client.post("/reports", json=report(landmark="   "))
    (rep,) = stored(client, r.json()["incident_id"])
    assert rep.landmark is None


def test_a_fix_from_the_future_is_clamped_to_the_receive_time(client):
    ahead = (datetime.now(UTC) + timedelta(hours=3)).isoformat()
    r = client.post("/reports", json=report(position={"fixed_at": ahead}))
    assert r.status_code == 201
    (rep,) = stored(client, r.json()["incident_id"])
    assert rep.position.fixed_at == rep.received_at


def test_an_old_fix_is_kept_as_sent(client):
    # Offline queue or SMS fallback: the dispatcher sees how old the fix is.
    old = (datetime.now(UTC) - timedelta(hours=5)).replace(microsecond=0)
    r = client.post("/reports", json=report(position={"fixed_at": old.isoformat()}))
    (rep,) = stored(client, r.json()["incident_id"])
    assert rep.position.fixed_at == old


# rate limits -------------------------------------------------------------------------------
def test_one_sender_is_rate_limited():
    client = make_client(reports_per_10_min_reporter=2)
    for _ in range(2):
        assert client.post("/reports", json=report()).status_code == 201
    r = client.post("/reports", json=report())
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "rate_limited"
    assert int(r.headers["Retry-After"]) > 0
    # Another witness on the same network still gets through.
    assert client.post("/reports", json=report(client_id="pwa_second_witness")).status_code == 201


def test_one_ip_is_rate_limited_with_a_higher_ceiling():
    client = make_client(reports_per_10_min_ip=3)
    for i in range(3):
        assert (
            client.post("/reports", json=report(client_id=f"pwa_witness_{i:08d}")).status_code
            == 201
        )
    assert client.post("/reports", json=report(client_id="pwa_witness_99999")).status_code == 429


# web (PWA) ---------------------------------------------------------------------------------
def test_the_pwa_origin_may_post_reports():
    client = make_client(cors_origins=["https://kinguard.example"])
    r = client.options(
        "/reports",
        headers={
            "Origin": "https://kinguard.example",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "https://kinguard.example"


# fusion (#63; the rules in detail: tests/incidents/test_fusion.py) -------------------------
def test_two_web_witnesses_confirm_one_incident(client):
    a = client.post("/reports", json=report())
    b = client.post(
        "/reports", json=report(client_id="pwa_second_witness", position={"lat": 6.3658})
    )
    assert (a.status_code, b.status_code) == (201, 201)
    assert b.json()["incident_id"] == a.json()["incident_id"]
    assert (b.json()["incident_state"], b.json()["confirmations"]) == ("confirmed", 2)
    store = client.app.state.kinguard.store
    assert [s for s, _, _ in store.events_of(b.json()["incident_id"])] == ["reported", "confirmed"]
    incident = store.get_incident(b.json()["incident_id"])
    assert 6.3654 < incident.lat < 6.3658  # the centroid sits between the two reports


def test_one_phone_reporting_twice_does_not_confirm(client):
    headers = pair(client)
    client.post("/reports", json=report(), headers=headers)
    r = client.post("/reports", json=report(), headers=headers)  # new client_report_id
    assert (r.json()["incident_state"], r.json()["confirmations"]) == ("reported", 1)


def test_a_retry_answers_the_incident_as_it_is_now(client):
    first = report()
    client.post("/reports", json=first)
    client.post("/reports", json=report(client_id="pwa_second_witness"))
    again = client.post("/reports", json=first)
    assert again.status_code == 200
    assert (again.json()["incident_state"], again.json()["confirmations"]) == ("confirmed", 2)
