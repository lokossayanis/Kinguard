"""The error envelope everywhere, and settings that refuse to start when unsafe."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from tests.api.conftest import make_client, make_settings


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_unknown_route_and_method_use_the_envelope(client):
    assert client.get("/nope").json() == {"error": {"code": "not_found", "message": "Not found"}}
    r = client.put("/health")
    assert r.status_code == 405
    assert r.json()["error"]["code"] == "method_not_allowed"


def test_an_unhandled_exception_returns_the_envelope_without_details(client):
    @client.app.get("/boom")
    async def boom():
        raise RuntimeError("database password is hunter2")

    r = client.get("/boom")
    assert r.status_code == 500
    assert r.json() == {"error": {"code": "internal_error", "message": "Something went wrong"}}
    assert "hunter2" not in r.text


def test_a_too_large_body_is_refused_before_parsing():
    client = make_client(max_body_bytes=1_000)
    r = client.post(
        "/pair", content=b"{" + b" " * 2_000 + b"}", headers={"Content-Type": "application/json"}
    )
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "payload_too_large"


@pytest.mark.parametrize(
    "overrides",
    [
        {"entity_hash_secret": "too-short"},
        {"admin_token": "short"},
        {"store": "postgres"},
        {"env": "prod", "reader": "offline"},
        {"env": "prod", "reader": "anthropic", "dev_pairing_code": True},
    ],
)
def test_unsafe_settings_refuse_to_start(overrides):
    with pytest.raises(ValidationError):
        make_settings(**overrides)


def test_the_hash_secret_has_no_default(monkeypatch):
    from app.core.config import Settings

    monkeypatch.delenv("KINGUARD_ENTITY_HASH_SECRET", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
