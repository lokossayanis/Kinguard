"""Pairing and device tokens: refusals first."""

from __future__ import annotations

from tests.api.conftest import ADMIN, DEVICE, SETTINGS, issue_code, make_client, pair


def test_admin_routes_do_not_exist_without_an_admin_token():
    client = make_client(admin_token=None)
    r = client.post("/admin/pairing-codes", json={"name": "Awa"}, headers={"X-Admin-Token": "x"})
    assert r.status_code == 404


def test_admin_route_refuses_a_wrong_or_missing_token(client):
    assert client.post("/admin/pairing-codes", json={"name": "A"}).status_code == 401
    r = client.post("/admin/pairing-codes", json={"name": "A"}, headers={"X-Admin-Token": "nope"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "unauthorized"


def test_a_code_works_once(client):
    code = issue_code(client)["code"]
    first = client.post("/pair", json={"code": code, "device": DEVICE})
    assert first.status_code == 201
    body = first.json()
    assert body["device_token"].startswith("kgd_") and len(body["device_token"]) >= 43
    assert body["account_name"] == "Awa"
    again = client.post("/pair", json={"code": code, "device": DEVICE})
    assert again.status_code == 400
    assert again.json()["error"]["code"] == "invalid_code"


def test_an_expired_code_is_refused():
    client = make_client(pairing_code_minutes=1)
    state = client.app.state.kinguard
    code = issue_code(client)["code"]
    user_id, expires = state.store._codes[code]
    state.store._codes[code] = (user_id, expires.replace(year=2000))
    r = client.post("/pair", json={"code": code, "device": DEVICE})
    assert r.json()["error"]["code"] == "invalid_code"


def test_wrong_codes_are_rate_limited_per_ip():
    client = make_client(pair_failures_per_10_min=3)
    for _ in range(3):
        assert client.post("/pair", json={"code": "000000", "device": DEVICE}).status_code == 400
    r = client.post("/pair", json={"code": "000000", "device": DEVICE})
    assert r.status_code == 429
    assert int(r.headers["Retry-After"]) > 0
    # Even a valid code waits: otherwise the limit would only slow down the guessing.
    code = issue_code(client)["code"]
    assert client.post("/pair", json={"code": code, "device": DEVICE}).status_code == 429


def test_only_a_hash_of_the_token_is_stored():
    client = make_client()
    headers = pair(client)
    token = headers["Authorization"].removeprefix("Bearer ")
    devices = client.app.state.kinguard.store._devices.values()
    assert all(token not in repr(d) for d in devices)


def test_a_revoked_token_stops_working(client):
    headers = pair(client)
    assert client.put("/devices/me/settings", json=SETTINGS, headers=headers).status_code == 200
    assert client.delete("/devices/me", headers=headers).status_code == 204
    r = client.put("/devices/me/settings", json=SETTINGS, headers=headers)
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "unauthorized"


def test_bad_tokens_get_the_same_answer(client):
    answers = {
        client.put("/devices/me/settings", json=SETTINGS, headers=h).json()["error"]["message"]
        for h in (
            {},
            {"Authorization": "Basic abc"},
            {"Authorization": "Bearer kgd_unknown"},
            {"Authorization": "Bearer something-else"},
        )
    }
    assert len(answers) == 1


def test_a_second_phone_joins_the_same_account(client):
    first = issue_code(client, "Awa")
    client.post("/pair", json={"code": first["code"], "device": DEVICE})
    second = issue_code(client, "Awa", user_id=first["user_id"])
    assert second["user_id"] == first["user_id"]
    r = client.post(
        "/admin/pairing-codes", json={"name": "X", "user_id": "usr_404"},
        headers={"X-Admin-Token": ADMIN},
    )  # fmt: skip
    assert r.status_code == 404
