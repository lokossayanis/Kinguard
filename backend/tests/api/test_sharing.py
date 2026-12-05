"""Case links for the trusted person (#24): signed, 72 h, opened without a device token."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.core.sharelinks import share_key, sign
from tests.api.conftest import item, make_client, pair
from tests.api.test_items import REVERSAL


def _case(client, headers) -> str:
    assert client.post("/items", json=item(REVERSAL), headers=headers).status_code == 202
    return client.get("/cases", headers=headers).json()["data"][0]["case_id"]


def _share(client, headers, case_id) -> dict:
    r = client.post(f"/cases/{case_id}/share", headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def test_the_link_opens_the_owners_case_without_a_token(client):
    headers = pair(client)
    case_id = _case(client, headers)
    link = _share(client, headers, case_id)
    assert link["path"] == f"/case/{link['token']}"

    r = client.get(f"/share/{link['token']}")  # no Authorization header
    assert r.status_code == 200, r.text
    shared = r.json()
    own = client.get(f"/cases/{case_id}", headers=headers).json()
    assert shared["case"] == own
    assert shared["time_zone"] == "Africa/Porto-Novo"
    expires = datetime.fromisoformat(shared["expires_at"])
    left = expires - datetime.now(UTC)
    assert timedelta(hours=71, minutes=59) < left <= timedelta(hours=72)
    assert "renvoie" not in r.text  # enums only, never the message


def test_only_the_owner_can_share_a_case(client):
    mine, theirs = pair(client, "Awa"), pair(client, "Koffi")
    case_id = _case(client, mine)
    assert client.post(f"/cases/{case_id}/share", headers=theirs).status_code == 404
    assert client.post(f"/cases/{case_id}/share").status_code == 401


def test_forged_or_altered_links_are_404(client):
    headers = pair(client)
    token = _share(client, headers, _case(client, headers))["token"]
    version, payload, mac = token.split(".")
    other_key = share_key(b"another-secret-another-secret-00000")
    forged = sign(other_key, "case_x", "usr_x", datetime.now(UTC) + timedelta(hours=1))
    for bad in (
        f"{version}.{payload}.{mac[:-2]}AA",
        f"v2.{payload}.{mac}",
        f"{version}.{payload}x.{mac}",
        forged,
        "nothing",
        "a" * 600,
    ):
        r = client.get(f"/share/{bad}")
        assert r.status_code == 404, bad
        assert r.json()["error"]["code"] == "not_found"


def test_an_expired_link_is_410():
    client = make_client()
    headers = pair(client)
    case_id = _case(client, headers)
    state = client.app.state.kinguard
    (user_id,) = {d.user_id for d in state.store._devices.values()}
    past = datetime.now(UTC) - timedelta(seconds=1)
    r = client.get(f"/share/{sign(state.share_key, case_id, user_id, past)}")
    assert r.status_code == 410
    assert r.json()["error"]["code"] == "link_expired"


def test_wrong_links_are_rate_limited_per_ip():
    client = make_client(share_failures_per_10_min=3)
    for _ in range(3):
        assert client.get("/share/v1.x.y").status_code == 404
    r = client.get("/share/v1.x.y")
    assert r.status_code == 429
    assert int(r.headers["Retry-After"]) > 0


def test_a_link_follows_a_later_merge():
    client = make_client()
    headers = pair(client)
    first = _case(client, headers)
    token = _share(client, headers, first)["token"]
    store = client.app.state.kinguard.store
    unrelated = item(
        "Bonjour, nouvelle offre", sender={"name": None, "number": "+229 01 97 00 00 01"}
    )
    other = client.post("/items", json=unrelated, headers=headers)
    assert other.status_code == 202
    second = next(c for c in store.cases.cases if c != first)
    store.cases.cases[first].merged_into = second
    assert client.get(f"/share/{token}").json()["case"]["case_id"] == second
