"""Everything the routes share, built once at startup (``create_app``)."""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import Settings
from app.core.ratelimit import SlidingWindow
from app.core.sharelinks import share_key
from app.sms.intake import SmsInbox
from app.sms.sender import FakeSender, SmsGateSender, SmsSender
from app.store import MemoryStore, Store


@dataclass
class AppState:
    settings: Settings
    store: Store
    pair_failures: SlidingWindow
    share_failures: SlidingWindow
    share_key: bytes
    sms: SmsSender
    sms_inbox: SmsInbox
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
        sms=sms or open_sms(settings),
        sms_inbox=SmsInbox(),
        sms_replies=SlidingWindow(settings.sms_replies_per_hour, 3600),
    )
