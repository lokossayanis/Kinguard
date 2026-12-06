"""Postgres-only checks. Skipped without a test database."""

from __future__ import annotations

import pytest

from tests.api.conftest import ADMIN, DEVICE, PG_URL, SETTINGS, make_client, pair, pg_store

pytestmark = pytest.mark.skipif(not PG_URL, reason="no test database")


@pytest.fixture
def store():
    s = pg_store()
    yield s
    s.close()


def dump(store) -> str:
    """Every row of every table, as text."""
    with store.pool.connection() as conn:
        tables = [
            r[0]
            for r in conn.execute("select tablename from pg_tables where schemaname = 'public'")
        ]
        return "\n".join(str(conn.execute(f"select * from {t}").fetchall()) for t in tables)


def test_the_device_token_is_never_stored(store):
    client = make_client(store=store)
    headers = pair(client)
    token = headers["Authorization"].removeprefix("Bearer ")
    assert client.put("/devices/me/settings", json=SETTINGS, headers=headers).status_code == 200
    assert token not in dump(store)


def test_settings_round_trip(store):
    client = make_client(store=store)
    headers = pair(client)
    assert client.put("/devices/me/settings", json=SETTINGS, headers=headers).status_code == 200
    with store.pool.connection() as conn:
        row = conn.execute("select trusted_name, trusted_phone from users").fetchone()
    assert row == ("Awa", "+2290197000001")


def test_an_expired_code_is_refused(store):
    client = make_client(store=store)
    code = client.post(
        "/admin/pairing-codes", json={"name": "A"}, headers={"X-Admin-Token": ADMIN}
    ).json()["code"]
    with store.pool.connection() as conn:
        conn.execute("update pairing_codes set expires_at = now() - interval '1 minute'")
    r = client.post("/pair", json={"code": code, "device": DEVICE})
    assert r.json()["error"]["code"] == "invalid_code"
