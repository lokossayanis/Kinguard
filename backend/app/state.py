"""Everything the routes share, built once at startup (``create_app``)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from app.core.config import Settings
from app.core.ratelimit import SlidingWindow
from app.core.sharelinks import share_key
from app.core.webreporter import reporter_key_secret
from app.incidents.fusion import FusionParams
from app.store import Store
from app.store.memory import MemoryStore


@dataclass
class AppState:
    settings: Settings
    store: Store
    pair_failures: SlidingWindow
    share_failures: SlidingWindow
    share_key: bytes
    reporter_secret: bytes
    report_by_reporter: SlidingWindow
    report_by_ip: SlidingWindow
    fusion: FusionParams
    position_by_device: SlidingWindow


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
        reporter_secret=reporter_key_secret(secret),
        report_by_reporter=SlidingWindow(settings.reports_per_10_min_reporter, 600),
        report_by_ip=SlidingWindow(settings.reports_per_10_min_ip, 600),
        position_by_device=SlidingWindow(settings.positions_per_10_min_device, 600),
        fusion=FusionParams(
            radius_m=settings.fusion_radius_m,
            window=timedelta(minutes=settings.fusion_window_minutes),
            max_widen_m=settings.fusion_max_widen_m,
            web_weight=settings.fusion_web_weight,
            confirm_weight=settings.fusion_confirm_weight,
        ),
    )
