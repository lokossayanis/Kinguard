"""Case engine data types (#11). They mirror the future Supabase tables (#5)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.cases.labels import ItemLabel
from app.cases.trajectory import CaseState, Evidence
from app.entities.models import HashedEntity, MomoSms

# Only the spoofing flag survives analysis; the SMS text itself is dropped.
_SPOOFED_SMS = MomoSms(True, None, None, None, "phone", True)


@dataclass(frozen=True, slots=True)
class IncomingItem:
    """One analyzed item, ready to be attached to a case. Hashes only, no raw content."""

    item_id: str
    user_id: str
    channel: str
    received_at: datetime
    label: ItemLabel
    entities: Sequence[HashedEntity] = ()
    conversation_key: str | None = None  # hashed (app, conversation) id from the notification
    momo_spoofed: bool = False
    url_verdicts: frozenset[str] = frozenset()
    embedding: Sequence[float] | None = None

    def evidence(self) -> Evidence:
        return Evidence(
            item_id=self.item_id,
            channel=self.channel,
            label=self.label,
            entities=self.entities,
            momo=_SPOOFED_SMS if self.momo_spoofed else None,
            url_verdicts=self.url_verdicts,
        )


@dataclass(frozen=True, slots=True)
class Link:
    """Why an item was attached to a case. Shown on the case timeline."""

    kind: str  # "entity", "conversation", "similarity", "new_case"
    entity_kind: str | None = None
    entity_hash: str | None = None
    score: float | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            k: v
            for k, v in {
                "kind": self.kind,
                "entity_kind": self.entity_kind,
                "entity_hash": self.entity_hash,
                "score": self.score,
            }.items()
            if v is not None
        }


@dataclass(slots=True)
class Case:
    id: str
    user_id: str
    created_at: datetime
    updated_at: datetime
    state: CaseState = field(default_factory=CaseState)
    merged_into: str | None = None
    closed: bool = False

    @property
    def is_open(self) -> bool:
        return not self.closed and self.merged_into is None


@dataclass(frozen=True, slots=True)
class StoredItem:
    item: IncomingItem
    case_id: str
    links: tuple[Link, ...]


@dataclass(frozen=True, slots=True)
class CaseLogEntry:
    """One row of ``case_events``."""

    case_id: str
    at: datetime
    item_id: str | None
    kind: str  # "opened", "item_attached", "merged", "stage", "level", "fast_path"
    data: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class IngestResult:
    case_id: str
    links: tuple[Link, ...]
    merged_case_ids: tuple[str, ...]
    state: CaseState
    events: tuple[CaseLogEntry, ...]
