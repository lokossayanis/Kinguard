"""Everything the routes share, built once at startup (``create_app``)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from app.core.config import Settings
from app.core.ratelimit import SlidingWindow
from app.core.sharelinks import share_key
from app.core.webreporter import reporter_key_secret
from app.incidents.fusion import FusionParams
from app.incidents.witnesses import network_secret
from app.sms.seen import SeenEvents
from app.sms.sender import FakeSender, SmsGateSender, SmsSender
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
    opened_by_reporter: SlidingWindow  # new incidents (#72)
    opened_by_ip: SlidingWindow
    network_secret: bytes
    fusion: FusionParams
    position_by_device: SlidingWindow
    sms: SmsSender
    sms_seen: SeenEvents
    relatives_alerted: SeenEvents  # "incident:phone" already alerted (#75)
    sms_replies: SlidingWindow  # replies per sender number (each one costs an SMS)


def open_store(settings: Settings) -> Store:
    if settings.store == "memory":
        return MemoryStore()
    from app.store.postgres import PostgresStore  # psycopg only needed for this store

    assert settings.database_url is not None  # checked by Settings
    return PostgresStore(settings.database_url.get_secret_value())


def open_sms(settings: Settings) -> SmsSender:
    if settings.sms_provider == "fake":
        return FakeSender()
    assert settings.smsgate_username and settings.smsgate_password  # checked by Settings
    return SmsGateSender(
        base_url=settings.smsgate_url,
        username=settings.smsgate_username,
        password=settings.smsgate_password.get_secret_value(),
        sim_number=settings.smsgate_sim_number,
    )


def build_state(
    settings: Settings, store: Store | None = None, sms: SmsSender | None = None
) -> AppState:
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
        opened_by_reporter=SlidingWindow(settings.incidents_per_10_min_reporter, 600),
        opened_by_ip=SlidingWindow(settings.incidents_per_10_min_ip, 600),
        network_secret=network_secret(secret),
        position_by_device=SlidingWindow(settings.positions_per_10_min_device, 600),
        fusion=FusionParams(
            radius_m=settings.fusion_radius_m,
            window=timedelta(minutes=settings.fusion_window_minutes),
            max_widen_m=settings.fusion_max_widen_m,
            web_weight=settings.fusion_web_weight,
            confirm_weight=settings.fusion_confirm_weight,
        ),
        sms=sms or open_sms(settings),
        sms_seen=SeenEvents(),
        relatives_alerted=SeenEvents(),
        sms_replies=SlidingWindow(settings.sms_replies_per_hour, 3600),
    )
