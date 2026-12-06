"""Items from the phone (#36): accept fast, analyze after the response.

``accept`` validates, rate-limits and deduplicates, then returns a job. The job runs the
pipeline (entities → reader → case engine) and keeps only ids, hashes and verdicts: the
text, the sender and the group title exist only in memory while it runs.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from app.core.errors import InvalidPayload, PayloadTooLarge, RateLimited
from app.core.security import new_id
from app.ingest.schemas import MAX_TEXT_CHARS, ItemAccepted, ItemIn
from app.pipeline import RawItem, prepare
from app.state import AppState
from app.store import Device, ItemRecord

logger = logging.getLogger("kinguard.items")

# Text shared by hand into KinGuard: analyze it as the channel the user says it came from.
SHARED_FROM = {
    "whatsapp": "whatsapp_notification",
    "telegram": "telegram_notification",
    "messenger": "messenger_notification",
    "sms": "sms",
}

Job = Callable[[], Awaitable[None]]


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def pipeline_channel(item: ItemIn) -> str:
    if item.channel == "manual_share":
        return SHARED_FROM.get(item.source_app.lower(), "manual_share")
    return item.channel


def accept(
    state: AppState, device: Device, item: ItemIn, idempotency_key: str | None
) -> tuple[ItemAccepted, Job | None]:
    if len(item.text) > MAX_TEXT_CHARS:
        raise PayloadTooLarge(f"text longer than {MAX_TEXT_CHARS} characters")
    if idempotency_key is not None and idempotency_key != item.client_item_id:
        raise InvalidPayload("Idempotency-Key must equal client_item_id")
    wait = state.item_limiter.take(device.id)
    if wait:
        raise RateLimited("Too many items, retry later", retry_after=wait)

    record = ItemRecord(
        id=new_id("itm"),
        device_id=device.id,
        user_id=device.user_id,
        client_item_id=item.client_item_id,
        channel=item.channel,
        occurred_at=_utc(item.occurred_at),
        received_at=datetime.now(UTC),
    )
    stored, duplicate = state.store.claim_item(record)
    if duplicate:
        return ItemAccepted(item_id=stored.id, duplicate=True), None

    async def job() -> None:
        await analyze(state, stored, item)

    return ItemAccepted(item_id=stored.id, duplicate=False), job


async def analyze(state: AppState, record: ItemRecord, item: ItemIn) -> None:
    user = await asyncio.to_thread(state.store.get_user, record.user_id)
    if user is None or user.settings.paused:
        record.status = "skipped"
        await asyncio.to_thread(state.store.save_item, record)
        return
    raw = RawItem(
        item_id=record.id,
        user_id=record.user_id,
        channel=pipeline_channel(item),
        received_at=record.occurred_at,
        text=item.text,
        sender_name=item.sender.name,
        sender_number=item.sender.number,
        conversation_id=item.conversation.key if item.conversation else None,
        default_region=item.country or user.settings.country,
    )
    try:
        async with state.user_lock(record.user_id):
            incoming, read = await prepare(raw, reader=state.reader, secret=state.secret)
            ingest = await asyncio.to_thread(state.store.ingest, incoming, state.make_engine)
    except Exception:
        # Ids only: the exception may carry message text, so no traceback either.
        logger.error("item analysis failed item=%s device=%s", record.id, record.device_id)
        record.status = "failed"
        await asyncio.to_thread(state.store.save_item, record)
        return
    record.status, record.case_id = "processed", ingest.case_id
    await asyncio.to_thread(state.store.save_item, record)
    s = ingest.state
    logger.info(
        "item=%s case=%s stage=%s level=%s risk=%d reader=%s",
        record.id, record.case_id, s.stage.label, s.level.label, s.risk,
        read.failure or "ok",
    )  # fmt: skip
