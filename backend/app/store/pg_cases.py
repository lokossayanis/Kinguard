"""The case engine's repository on Postgres (#5, #11). Same contract as
``InMemoryCaseRepository``; used inside one transaction per ingested item.

Rows hold enums, hashes and numbers only (see migrations/20261205120000_schema_v1.sql).
"""

from __future__ import annotations

import secrets
from collections.abc import Iterable, Sequence
from datetime import datetime
from typing import Any

from psycopg import Connection
from psycopg.types.json import Jsonb

from app.cases.labels import ItemLabel, Signal, Stage
from app.cases.models import Case, CaseLogEntry, IncomingItem, Link, StoredItem
from app.cases.trajectory import AlertLevel, CaseState, Fact
from app.entities.models import EntityKind, HashedEntity

CASE_COLUMNS = (
    "id, user_id, stage::text, level::text, risk, signals, facts, channels, turns, "
    "first_alert_turn, fast_path, merged_into, closed, created_at, updated_at"
)


def case_from_row(r: Sequence[Any]) -> Case:
    state = CaseState(
        stage=Stage[r[2].upper()],
        level=AlertLevel[r[3].upper()],
        risk=r[4],
        signals=frozenset(Signal(s) for s in r[5]),
        facts=frozenset(Fact(f) for f in r[6]),
        channels=frozenset(r[7]),
        turns=r[8],
        first_alert_turn=r[9],
        fast_path=r[10],
    )
    return Case(
        id=r[0], user_id=r[1], state=state, merged_into=r[11], closed=r[12],
        created_at=r[13], updated_at=r[14],
    )  # fmt: skip


class PgCaseRepository:
    def __init__(self, conn: Connection) -> None:
        self.conn = conn

    # cases
    def create_case(self, user_id: str, at: datetime) -> Case:
        case = Case(
            id=f"case_{secrets.token_hex(8)}", user_id=user_id, created_at=at, updated_at=at
        )
        self.save_case(case)
        return case

    def get_case(self, case_id: str) -> Case:
        row = self.conn.execute(f"select {CASE_COLUMNS} from cases where id = %s", (case_id,))
        found = row.fetchone()
        if found is None:
            raise KeyError(case_id)
        return case_from_row(found)

    def save_case(self, case: Case) -> None:
        s = case.state
        self.conn.execute(
            """insert into cases (id, user_id, stage, level, risk, signals, facts, channels,
                   turns, first_alert_turn, fast_path, merged_into, closed, created_at, updated_at)
               values (%s, %s, %s::stage, %s::alert_level, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               on conflict (id) do update set
                   stage = excluded.stage, level = excluded.level, risk = excluded.risk,
                   signals = excluded.signals, facts = excluded.facts,
                   channels = excluded.channels, turns = excluded.turns,
                   first_alert_turn = excluded.first_alert_turn, fast_path = excluded.fast_path,
                   merged_into = excluded.merged_into, closed = excluded.closed,
                   updated_at = excluded.updated_at""",
            (
                case.id, case.user_id, s.stage.label, s.level.label, s.risk,
                sorted(map(str, s.signals)), sorted(map(str, s.facts)), sorted(s.channels),
                s.turns, s.first_alert_turn, s.fast_path, case.merged_into, case.closed,
                case.created_at, case.updated_at,
            ),
        )  # fmt: skip

    # lookups: always scoped by user, open cases only, within the window
    def open_cases_by_hash(
        self, user_id: str, hashes: Iterable[str], since: datetime
    ) -> dict[str, set[str]]:
        wanted = list(set(hashes))
        if not wanted:
            return {}
        rows = self.conn.execute(
            """select distinct e.hash, i.case_id from item_entities e
               join items i on i.id = e.item_id
               join cases c on c.id = i.case_id
               where i.user_id = %s and e.hash = any(%s) and c.merged_into is null
                 and not c.closed and c.updated_at >= %s""",
            (user_id, wanted, since),
        )
        found: dict[str, set[str]] = {}
        for h, case_id in rows:
            found.setdefault(h.strip(), set()).add(case_id)
        return found

    def open_case_by_conversation(self, user_id: str, key: str, since: datetime) -> str | None:
        row = self.conn.execute(
            """select i.case_id from items i join cases c on c.id = i.case_id
               where i.user_id = %s and i.conversation_key = %s and c.merged_into is null
                 and not c.closed and c.updated_at >= %s
               order by i.occurred_at desc limit 1""",
            (user_id, key, since),
        ).fetchone()
        return row[0] if row else None

    def most_similar(
        self, user_id: str, embedding: Sequence[float], since: datetime
    ) -> tuple[str, float] | None:
        row = self.conn.execute(
            """select i.case_id, 1 - (i.embedding <=> %s::vector) from items i
               join cases c on c.id = i.case_id
               where i.user_id = %s and i.embedding is not null and c.merged_into is null
                 and not c.closed and c.updated_at >= %s
               order by i.embedding <=> %s::vector limit 1""",
            (list(embedding), user_id, since, list(embedding)),
        ).fetchone()
        return (row[0], float(row[1])) if row else None

    # items
    def add_item(self, stored: StoredItem) -> None:
        it, label = stored.item, stored.item.label
        self.conn.execute(
            """insert into items (id, user_id, client_item_id, channel, occurred_at, status,
                   case_id, stage_label, signals, confidence, label_language, reader_degraded,
                   conversation_key, momo_spoofed, url_verdicts, embedding)
               values (%s, %s, %s, %s::channel, %s, 'processed', %s, %s::stage, %s, %s, %s,
                       %s, %s, %s, %s, %s::vector)
               on conflict (id) do update set
                   status = 'processed', case_id = excluded.case_id, channel = excluded.channel,
                   stage_label = excluded.stage_label, signals = excluded.signals,
                   confidence = excluded.confidence, label_language = excluded.label_language,
                   reader_degraded = excluded.reader_degraded,
                   conversation_key = excluded.conversation_key,
                   momo_spoofed = excluded.momo_spoofed, url_verdicts = excluded.url_verdicts,
                   embedding = excluded.embedding""",
            (
                it.item_id, it.user_id, it.item_id, it.channel, it.received_at, stored.case_id,
                label.stage.label, sorted(map(str, label.signals)), label.confidence,
                label.language, label.degraded, it.conversation_key, it.momo_spoofed,
                sorted(it.url_verdicts), list(it.embedding) if it.embedding else None,
            ),
        )  # fmt: skip
        with self.conn.cursor() as cur:
            cur.executemany(
                """insert into item_entities (item_id, kind, hash, tags)
                   values (%s, %s::entity_kind, %s, %s) on conflict do nothing""",
                [(it.item_id, str(e.kind), e.hash, sorted(e.tags)) for e in it.entities],
            )
            cur.executemany(
                """insert into item_links (item_id, position, kind, entity_kind, entity_hash, score)
                   values (%s, %s, %s, %s::entity_kind, %s, %s) on conflict do nothing""",
                [
                    (it.item_id, i, link.kind, link.entity_kind, link.entity_hash, link.score)
                    for i, link in enumerate(stored.links)
                ],
            )

    def items_of(self, case_id: str) -> list[StoredItem]:
        rows = self.conn.execute(
            """select i.id, i.user_id, i.channel::text, i.occurred_at, i.stage_label::text,
                      i.signals, i.confidence, i.label_language, i.reader_degraded,
                      i.conversation_key, i.momo_spoofed, i.url_verdicts,
                      coalesce((select array_agg(array[e.kind::text, e.hash, array_to_string(e.tags, ',')])
                                from item_entities e where e.item_id = i.id), '{}'),
                      coalesce((select array_agg(array[l.kind, coalesce(l.entity_kind::text, ''),
                                       coalesce(l.entity_hash, ''), coalesce(l.score::text, '')]
                                       order by l.position)
                                from item_links l where l.item_id = i.id), '{}')
               from items i where i.case_id = %s and i.status = 'processed'
               order by i.occurred_at, i.id""",
            (case_id,),
        ).fetchall()
        return [_stored_from_row(case_id, r) for r in rows]

    def move_items(self, from_case: str, to_case: str) -> None:
        self.conn.execute("update items set case_id = %s where case_id = %s", (to_case, from_case))

    # events
    def log(self, entries: Iterable[CaseLogEntry]) -> None:
        with self.conn.cursor() as cur:
            cur.executemany(
                "insert into case_events (case_id, at, item_id, kind, data) values (%s, %s, %s, %s, %s)",
                [(e.case_id, e.at, e.item_id, e.kind, Jsonb(e.data)) for e in entries],
            )

    def events_of(self, case_id: str) -> list[CaseLogEntry]:
        rows = self.conn.execute(
            "select case_id, at, item_id, kind, data from case_events where case_id = %s order by id",
            (case_id,),
        )
        return [CaseLogEntry(r[0], r[1], r[2], r[3], r[4]) for r in rows]


def _stored_from_row(case_id: str, r: Sequence[Any]) -> StoredItem:
    label = ItemLabel(
        stage=Stage[(r[4] or "none").upper()],
        signals=frozenset(Signal(s) for s in r[5]),
        confidence=r[6] if r[6] is not None else 0.0,
        language=r[7],
        degraded=r[8],
    )
    entities = tuple(
        HashedEntity(EntityKind(kind), h.strip(), frozenset(t for t in tags.split(",") if t))
        for kind, h, tags in r[12]
    )
    item = IncomingItem(
        item_id=r[0], user_id=r[1], channel=r[2], received_at=r[3], label=label,
        entities=entities, conversation_key=r[9].strip() if r[9] else None,
        momo_spoofed=r[10], url_verdicts=frozenset(r[11]),
    )  # fmt: skip
    links = tuple(
        Link(
            kind, entity_kind or None, entity_hash.strip() or None, float(score) if score else None
        )
        for kind, entity_kind, entity_hash, score in r[13]
    )
    return StoredItem(item, case_id, links)
