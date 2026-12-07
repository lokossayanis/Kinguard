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
    from app.incidents.fusion import FusionParams
    from app.store import Incident, Position, Report

    at = datetime.now(UTC)
    report = Report(
        id="", reporter_key="web:race", client_report_id="22222222-2222-2222-2222-222222222222",
        type="fire", role="witness", position=Position(6.37, 2.43, 20, "gps", at), received_at=at,
    )  # fmt: skip
    incident = Incident("", "fire", "reported", 6.37, 2.43, 20, 0.0, at, at)

    def send(_):
        return store.record_report(
            replace(report, id=new_id("rep")), replace(incident, id=new_id("inc")), FusionParams()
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


def test_witnesses_arriving_together_open_one_incident(store, monkeypatch):
    """Eight witnesses of one crash at the same instant: one incident, confirmed once."""
    import time
    from concurrent.futures import ThreadPoolExecutor
    from datetime import UTC, datetime

    import app.store.postgres as pg
    from app.core.security import new_id
    from app.incidents.fusion import FusionParams
    from app.store import Incident, Position, Report

    real_fuse = pg.fuse

    def slow_fuse(*args, **kwargs):
        time.sleep(0.05)  # make the transactions overlap: without the lock, this test fails
        return real_fuse(*args, **kwargs)

    monkeypatch.setattr(pg, "fuse", slow_fuse)

    at = datetime.now(UTC)

    def send(i):
        lat, lon = 6.3654 + i * 0.00005, 2.4183  # spread over ~40 m
        report = Report(
            id=new_id("rep"), reporter_key=f"web:witness{i}",
            client_report_id=f"33333333-3333-3333-3333-33333333333{i}", type="road_crash",
            role="witness", position=Position(lat, lon, 15, "gps", at), received_at=at,
        )  # fmt: skip
        incident = Incident(new_id("inc"), "road_crash", "reported", lat, lon, 15, 0.0, at, at)
        return store.record_report(report, incident, FusionParams())

    with ThreadPoolExecutor(8) as pool:
        outcomes = list(pool.map(send, range(8)))

    assert len({o.incident.id for o in outcomes}) == 1
    assert sorted(o.confirmations for o in outcomes) == list(range(1, 9))
    states = [s for s, _, _ in store.events_of(outcomes[0].incident.id)]
    assert states == ["reported", "confirmed"]


def test_haversine_stays_within_one_percent_of_postgis(store):
    from app.incidents.fusion import distance_m

    pairs = [((6.3654, 2.4183), (6.3731, 2.4317)), ((6.3654, 2.4183), (6.3654 + 0.00135, 2.4183))]
    with store.pool.connection() as conn:
        for (lat1, lon1), (lat2, lon2) in pairs:
            (exact,) = conn.execute(
                "select extensions.st_distance("
                "extensions.st_setsrid(extensions.st_makepoint(%s, %s), 4326)::extensions.geography, "
                "extensions.st_setsrid(extensions.st_makepoint(%s, %s), 4326)::extensions.geography)",
                (lon1, lat1, lon2, lat2),
            ).fetchone()
            assert distance_m(lat1, lon1, lat2, lon2) == pytest.approx(exact, rel=0.01)


def test_fusion_never_writes_back_a_state_the_dispatcher_moved(store, monkeypatch):
    """A witness is being fused while the dispatcher assigns the same incident: the
    incident must end up assigned, not back to confirmed."""
    import threading
    import time
    import uuid
    from datetime import UTC, datetime

    import app.store.postgres as pg
    from app.core.security import new_id
    from app.incidents.fusion import FusionParams
    from app.incidents.states import Assign
    from app.store import Incident, Position, Report
    from app.store.models import Unit

    at = datetime.now(UTC)
    params = FusionParams()

    def send(key):
        report = Report(
            id=new_id("rep"), reporter_key=key, client_report_id=str(uuid.uuid4()),
            type="road_crash", role="witness", position=Position(6.3654, 2.4183, 15, "gps", at),
            received_at=at,
        )  # fmt: skip
        fresh = Incident(new_id("inc"), "road_crash", "reported", 6.3654, 2.4183, 15, 0.0, at, at)
        return store.record_report(report, fresh, params)

    send("web:a")
    inc = send("web:b").incident
    assert inc.state == "confirmed"
    store.upsert_unit(Unit("amb-1", "Ambulance 1"))

    real_fuse = pg.fuse
    fusing = threading.Event()

    def slow_fuse(*args, **kwargs):
        fusing.set()
        time.sleep(0.2)  # the dispatcher acts meanwhile
        return real_fuse(*args, **kwargs)

    monkeypatch.setattr(pg, "fuse", slow_fuse)
    witness = threading.Thread(target=send, args=("web:c",))
    witness.start()
    fusing.wait(2)
    store.apply(inc.id, Assign("amb-1"), datetime.now(UTC), None)
    witness.join()

    assert store.get_incident(inc.id).state == "assigned"
    assert [s for s, _, _ in store.events_of(inc.id)] == ["reported", "confirmed", "assigned"]
