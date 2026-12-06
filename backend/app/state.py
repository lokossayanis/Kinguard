"""Everything the routes share, built once at startup (``create_app``)."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field

from app.cases.engine import CaseEngine
from app.cases.labels import ItemLabel, Stage
from app.cases.repository import CaseRepository
from app.core.config import Settings
from app.core.ratelimit import SlidingWindow
from app.core.sharelinks import share_key
from app.pipeline import shared_domain_hashes
from app.reader import Reader, ReaderResult
from app.store import MemoryStore, Store

logger = logging.getLogger("kinguard.state")


class OfflineReader:
    """Degraded mode: no LLM call. Confidence 0 means the stage is ignored by the
    trajectory code, so only deterministic facts (entities, MoMo SMS checks) count."""

    model = "offline"

    async def label(self, text: str, channel: str) -> ReaderResult:
        return ReaderResult(ItemLabel(Stage.NONE, frozenset(), 0.0), failure="offline")


@dataclass
class AppState:
    settings: Settings
    store: Store
    reader: Reader | OfflineReader
    secret: bytes
    shared_domains: frozenset[str]
    item_limiter: SlidingWindow
    pair_failures: SlidingWindow
    share_failures: SlidingWindow
    share_key: bytes
    # One lock per user: a user's items go through the case engine one at a time, in order.
    # (The Postgres store also takes a per-user advisory lock, for several instances.)
    user_locks: dict[str, asyncio.Lock] = field(default_factory=dict)

    def user_lock(self, user_id: str) -> asyncio.Lock:
        return self.user_locks.setdefault(user_id, asyncio.Lock())

    def make_engine(self, repo: CaseRepository) -> CaseEngine:
        return CaseEngine(repo, shared_domain_hashes=self.shared_domains)


def open_store(settings: Settings) -> Store:
    if settings.store == "memory":
        return MemoryStore()
    from app.store.postgres import PostgresStore  # psycopg only needed for this store

    assert settings.database_url is not None  # checked by Settings
    return PostgresStore(settings.database_url.get_secret_value())


def build_state(settings: Settings, store: Store | None = None, reader=None) -> AppState:
    secret = settings.entity_hash_secret.get_secret_value().encode()
    if reader is None:
        reader = Reader() if settings.reader == "anthropic" else OfflineReader()
    if isinstance(reader, OfflineReader):
        logger.warning("reader offline: no LLM labels, deterministic signals only")
    return AppState(
        settings=settings,
        store=store or open_store(settings),
        reader=reader,
        secret=secret,
        shared_domains=shared_domain_hashes(secret),
        item_limiter=SlidingWindow(settings.items_per_minute, 60),
        pair_failures=SlidingWindow(settings.pair_failures_per_10_min, 600),
        share_failures=SlidingWindow(settings.share_failures_per_10_min, 600),
        share_key=share_key(secret),
    )
