"""Test client on the real router, an in-memory store and a keyword reader."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.cases.labels import ItemLabel, Signal, Stage
from app.core.config import Settings
from app.main import create_app
from app.reader import ReaderResult
from app.state import build_state

ADMIN = "admin-token-for-tests-0123456789"
T0 = datetime(2026, 12, 5, 9, 0, tzinfo=UTC)


class KeywordReader:
    """Plays the LLM: 'renvo' → payment + reversal request, anything else → contact."""

    async def label(self, text: str, channel: str) -> ReaderResult:
        if "renvo" in text.lower():
            return ReaderResult(
                ItemLabel(Stage.PAYMENT, frozenset({Signal.REVERSAL_REQUEST, Signal.URGENCY}), 0.9)
            )
        return ReaderResult(ItemLabel(Stage.CONTACT, frozenset(), 0.9))


def make_settings(**overrides) -> Settings:
    values = {
        "env": "test",
        "entity_hash_secret": "s" * 40,
        "admin_token": ADMIN,
        "items_per_minute": 1000,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def make_client(**overrides) -> TestClient:
    settings = make_settings(**overrides)
    app = create_app(settings, build_state(settings, reader=KeywordReader()))
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def client() -> TestClient:
    return make_client()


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


def item(text: str, *, channel: str = "whatsapp_notification", minutes: int = 0, **extra) -> dict:
    body = {
        "client_item_id": str(uuid.uuid4()),
        "channel": channel,
        "source_app": "com.whatsapp" if channel != "sms" else "com.google.android.apps.messaging",
        "conversation": {"key": uuid.uuid4().hex * 2, "is_group": False, "title": None},
        "sender": {"name": None, "number": "+229 01 66 00 00 00"},
        "text": text,
        "occurred_at": (T0 + timedelta(minutes=minutes)).isoformat(),
        "captured_at": (T0 + timedelta(minutes=minutes, seconds=2)).isoformat(),
        "country": "BJ",
        "language": "fr",
    }
    body.update(extra)
    return body
