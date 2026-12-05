"""The whole analysis of one item: entities (#9) → reader label (#10) → case + trajectory
(#11, #12). This is what ``POST /items`` (#36) calls. The raw text never leaves this
function: only hashes, enums and verdicts are kept.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.cases.engine import CaseEngine
from app.cases.models import IncomingItem, IngestResult
from app.entities import entity_hash, extract_entities, to_hashed
from app.entities.models import EntityKind
from app.reader import Reader, ReaderResult

SHARED_DOMAINS = (
    "google.com",
    "youtube.com",
    "facebook.com",
    "fb.com",
    "instagram.com",
    "tiktok.com",
    "whatsapp.com",
    "x.com",
    "twitter.com",
    "linkedin.com",
    "gmail.com",
    "apple.com",
    "microsoft.com",
    "amazon.com",
    "wikipedia.org",
    "telegram.org",
    "snapchat.com",
)


def shared_domain_hashes(secret: bytes) -> frozenset[str]:
    return frozenset(entity_hash(EntityKind.DOMAIN, d, secret) for d in SHARED_DOMAINS)


@dataclass(frozen=True, slots=True)
class RawItem:
    """What the Android app (or the WhatsApp bot) sends for one message."""

    item_id: str
    user_id: str
    channel: str
    received_at: datetime
    text: str
    sender_name: str | None = None
    sender_number: str | None = None
    conversation_id: str | None = None  # the notification's thread id, if any
    default_region: str = "BJ"


@dataclass(frozen=True, slots=True)
class ProcessedItem:
    ingest: IngestResult
    reader: ReaderResult


async def prepare(
    raw: RawItem,
    *,
    reader: Reader,
    secret: bytes,
    url_verdicts: frozenset[str] = frozenset(),
) -> tuple[IncomingItem, ReaderResult]:
    """Everything before the case engine: entities, reader label, hashing. After this
    the raw text is no longer needed."""
    extraction = extract_entities(
        raw.text,
        channel=raw.channel,
        sender_name=raw.sender_name,
        sender_number=raw.sender_number,
        default_region=raw.default_region,
    )
    read = await reader.label(raw.text, raw.channel)
    conversation_key = (
        entity_hash("conversation", f"{raw.channel}:{raw.conversation_id}", secret)
        if raw.conversation_id
        else None
    )
    item = IncomingItem(
        item_id=raw.item_id,
        user_id=raw.user_id,
        channel=raw.channel,
        received_at=raw.received_at,
        label=read.label,
        entities=to_hashed(extraction.entities, secret),
        conversation_key=conversation_key,
        momo_spoofed=bool(extraction.momo and extraction.momo.spoofed),
        url_verdicts=url_verdicts,
    )
    return item, read


async def process(
    raw: RawItem,
    *,
    reader: Reader,
    engine: CaseEngine,
    secret: bytes,
    url_verdicts: frozenset[str] = frozenset(),
) -> ProcessedItem:
    item, read = await prepare(raw, reader=reader, secret=secret, url_verdicts=url_verdicts)
    return ProcessedItem(engine.ingest(item), read)
