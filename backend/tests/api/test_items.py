"""POST /items, PUT /devices/me/settings, and the cases an owner can read."""

from __future__ import annotations

from tests.api.conftest import item, make_client, pair

REVERSAL = "Pardon j'ai envoyé 50.000F sur ton numéro par erreur, renvoie vite stp"


def test_items_need_a_device_token(client):
    r = client.post("/items", json=item("Bonjour"))
    assert r.status_code == 401


def test_an_item_creates_a_case_with_a_stage(client):
    headers = pair(client)
    r = client.post("/items", json=item(REVERSAL), headers=headers)
    assert r.status_code == 202
    assert r.json()["duplicate"] is False
    cases = client.get("/cases", headers=headers).json()
    assert cases["meta"]["total"] == 1
    case = cases["data"][0]
    assert case["stage"] == "payment"
    assert case["channels"] == ["whatsapp_notification"]


def test_the_same_item_twice_is_stored_once(client):
    headers = pair(client)
    body = item("Bonjour")
    first = client.post(
        "/items", json=body, headers=headers | {"Idempotency-Key": body["client_item_id"]}
    )
    again = client.post("/items", json=body, headers=headers)
    assert again.status_code == 202
    assert again.json() == {"item_id": first.json()["item_id"], "duplicate": True}
    assert client.get("/cases", headers=headers).json()["data"][0]["items"] == 1


def test_idempotency_key_must_match_the_item(client):
    headers = pair(client)
    r = client.post(
        "/items", json=item("Bonjour"), headers=headers | {"Idempotency-Key": "other-key-1"}
    )
    assert r.status_code == 422


def test_too_long_text_is_413_and_bad_fields_are_422_without_echo(client):
    headers = pair(client)
    assert client.post("/items", json=item("a" * 4001), headers=headers).status_code == 413
    secret_text = "mon code PIN est 4321"
    r = client.post("/items", json=item(secret_text, channel="email"), headers=headers)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_payload"
    assert "channel" in r.json()["error"]["message"]
    assert secret_text not in r.text


def test_items_are_rate_limited_per_device():
    client = make_client(items_per_minute=2)
    headers = pair(client)
    codes = [
        client.post("/items", json=item("Bonjour"), headers=headers).status_code for _ in range(3)
    ]
    assert codes == [202, 202, 429]
    other = pair(client, "Koffi")  # another device has its own budget
    assert client.post("/items", json=item("Bonjour"), headers=other).status_code == 202


def test_no_message_text_is_kept_anywhere():
    client = make_client()
    headers = pair(client)
    client.post("/items", json=item(REVERSAL), headers=headers)
    store = client.app.state.kinguard.store
    dump = repr(vars(store)) + repr(vars(store.cases))
    assert "hôpital" not in dump and "par erreur" not in dump
    assert "66 00 00 00" not in dump and "2290166000000" not in dump


def test_one_number_on_sms_then_whatsapp_is_one_case(client):
    headers = pair(client)
    sms = item("Vous avez gagné, rappelez le +229 01 66 00 00 00", channel="sms", minutes=0)
    sms["sender"] = {"name": "PROMO", "number": None}
    wa = item(REVERSAL, minutes=5)
    for body in (sms, wa):
        assert client.post("/items", json=body, headers=headers).status_code == 202
    cases = client.get("/cases", headers=headers).json()["data"]
    assert len(cases) == 1
    detail = client.get(f"/cases/{cases[0]['case_id']}", headers=headers).json()
    assert [t["channel"] for t in detail["timeline"]] == ["sms", "whatsapp_notification"]
    assert "phone" in detail["timeline"][1]["linked_by"]
    assert detail["stage"] == "payment"


def test_another_account_cannot_read_my_cases(client):
    mine, theirs = pair(client, "Awa"), pair(client, "Koffi")
    client.post("/items", json=item(REVERSAL), headers=mine)
    case_id = client.get("/cases", headers=mine).json()["data"][0]["case_id"]
    assert client.get("/cases", headers=theirs).json()["meta"]["total"] == 0
    r = client.get(f"/cases/{case_id}", headers=theirs)
    assert r.status_code == 404  # 404, not 403: do not confirm the case exists
    assert client.get("/cases/case-999", headers=mine).status_code == 404


def test_settings_are_validated_and_pause_skips_analysis(client):
    headers = pair(client)
    good = {
        "country": "BJ",
        "language": "fr",
        "trusted_person": {"name": "Awa", "phone": "+2290196000000"},
        "paused": True,
        "monitored_apps": ["whatsapp", "sms"],
    }
    assert client.put("/devices/me/settings", json=good, headers=headers).status_code == 200
    bad_phone = good | {"trusted_person": {"name": "Awa", "phone": "+2290000"}}
    assert client.put("/devices/me/settings", json=bad_phone, headers=headers).status_code == 422
    assert (
        client.put(
            "/devices/me/settings", json=good | {"language": "de"}, headers=headers
        ).status_code
        == 422
    )
    client.post("/items", json=item(REVERSAL), headers=headers)
    assert client.get("/cases", headers=headers).json()["meta"]["total"] == 0


def test_manual_share_is_analyzed_as_the_declared_channel(client):
    headers = pair(client)
    body = item(REVERSAL, channel="manual_share", source_app="sms", conversation=None)
    assert client.post("/items", json=body, headers=headers).status_code == 202
    assert client.get("/cases", headers=headers).json()["data"][0]["channels"] == ["sms"]
