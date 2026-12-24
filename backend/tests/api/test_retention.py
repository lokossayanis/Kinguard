"""Retention (#73): what is deleted after 30 days, what stays, and what the logs say."""

from __future__ import annotations

import logging
import time
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from app.core import accesslog
from app.incidents import retention
from app.store.models import Purged
from tests.api.conftest import issue_code, make_client, make_settings, pair
from tests.api.test_dispatch import phone, unit
from tests.api.test_reports import report

DAY = timedelta(days=1)


def in_days(days: float) -> datetime:
    return datetime.now(UTC) + timedelta(days=days)


def closed_incident(client) -> str:
    """A victim reports from a paired phone, sends a position, and the incident is closed."""
    victim = pair(client)
    dispatcher, _ = phone(client, "dispatcher")
    unit(client)
    inc = client.post("/reports", json=report(role="victim"), headers=victim).json()["incident_id"]
    r = client.post(f"/incidents/{inc}/positions", json=report()["position"], headers=victim)
    assert r.status_code == 204
    client.post(f"/incidents/{inc}/assign", json={"unit_id": "amb-1"}, headers=dispatcher)
    for step in ("en_route", "arrived", "closed"):
        client.post(f"/incidents/{inc}/state", json={"state": step}, headers=dispatcher)
    return inc


def test_nothing_is_deleted_before_thirty_days(client):
    state = client.app.state.kinguard
    inc = closed_incident(client)
    before = state.store.incident_detail(inc)
    assert retention.purge(state, in_days(29.9)) == Purged()
    assert state.store.incident_detail(inc) == before


def test_after_thirty_days_only_the_delays_are_left(client):
    state = client.app.state.kinguard
    inc = closed_incident(client)
    before = state.store.incident_detail(inc)
    assert retention.purge(state, in_days(30.1)) == Purged(reports=1, positions=1, blurred=1)

    after = state.store.incident_detail(inc)
    assert (after.reports, after.last_position) == ([], None)
    # About 1 km around, and the radius says so.
    assert (after.incident.lat, after.incident.lon) == (6.37, 2.42)
    assert after.incident.radius_m == 800
    # Who did what is forgotten, when it happened is not: the delays stay the same.
    assert all(e.device_id is None for e in after.events)
    assert [(e.state, e.at) for e in after.events] == [(e.state, e.at) for e in before.events]
    assert after.incident.state == "closed"
    dispatcher, _ = phone(client, "dispatcher")
    out = client.get(f"/incidents/{inc}", headers=dispatcher)
    assert out.status_code == 200
    assert out.json()["delays"]["to_arrive_s"] is not None

    assert retention.purge(state, in_days(31)) == Purged()  # twice removes nothing more


def test_a_recent_incident_is_untouched_by_the_purge_of_an_old_one(client):
    state = client.app.state.kinguard
    old = client.post("/reports", json=report()).json()["incident_id"]
    # Same store, a purge dated so that only reports before "now" are old.
    cut = datetime.now(UTC)
    time.sleep(0.01)
    far = {"lat": 6.45, "lon": 2.35}
    new = client.post("/reports", json=report(position=far)).json()["incident_id"]
    assert state.store.purge(cut, cut).reports == 1
    assert state.store.reports_of(old) == []
    assert len(state.store.reports_of(new)) == 1
    assert state.store.get_incident(new).lat == pytest.approx(6.45)


def test_a_wide_incident_is_blurred_but_its_radius_never_shrinks(client):
    state = client.app.state.kinguard
    body = report(position={"accuracy_m": 5_000, "source": "network"})
    inc = client.post("/reports", json=body).json()["incident_id"]
    retention.purge(state, in_days(31))
    incident = state.store.get_incident(inc)
    assert (incident.lat, incident.radius_m) == (6.37, 5_000)


def test_expired_pairing_codes_are_deleted(client):
    state = client.app.state.kinguard
    issue_code(client)
    assert retention.purge(state) == Purged()
    assert retention.purge(state, datetime.now(UTC) + timedelta(minutes=11)) == Purged(codes=1)


# the job -----------------------------------------------------------------------------------
def test_the_service_purges_by_itself_at_startup(client):
    state = client.app.state.kinguard
    seen = []
    real = state.store.purge
    state.store.purge = lambda before, now: seen.append((before, now)) or real(before, now)
    state.store.close = lambda: None  # the fixture closes it
    with client:
        deadline = time.monotonic() + 5
        while not seen and time.monotonic() < deadline:
            time.sleep(0.01)
    ((before, now),) = seen
    assert now - before == 30 * DAY


def test_a_failing_purge_never_stops_the_service(caplog):
    client = make_client()
    store = client.app.state.kinguard.store

    def broken(before, now):
        raise RuntimeError("database away")

    store.purge = broken
    with client:
        deadline = time.monotonic() + 5
        while "retention failed" not in caplog.text and time.monotonic() < deadline:
            time.sleep(0.01)
        assert client.post("/reports", json=report()).status_code == 201
    assert "retention failed" in caplog.text


def test_retention_can_be_shortened_never_extended():
    assert make_settings().retention_days == 30
    assert make_settings(retention_days=7).retention_days == 7
    with pytest.raises(ValidationError):
        make_settings(retention_days=31)


# logs --------------------------------------------------------------------------------------
def test_the_access_log_has_no_address_and_no_shared_token(caplog):
    logger = logging.getLogger("uvicorn.access")
    added = accesslog.PrivateAccessLog()
    logger.addFilter(added)
    try:
        with caplog.at_level(logging.INFO, logger="uvicorn.access"):
            logger.info(
                '%s - "%s %s HTTP/%s" %d',
                "41.79.217.10:51000", "GET", "/share/abc.def-123?x=1", "1.1", 200,
            )  # fmt: skip
            logger.info(
                '%s - "%s %s HTTP/%s" %d', "41.79.217.10:51000", "POST", "/reports", "1.1", 201
            )
    finally:
        logger.removeFilter(added)
    assert caplog.messages == [
        '- - "GET /share/…?x=1 HTTP/1.1" 200',
        '- - "POST /reports HTTP/1.1" 201',
    ]


def test_an_unhandled_error_does_not_log_the_shared_token(caplog, monkeypatch):
    client = make_client()
    from app.incidents import share

    def boom(*args):
        raise RuntimeError("boom")

    monkeypatch.setattr(share, "view", boom)
    assert client.get("/share/secret-token").status_code == 500
    assert "/share/…" in caplog.text
    assert "unhandled error on GET /share/secret-token" not in caplog.text
