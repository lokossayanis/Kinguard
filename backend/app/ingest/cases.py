"""What the owner of a case sees: for the app timeline (#37) and the web case page (#24).

Only enums, ids, counts and timestamps: no entity hash, no text, no model output beyond
the stage and signal enums.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.cases.models import Case, CaseLogEntry, StoredItem
from app.core.errors import NotFound
from app.state import AppState

EVENT_KEYS = {"before", "after", "risk", "reasons", "into", "from", "stage", "level"}


class CaseSummary(BaseModel):
    case_id: str
    stage: str
    level: str
    risk: int
    channels: list[str]
    items: int
    fast_path: bool
    opened_at: datetime
    updated_at: datetime
    merged_into: str | None = None


class TimelineItem(BaseModel):
    item_id: str
    channel: str
    at: datetime
    stage: str
    signals: list[str]
    linked_by: list[str]  # "phone", "wallet", "conversation", "similarity", "new_case"…


class CaseEvent(BaseModel):
    at: datetime
    item_id: str | None
    kind: str
    data: dict


class CaseDetail(CaseSummary):
    timeline: list[TimelineItem]
    events: list[CaseEvent]


class CasePage(BaseModel):
    data: list[CaseSummary]
    meta: dict


def summary(state: AppState, case: Case) -> CaseSummary:
    s = case.state
    return CaseSummary(
        case_id=case.id,
        stage=s.stage.label,
        level=s.level.label,
        risk=s.risk,
        channels=sorted(s.channels),
        items=len(state.store.cases.items_of(case.id)),
        fast_path=s.fast_path,
        opened_at=case.created_at,
        updated_at=case.updated_at,
        merged_into=case.merged_into,
    )


def _timeline(stored: StoredItem) -> TimelineItem:
    label = stored.item.label
    return TimelineItem(
        item_id=stored.item.item_id,
        channel=stored.item.channel,
        at=stored.item.received_at,
        stage=label.stage.label,
        signals=sorted(str(s) for s in label.signals),
        linked_by=[link.entity_kind or link.kind for link in stored.links],
    )


def _event(entry: CaseLogEntry) -> CaseEvent:
    data = {k: v for k, v in entry.data.items() if k in EVENT_KEYS}
    return CaseEvent(at=entry.at, item_id=entry.item_id, kind=entry.kind, data=data)


def list_cases(state: AppState, user_id: str, page: int, per_page: int) -> CasePage:
    page, per_page = max(page, 1), min(max(per_page, 1), 100)
    cases, total = state.store.cases_of(user_id, per_page, (page - 1) * per_page)
    return CasePage(
        data=[summary(state, c) for c in cases],
        meta={"page": page, "per_page": per_page, "total": total},
    )


def case_detail(state: AppState, user_id: str, case_id: str) -> CaseDetail:
    case = state.store.case_of(user_id, case_id)
    if case is None:
        raise NotFound("Unknown case")
    repo = state.store.cases
    return CaseDetail(
        **summary(state, case).model_dump(),
        timeline=[_timeline(s) for s in repo.items_of(case.id)],
        events=[_event(e) for e in repo.events_of(case.id)],
    )
