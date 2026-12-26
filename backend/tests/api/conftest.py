"""Test client on the real router and an in-memory (or Postgres) store."""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.state import build_state

ADMIN = "admin-token-for-tests-0123456789"


def make_settings(**overrides) -> Settings:
    values = {
        "env": "test",
        "secret_key": "s" * 40,
        "admin_token": ADMIN,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def make_client(store=None, **overrides) -> TestClient:
    settings = make_settings(**overrides)
    app = create_app(settings, build_state(settings, store=store))
    return TestClient(app, raise_server_exceptions=False)


# Postgres tests run when this points at a database with backend/migrations applied
# (CI does it; locally see backend/README.md). The tables are emptied before each test.
PG_URL = os.environ.get("KINGUARD_TEST_DATABASE_URL")
TABLES = (
    "users, pairing_codes, devices, incidents, incident_events, reports, units, facilities, "
    "incident_positions, responders, responder_alerts"
)


def pg_store():
    from app.store.postgres import PostgresStore

    store = PostgresStore(PG_URL, max_size=4)
    with store.pool.connection() as conn:
        conn.execute(f"truncate {TABLES} restart identity cascade")
    return store


@pytest.fixture(
    params=[
        "memory",
        pytest.param("postgres", marks=pytest.mark.skipif(not PG_URL, reason="no test database")),
    ]
)
def client(request):
    if request.param == "memory":
        yield make_client()
        return
    store = pg_store()
    yield make_client(store=store)
    store.close()


def issue_code(client: TestClient, name: str = "Awa", user_id: str | None = None) -> dict:
    body = {"name": name} | ({"user_id": user_id} if user_id else {})
    r = client.post("/admin/pairing-codes", json=body, headers={"X-Admin-Token": ADMIN})
    assert r.status_code == 201, r.text
    return r.json()


DEVICE = {"model": "TECNO Spark 20", "os_version": 34, "app_version": "0.1.0", "locale": "fr-BJ"}


def pair(client: TestClient, name: str = "Awa") -> dict[str, str]:
    """Pair a new phone for a new account; returns auth headers (plus ids)."""
    code = issue_code(client, name)
    r = client.post("/pair", json={"code": code["code"], "device": DEVICE})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['device_token']}"}


SETTINGS = {
    "country": "BJ",
    "language": "fr",
    "trusted_person": {"name": "Awa", "phone": "+2290197000001"},
}
