"""Postgres-only checks: nothing readable is stored, and the case engine gives the same
cases on Postgres as in memory (Darel's scenarios). Skipped without a test database."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.cases.engine import CaseEngine
from app.cases.repository import InMemoryCaseRepository
from app.pipeline import shared_domain_hashes
from app.store.pg_cases import PgCaseRepository
from tests.api.conftest import PG_URL, item, make_client, pair, pg_store
from tests.scenarios import INVESTMENT, SECRET, SEND_IT_BACK, TASK_SCAM, incoming

pytestmark = pytest.mark.skipif(not PG_URL, reason="no test database")

REVERSAL = "Pardon j'ai envoyé 50.000F sur ton numéro par erreur, c'est pour l'hôpital, renvoie"
T0 = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
SHARED = shared_domain_hashes(SECRET)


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


def test_nothing_readable_is_stored(store):
    client = make_client(store=store)
    headers = pair(client)
    token = headers["Authorization"].removeprefix("Bearer ")
    body = item(REVERSAL)
    body["conversation"]["is_group"], body["conversation"]["title"] = True, "Crypto Gains VIP"
    assert client.post("/items", json=body, headers=headers).status_code == 202
    rows = dump(store)
    for secret in ("hôpital", "par erreur", "Crypto Gains", "66 00 00 00", "2290166000000", token):
        assert secret not in rows


def test_an_expired_code_is_refused(store):
    client = make_client(store=store)
    code = client.post(
        "/admin/pairing-codes", json={"name": "A"},
        headers={"X-Admin-Token": "admin-token-for-tests-0123456789"},
    ).json()["code"]  # fmt: skip
    with store.pool.connection() as conn:
        conn.execute("update pairing_codes set expires_at = now() - interval '1 minute'")
    from tests.api.conftest import DEVICE

    r = client.post("/pair", json={"code": code, "device": DEVICE})
    assert r.json()["error"]["code"] == "invalid_code"


def feed(engine_for, rows, user, start, prefix):
    results = []
    for i, row in enumerate(rows, start=1):
        it = incoming(user, i, row, start + i * timedelta(minutes=7), prefix=prefix)
        results.append(engine_for().ingest(it))
    return results


@pytest.mark.parametrize("rows", [TASK_SCAM, SEND_IT_BACK, INVESTMENT])
def test_cases_are_the_same_on_postgres_and_in_memory(store, rows):
    memory = CaseEngine(InMemoryCaseRepository(), shared_domain_hashes=SHARED)
    expected = feed(lambda: memory, rows, "u1", T0, "m")

    with store.pool.connection() as conn:
        conn.execute("insert into users (id, name) values ('u1', 'Awa')")

    def pg_engine():
        class Once:
            def ingest(self, it):
                with store.pool.connection() as conn, conn.transaction():
                    return CaseEngine(PgCaseRepository(conn), shared_domain_hashes=SHARED).ingest(
                        it
                    )

        return Once()

    got = feed(pg_engine, rows, "u1", T0, "p")
    for e, g in zip(expected, got, strict=True):
        assert g.state == e.state  # stage, level, risk, signals, facts, channels, turns...
        assert [x.kind for x in g.links] == [x.kind for x in e.links]
        assert [x.kind for x in g.events] == [x.kind for x in e.events]
    assert len({r.case_id for r in got}) == len({r.case_id for r in expected})


def test_a_merge_replays_the_items_stored_in_postgres(store):
    """Two cases joined by a later item: the replay reads every item back from Postgres."""
    client = make_client(store=store)
    headers = pair(client)
    first = item("Bonjour, je suis le coach. Contacte +229 01 61 00 00 00", minutes=0)
    first["sender"] = {"name": "Coach", "number": None}
    second = item("Wallet: 0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed", minutes=5)
    second["sender"] = {"name": "Inconnu", "number": None}
    both = item(
        "Envoie au +229 01 61 00 00 00 ou au 0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed, renvoie",
        minutes=10,
    )
    both["sender"] = {"name": "Autre", "number": None}
    for body in (first, second, both):
        assert client.post("/items", json=body, headers=headers).status_code == 202
    cases = client.get("/cases", headers=headers).json()
    assert cases["meta"]["total"] == 1
    detail = client.get(f"/cases/{cases['data'][0]['case_id']}", headers=headers).json()
    assert len(detail["timeline"]) == 3
    assert any(e["kind"] == "merged" for e in detail["events"])
