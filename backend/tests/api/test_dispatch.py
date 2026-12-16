"""Dispatch map and dispatcher actions (#64), on memory and Postgres."""

from __future__ import annotations

from tests.api.conftest import ADMIN, DEVICE, issue_code, make_client
from tests.api.test_reports import report

ADMIN_H = {"X-Admin-Token": ADMIN}


def phone(client, role: str | None = None) -> tuple[dict[str, str], str]:
    """Pair a phone (and give it a role): (auth headers, device id)."""
    code = issue_code(client)["code"]
    body = client.post("/pair", json={"code": code, "device": DEVICE}).json()
    if role:
        r = client.put(
            f"/admin/devices/{body['device_id']}/role", json={"role": role}, headers=ADMIN_H
        )
        assert r.status_code == 204, r.text
    return {"Authorization": f"Bearer {body['device_token']}"}, body["device_id"]


def unit(client, unit_id="amb-1", **body):
    r = client.put(f"/admin/units/{unit_id}", json={"name": "Ambulance 1"} | body, headers=ADMIN_H)
    assert r.status_code == 200, r.text
    return r.json()


def confirmed_incident(client) -> str:
    client.post("/reports", json=report())
    r = client.post("/reports", json=report(client_id="pwa_second_witness"))
    assert r.json()["incident_state"] == "confirmed"
    return r.json()["incident_id"]


def open_ids(client, headers, which="open") -> list[str]:
    r = client.get(f"/incidents?state={which}", headers=headers)
    assert r.status_code == 200, r.text
    return [i["id"] for i in r.json()["incidents"]]


# who may do what ---------------------------------------------------------------------------
def test_the_map_is_for_dispatchers_only(client):
    witness, _ = phone(client)
    assert client.get("/incidents").status_code == 401
    r = client.get("/incidents", headers=witness)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")
    dispatcher, _ = phone(client, "dispatcher")
    assert client.get("/incidents", headers=dispatcher).status_code == 200


def test_a_responder_confirms_and_moves_but_does_not_dispatch(client):
    responder, _ = phone(client, "responder")
    inc = client.post("/reports", json=report()).json()["incident_id"]
    unit(client)
    assert (
        client.post(
            f"/incidents/{inc}/assign", json={"unit_id": "amb-1"}, headers=responder
        ).status_code
        == 403
    )
    assert client.post(f"/incidents/{inc}/dismiss", headers=responder).status_code == 403
    assert client.get("/incidents", headers=responder).status_code == 403
    r = client.post(f"/incidents/{inc}/confirm", headers=responder)
    assert (r.status_code, r.json()["state"]) == (200, "confirmed")


def test_a_partner_driver_may_confirm_only(client):
    driver, _ = phone(client, "partner")
    inc = client.post("/reports", json=report()).json()["incident_id"]
    assert (
        client.post(f"/incidents/{inc}/state", json={"state": "closed"}, headers=driver).status_code
        == 403
    )
    assert client.post(f"/incidents/{inc}/confirm", headers=driver).status_code == 200


def test_admin_role_and_unit_routes_need_the_admin_token(client):
    assert client.put("/admin/units/amb-1", json={"name": "A"}).status_code == 401
    r = client.put(
        "/admin/devices/dev_0000000000000000/role", json={"role": "dispatcher"}, headers=ADMIN_H
    )
    assert r.status_code == 404


# the whole flow ----------------------------------------------------------------------------
def test_report_to_arrival_with_timers(client):
    dispatcher, dispatcher_id = phone(client, "dispatcher")
    crew, _ = phone(client, "responder")
    unit(client, lat=6.37, lon=2.41)
    inc = confirmed_incident(client)
    assert inc in open_ids(client, dispatcher)

    r = client.post(f"/incidents/{inc}/assign", json={"unit_id": "amb-1"}, headers=dispatcher)
    assert (r.status_code, r.json()["state"], r.json()["unit_id"]) == (200, "assigned", "amb-1")
    units = client.get("/units", headers=dispatcher).json()["units"]
    assert units[0]["available"] is False

    for step in ("en_route", "arrived"):
        r = client.post(f"/incidents/{inc}/state", json={"state": step}, headers=crew)
        assert (r.status_code, r.json()["state"]) == (200, step)
    r = client.post(f"/incidents/{inc}/state", json={"state": "closed"}, headers=dispatcher)
    body = r.json()
    assert body["state"] == "closed"
    timers = body["timers"]
    assert all(
        timers[f"{s}_at"]
        for s in ("reported", "confirmed", "assigned", "en_route", "arrived", "closed")
    )
    assert timers["dismissed_at"] is None
    assert all(body["delays"][k] >= 0 for k in ("to_confirm_s", "to_assign_s", "to_arrive_s"))

    assert client.get("/units", headers=dispatcher).json()["units"][0]["available"] is True
    assert inc not in open_ids(client, dispatcher)
    assert inc in open_ids(client, dispatcher, "closed")
    assert inc in open_ids(client, dispatcher, "all")

    store = client.app.state.kinguard.store
    assigned = [e for e in store.events_of(inc) if e[0] == "assigned"]
    assert assigned[0][2] == dispatcher_id  # who assigned is logged


def test_the_map_shows_reports_but_never_who_sent_them(client):
    dispatcher, _ = phone(client, "dispatcher")
    witness, witness_id = phone(client)
    client.post("/reports", json=report(role="victim"), headers=witness)
    r = client.get("/incidents", headers=dispatcher)
    (inc,) = r.json()["incidents"]
    assert inc["victim_reported"] is True
    assert (inc["confirmations"], inc["reports_count"]) == (1, 1)
    (rep,) = inc["reports"]
    assert rep["position"]["source"] == "gps" and rep["position"]["accuracy_m"] == 12
    assert rep["landmark"].startswith("Carrefour")
    text = r.text
    assert witness_id not in text and "dev:" not in text and "web:" not in text


# refusals ----------------------------------------------------------------------------------
def test_unknown_incident_unit_and_bad_ids(client):
    dispatcher, _ = phone(client, "dispatcher")
    missing = "inc_0000000000000000"
    assert client.post(f"/incidents/{missing}/confirm", headers=dispatcher).status_code == 404
    assert client.get(f"/incidents/{missing}", headers=dispatcher).status_code == 404
    assert client.post("/incidents/../confirm", headers=dispatcher).status_code in (404, 422)
    assert client.get("/incidents/not-an-id", headers=dispatcher).status_code == 422
    inc = confirmed_incident(client)
    r = client.post(f"/incidents/{inc}/assign", json={"unit_id": "amb-9"}, headers=dispatcher)
    assert (r.status_code, r.json()["error"]["message"]) == (404, "Unknown unit")
    assert client.get("/incidents?state=bogus", headers=dispatcher).status_code == 422


def test_invalid_transitions_are_409(client):
    dispatcher, _ = phone(client, "dispatcher")
    unit(client)
    inc = confirmed_incident(client)
    r = client.post(f"/incidents/{inc}/state", json={"state": "en_route"}, headers=dispatcher)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "invalid_transition")
    client.post(f"/incidents/{inc}/assign", json={"unit_id": "amb-1"}, headers=dispatcher)
    client.post(f"/incidents/{inc}/state", json={"state": "arrived"}, headers=dispatcher)
    r = client.post(f"/incidents/{inc}/state", json={"state": "en_route"}, headers=dispatcher)
    assert r.status_code == 409


def test_a_busy_unit_cannot_take_a_second_incident(client):
    dispatcher, _ = phone(client, "dispatcher")
    unit(client)
    first = confirmed_incident(client)
    second = client.post(
        "/reports", json=report(position={"lat": 6.40}, client_id="pwa_far_away_witness")
    ).json()["incident_id"]
    assert first != second
    client.post(f"/incidents/{first}/assign", json={"unit_id": "amb-1"}, headers=dispatcher)
    r = client.post(f"/incidents/{second}/assign", json={"unit_id": "amb-1"}, headers=dispatcher)
    assert r.status_code == 409


def test_dismissing_frees_the_unit_and_is_final(client):
    dispatcher, _ = phone(client, "dispatcher")
    unit(client)
    inc = confirmed_incident(client)
    client.post(f"/incidents/{inc}/assign", json={"unit_id": "amb-1"}, headers=dispatcher)
    r = client.post(f"/incidents/{inc}/dismiss", headers=dispatcher)
    assert (r.status_code, r.json()["state"]) == (200, "dismissed")
    assert r.json()["timers"]["dismissed_at"]
    assert client.get("/units", headers=dispatcher).json()["units"][0]["available"] is True
    assert client.post(f"/incidents/{inc}/dismiss", headers=dispatcher).status_code == 200
    assert client.post(f"/incidents/{inc}/confirm", headers=dispatcher).status_code == 409
    # A new witness at the same place opens a new incident: a dismissed one is never joined.
    again = client.post("/reports", json=report(client_id="pwa_third_witness_00"))
    assert again.json()["incident_id"] != inc


def test_a_double_click_logs_one_event(client):
    dispatcher, _ = phone(client, "dispatcher")
    inc = client.post("/reports", json=report()).json()["incident_id"]
    for _ in range(2):
        assert client.post(f"/incidents/{inc}/confirm", headers=dispatcher).status_code == 200
    states = [e[0] for e in client.app.state.kinguard.store.events_of(inc)]
    assert states == ["reported", "confirmed"]


def test_assigning_a_reported_incident_confirms_it(client):
    dispatcher, _ = phone(client, "dispatcher")
    unit(client)
    inc = client.post("/reports", json=report()).json()["incident_id"]
    r = client.post(f"/incidents/{inc}/assign", json={"unit_id": "amb-1"}, headers=dispatcher)
    assert r.json()["timers"]["confirmed_at"] == r.json()["timers"]["assigned_at"]


# position updates --------------------------------------------------------------------------
def test_the_victims_phone_sends_positions_while_the_incident_is_open(client):
    dispatcher, _ = phone(client, "dispatcher")
    victim, _ = phone(client)
    inc = client.post("/reports", json=report(role="victim"), headers=victim).json()["incident_id"]
    moved = report(position={"lat": 6.3700, "lon": 2.4250, "accuracy_m": 8})["position"]
    r = client.post(f"/incidents/{inc}/positions", json=moved, headers=victim)
    assert r.status_code == 204, r.text
    last = client.get(f"/incidents/{inc}", headers=dispatcher).json()["last_position"]
    assert (last["lat"], last["lon"], last["accuracy_m"]) == (6.37, 2.425, 8)

    client.post(f"/incidents/{inc}/state", json={"state": "closed"}, headers=dispatcher)
    assert client.post(f"/incidents/{inc}/positions", json=moved, headers=victim).status_code == 404


def test_only_a_phone_that_reported_may_send_positions(client):
    victim, _ = phone(client)
    stranger, _ = phone(client)
    inc = client.post("/reports", json=report(), headers=victim).json()["incident_id"]
    position = report()["position"]
    assert (
        client.post(f"/incidents/{inc}/positions", json=position, headers=stranger).status_code
        == 404
    )
    assert client.post(f"/incidents/{inc}/positions", json=position).status_code == 401


def test_position_updates_are_rate_limited():
    client = make_client(positions_per_10_min_device=2)
    victim, _ = phone(client)
    inc = client.post("/reports", json=report(), headers=victim).json()["incident_id"]
    position = report()["position"]
    codes = [
        client.post(f"/incidents/{inc}/positions", json=position, headers=victim).status_code
        for _ in range(3)
    ]
    assert codes == [204, 204, 429]


# units -------------------------------------------------------------------------------------
def test_moving_a_unit_keeps_its_availability(client):
    dispatcher, _ = phone(client, "dispatcher")
    unit(client)
    inc = confirmed_incident(client)
    client.post(f"/incidents/{inc}/assign", json={"unit_id": "amb-1"}, headers=dispatcher)
    moved = unit(client, lat=6.36, lon=2.42)  # the simulator moves it, availability unsaid
    assert moved["available"] is False
    assert moved["position_at"] is not None
    r = client.put("/admin/units/amb-1", json={"name": "A", "lat": 6.3}, headers=ADMIN_H)
    assert r.status_code == 422
