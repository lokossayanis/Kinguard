"""Storage interface for the case engine, and an in-memory implementation.

The Supabase adapter (#5) implements the same protocol. Every lookup takes a
``user_id``: there is no way to ask for another user's cases.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Iterable, Sequence
from datetime import datetime
from typing import Protocol

from app.cases.models import Case, CaseLogEntry, StoredItem


class CaseRepository(Protocol):
    def create_case(self, user_id: str, at: datetime) -> Case: ...
    def get_case(self, case_id: str) -> Case: ...
    def save_case(self, case: Case) -> None: ...
    def open_cases_by_hash(
        self, user_id: str, hashes: Iterable[str], since: datetime
    ) -> dict[str, set[str]]: ...
    def open_case_by_conversation(self, user_id: str, key: str, since: datetime) -> str | None: ...
    def most_similar(
        self, user_id: str, embedding: Sequence[float], since: datetime
    ) -> tuple[str, float] | None: ...
    def add_item(self, stored: StoredItem) -> None: ...
    def items_of(self, case_id: str) -> list[StoredItem]: ...
    def move_items(self, from_case: str, to_case: str) -> None: ...
    def log(self, entries: Iterable[CaseLogEntry]) -> None: ...
    def events_of(self, case_id: str) -> list[CaseLogEntry]: ...


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


class InMemoryCaseRepository:
    """For tests, the demo replay and local dev. Not thread-safe."""

    def __init__(self) -> None:
        self.cases: dict[str, Case] = {}
        self.items: dict[str, StoredItem] = {}
        self.events: list[CaseLogEntry] = []
        self._ids = itertools.count(1)

    # cases
    def create_case(self, user_id: str, at: datetime) -> Case:
        case = Case(id=f"case-{next(self._ids)}", user_id=user_id, created_at=at, updated_at=at)
        self.cases[case.id] = case
        return case

    def get_case(self, case_id: str) -> Case:
        return self.cases[case_id]

    def save_case(self, case: Case) -> None:
        self.cases[case.id] = case

    # lookups
    def _open_items(self, user_id: str, since: datetime) -> Iterable[StoredItem]:
        for stored in self.items.values():
            case = self.cases[stored.case_id]
            if stored.item.user_id == user_id and case.is_open and case.updated_at >= since:
                yield stored

    def open_cases_by_hash(
        self, user_id: str, hashes: Iterable[str], since: datetime
    ) -> dict[str, set[str]]:
        wanted = set(hashes)
        found: dict[str, set[str]] = {}
        for stored in self._open_items(user_id, since):
            for entity in stored.item.entities:
                if entity.hash in wanted:
                    found.setdefault(entity.hash, set()).add(stored.case_id)
        return found

    def open_case_by_conversation(self, user_id: str, key: str, since: datetime) -> str | None:
        latest = None
        for stored in self._open_items(user_id, since):
            if stored.item.conversation_key == key and (
                latest is None or stored.item.received_at > latest.item.received_at
            ):
                latest = stored
        return latest.case_id if latest else None

    def most_similar(
        self, user_id: str, embedding: Sequence[float], since: datetime
    ) -> tuple[str, float] | None:
        best = None
        for stored in self._open_items(user_id, since):
            if stored.item.embedding is None:
                continue
            score = cosine(embedding, stored.item.embedding)
            if best is None or score > best[1]:
                best = (stored.case_id, score)
        return best

    # items and events
    def add_item(self, stored: StoredItem) -> None:
        self.items[stored.item.item_id] = stored

    def items_of(self, case_id: str) -> list[StoredItem]:
        items = [s for s in self.items.values() if s.case_id == case_id]
        return sorted(items, key=lambda s: (s.item.received_at, s.item.item_id))

    def move_items(self, from_case: str, to_case: str) -> None:
        for item_id, stored in list(self.items.items()):
            if stored.case_id == from_case:
                self.items[item_id] = StoredItem(stored.item, to_case, stored.links)

    def log(self, entries: Iterable[CaseLogEntry]) -> None:
        self.events.extend(entries)

    def events_of(self, case_id: str) -> list[CaseLogEntry]:
        return [e for e in self.events if e.case_id == case_id]
