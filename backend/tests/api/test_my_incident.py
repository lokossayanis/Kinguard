"""GET /devices/me/incidents/{id}: the reporting phone follows its incident, nobody else."""

from __future__ import annotations

from tests.api.conftest import pair
from tests.api.test_dispatch import phone, unit
from tests.api.test_reports import report


def test_the_reporting_phone_follows_its_incident(client):
    me = pair(client, "Kofi")
    inc = client.post("/reports", json=report(role="victim", client_id=None), headers=me).json()[
        "incident_id"
    ]
    r = client.get(f"/devices/me/incidents/{inc}", headers=me)
    assert r.status_code == 200, r.text
    assert r.json() == {"state": "reported", "confirmations": 1, "unit_name": None, "eta_at": None}

    client.post("/reports", json=report(client_id="pwa_second_witness"))
    dispatcher, _ = phone(client, "dispatcher")
    unit(client)
    client.post(f"/incidents/{inc}/assign", json={"unit_id": "amb-1"}, headers=dispatcher)
    body = client.get(f"/devices/me/incidents/{inc}", headers=me).json()
    assert body == {"state": "assigned", "confirmations": 2, "unit_name": "Ambulance 1",
                    "eta_at": None}  # fmt: skip


def test_another_phone_or_an_unknown_id_gets_404(client):
    me = pair(client, "Kofi")
    inc = client.post("/reports", json=report(client_id=None), headers=me).json()["incident_id"]
    other = pair(client, "Ama")
    for headers, incident in ((other, inc), (me, "inc_0000000000000000")):
        r = client.get(f"/devices/me/incidents/{incident}", headers=headers)
        assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")
    assert client.get(f"/devices/me/incidents/{inc}").status_code == 401
    assert client.get("/devices/me/incidents/not-an-id", headers=me).status_code == 422
