"""GET /fleet/incidents (#65): a fleet console reads its fleet's incidents, and nothing else."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from app.incidents.fleet import medians
from app.incidents.schemas import Delays, FleetIncident
from tests.api.conftest import ADMIN, DEVICE, issue_code
from tests.api.test_dispatch import phone, unit
from tests.api.test_reports import report

ADMIN_H = {"X-Admin-Token": ADMIN}
FAR = {"lat": 6.4012, "lon": 2.3456}  # well outside the fusion radius of the default report


def _pair(client, name: str, user_id: str | None = None) -> tuple[dict[str, str], str, str]:
    code = issue_code(client, name, user_id)
    body = client.post("/pair", json={"code": code["code"], "device": DEVICE}).json()
    return {"Authorization": f"Bearer {body['device_token']}"}, body["device_id"], code["user_id"]


def fleet_console(client, name: str = "Flotte test") -> tuple[dict[str, str], str]:
    """A buyer console on a new account: (auth headers, account id)."""
    headers, device_id, user_id = _pair(client, name)
    r = client.put(f"/admin/devices/{device_id}/role", json={"role": "buyer"}, headers=ADMIN_H)
    assert r.status_code == 204, r.text
    return headers, user_id


def driver(client, user_id: str) -> dict[str, str]:
    """A phone paired on the fleet's account."""
    return _pair(client, "Driver", user_id)[0]


def today() -> str:
    return datetime.now(UTC).date().isoformat()


def get_fleet(client, headers, start: str | None = None, end: str | None = None):
    return client.get(
        "/fleet/incidents", params={"from": start or today(), "to": end or today()},
        headers=headers,
    )  # fmt: skip


# who may read it ---------------------------------------------------------------------------
def test_the_fleet_view_is_for_buyer_consoles_only(client):
    assert get_fleet(client, {}).status_code == 401
    for role in (None, "partner", "dispatcher"):
        headers, _ = phone(client, role)
        r = get_fleet(client, headers)
        assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")
    console, _ = fleet_console(client)
    assert get_fleet(client, console).status_code == 200


def test_the_period_is_checked(client):
    console, _ = fleet_console(client)
    day = date.fromisoformat(today())
    bad = [
        {"from": today()},
        {"from": "2026-13-01", "to": today()},
        {"from": today(), "to": (day - timedelta(days=1)).isoformat()},
        {"from": (day - timedelta(days=367)).isoformat(), "to": today()},
    ]
    for params in bad:
        r = client.get("/fleet/incidents", params=params, headers=console)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "invalid_payload"), params
    year = (day - timedelta(days=366)).isoformat()
    assert get_fleet(client, console, year, today()).status_code == 200


# what it shows -----------------------------------------------------------------------------
def test_incidents_of_the_fleet_with_involvement_and_delays(client):
    console, fleet_id = fleet_console(client, "Gozem test")
    awa, kofi = driver(client, fleet_id), driver(client, fleet_id)
    dispatcher, _ = phone(client, "dispatcher")
    crew, _ = phone(client, "responder")
    unit(client)

    # A crash: Awa witnesses it, Kofi is the victim, a passer-by confirms it from the web.
    crash = client.post("/reports", json=report(client_id=None), headers=awa).json()["incident_id"]
    client.post("/reports", json=report(client_id=None, role="victim"), headers=kofi)
    client.post("/reports", json=report(client_id="pwa_passer_by_0001"))
    client.post(f"/incidents/{crash}/assign", json={"unit_id": "amb-1"}, headers=dispatcher)
    client.post(f"/incidents/{crash}/state", json={"state": "arrived"}, headers=crew)
    # Elsewhere, Kofi sends an SOS that nobody confirms.
    sos = client.post(
        "/reports", json=report(client_id=None, role="victim", position=FAR), headers=kofi
    ).json()["incident_id"]
    # An incident without the fleet, and one reported by the console itself: not shown.
    client.post("/reports", json=report(client_id="pwa_stranger_00001", position={"lat": 6.45}))
    client.post("/reports", json=report(client_id=None, position={"lat": 6.5}), headers=console)

    r = get_fleet(client, console)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["fleet"] == {"name": "Gozem test", "devices": 2}
    assert body["period"] == {"from": today(), "to": today()}
    by_id = {i["id"]: i for i in body["incidents"]}
    assert set(by_id) == {crash, sos}
    assert [i["id"] for i in body["incidents"]] == [sos, crash]  # most recent first

    c = by_id[crash]
    assert set(c) == {"id", "type", "state", "opened_at", "involvement", "fleet_reporters",
                      "delays"}  # fmt: skip
    assert (c["type"], c["state"], c["involvement"], c["fleet_reporters"]) == (
        "road_crash", "arrived", "both", 2,
    )  # fmt: skip
    assert all(v is not None and v >= 0 for v in c["delays"].values())
    s = by_id[sos]
    assert (s["state"], s["involvement"], s["fleet_reporters"]) == ("reported", "victim", 1)
    assert s["delays"] == {"to_confirm_s": None, "to_assign_s": None, "to_arrive_s": None}
    assert body["medians"] == c["delays"]  # only the crash reached each step

    # Nothing identifies a reporter or a place.
    text = r.text
    for secret in ("dev_", "lat", "lon", "landmark", "Carrefour"):
        assert secret not in text


def test_a_witness_only_and_another_fleet(client):
    console, fleet_id = fleet_console(client)
    other_console, other_id = fleet_console(client, "Autre flotte")
    awa, ama = driver(client, fleet_id), driver(client, other_id)
    inc = client.post("/reports", json=report(client_id=None), headers=awa).json()["incident_id"]

    mine = get_fleet(client, console).json()["incidents"]
    assert [(i["id"], i["involvement"], i["fleet_reporters"]) for i in mine] == [
        (inc, "witness", 1)
    ]
    assert get_fleet(client, other_console).json()["incidents"] == []
    # Ama joins the same crash: each fleet sees it, as its own driver's report.
    client.post("/reports", json=report(client_id=None), headers=ama)
    theirs = get_fleet(client, other_console).json()["incidents"]
    assert [(i["id"], i["fleet_reporters"]) for i in theirs] == [(inc, 1)]


def test_a_driver_who_left_still_counts_for_past_incidents(client):
    console, fleet_id = fleet_console(client)
    awa = driver(client, fleet_id)
    inc = client.post("/reports", json=report(client_id=None), headers=awa).json()["incident_id"]
    assert client.delete("/devices/me", headers=awa).status_code == 204

    body = get_fleet(client, console).json()
    assert body["fleet"]["devices"] == 0
    assert [i["id"] for i in body["incidents"]] == [inc]


def test_the_period_bounds_the_incidents(client):
    console, fleet_id = fleet_console(client)
    awa = driver(client, fleet_id)
    client.post("/reports", json=report(client_id=None), headers=awa)
    day = date.fromisoformat(today())
    past = get_fleet(client, console, (day - timedelta(days=30)).isoformat(),
                     (day - timedelta(days=1)).isoformat())  # fmt: skip
    assert past.status_code == 200
    assert past.json()["incidents"] == []
    assert past.json()["medians"] == {"to_confirm_s": None, "to_assign_s": None,
                                      "to_arrive_s": None}  # fmt: skip


# medians -----------------------------------------------------------------------------------
def _with(confirm, assign=None, arrive=None) -> FleetIncident:
    return FleetIncident(
        id="inc_0000000000000000", type="road_crash", state="closed",
        opened_at=datetime(2026, 12, 1, tzinfo=UTC), involvement="witness", fleet_reporters=1,
        delays=Delays(to_confirm_s=confirm, to_assign_s=assign, to_arrive_s=arrive),
    )  # fmt: skip


def test_medians_skip_the_steps_an_incident_never_reached():
    out = medians([_with(10, 100, 1000), _with(20, 300), _with(60), _with(None)])
    assert out == Delays(to_confirm_s=20, to_assign_s=200, to_arrive_s=1000)
    assert medians([]) == Delays()
