"""Everything the routes share, built once at startup (``create_app``)."""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import Settings
from app.core.ratelimit import SlidingWindow
from app.core.sharelinks import share_key
from app.store import MemoryStore, Store


@dataclass
class AppState:
    settings: Settings
    store: Store
    pair_failures: SlidingWindow
    share_failures: SlidingWindow
    share_key: bytes


def open_store(settings: Settings) -> Store:
    if settings.store == "memory":
        return MemoryStore()
    from app.store.postgres import PostgresStore  # psycopg only needed for this store

    assert settings.database_url is not None  # checked by Settings
    return PostgresStore(settings.database_url.get_secret_value())


def build_state(settings: Settings, store: Store | None = None) -> AppState:
    secret = settings.secret_key.get_secret_value().encode()
    return AppState(
        settings=settings,
        store=store or open_store(settings),
        pair_failures=SlidingWindow(settings.pair_failures_per_10_min, 600),
        share_failures=SlidingWindow(settings.share_failures_per_10_min, 600),
        share_key=share_key(secret),
    )
