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


def test_concurrent_retries_store_one_report(store):
    """The offline queue and the SMS fallback can deliver the same report at once."""
    from concurrent.futures import ThreadPoolExecutor
    from dataclasses import replace
    from datetime import UTC, datetime

    from app.core.security import new_id
    from app.store import Incident, Position, Report

    at = datetime.now(UTC)
    report = Report(
        id="", reporter_key="web:race", client_report_id="22222222-2222-2222-2222-222222222222",
        type="fire", role="witness", position=Position(6.37, 2.43, 20, "gps", at), received_at=at,
    )  # fmt: skip
    incident = Incident("", "fire", "reported", 6.37, 2.43, 20, 0.0, at, at)

    def send(_):
        return store.record_report(
            replace(report, id=new_id("rep")), replace(incident, id=new_id("inc"))
        )

    with ThreadPoolExecutor(8) as pool:
        outcomes = list(pool.map(send, range(8)))

    assert len({o.report_id for o in outcomes}) == 1
    assert sum(o.created for o in outcomes) == 1
    with store.pool.connection() as conn:
        counts = conn.execute(
            "select (select count(*) from reports), (select count(*) from incidents), "
            "(select count(*) from incident_events)"
        ).fetchone()
    assert counts == (1, 1, 1)  # the losers' incidents were rolled back with them
