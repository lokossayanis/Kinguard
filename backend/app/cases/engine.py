"""Case engine (#11): one case per scam, not per message.

For each new item of a user, in this order:
1. exact links: an open case of the same user sharing a linkable **entity hash**, or the
   same **conversation** (same app, same thread);
2. if none: the most **similar** recent item (pgvector later), above a conservative
   threshold;
3. otherwise a **new case**.
When an item links several open cases, they are **merged** into the oldest one, the
trajectory is replayed on all their items, and the merge is logged.

Then the trajectory state machine (#12) runs on the item and every transition is logged.
Links never cross users: every lookup is scoped by ``user_id``.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import timedelta

from app.cases.models import CaseLogEntry, IncomingItem, IngestResult, Link, StoredItem
from app.cases.repository import CaseRepository
from app.cases.trajectory import CaseState, run, step
from app.entities.models import EntityKind, HashedEntity, Tag

CASE_WINDOW = timedelta(days=30)  # a case idle longer than this is not reopened
SIMILARITY_THRESHOLD = 0.92  # conservative: a wrong link is worse than a missed one

LINKABLE_KINDS = frozenset(
    {EntityKind.PHONE, EntityKind.WALLET, EntityKind.URL, EntityKind.DOMAIN, EntityKind.SENDER}
)
# Domains everyone shares: linking on them would glue unrelated conversations together.
# The full URL (wa.me/22901..., t.me/some_group) still links.
SHARED_DOMAIN_TAGS = frozenset({Tag.SHORTENER, Tag.MESSAGING_INVITE})


def linkable(
    entities: Iterable[HashedEntity], shared_domain_hashes: frozenset[str]
) -> list[HashedEntity]:
    out = []
    for e in entities:
        if e.kind not in LINKABLE_KINDS:
            continue  # amounts are far too common to link on
        if e.kind == EntityKind.DOMAIN and (
            e.tags & SHARED_DOMAIN_TAGS or e.hash in shared_domain_hashes
        ):
            continue
        out.append(e)
    return out


class CaseEngine:
    def __init__(
        self,
        repo: CaseRepository,
        *,
        shared_domain_hashes: frozenset[str] = frozenset(),
        window: timedelta = CASE_WINDOW,
        similarity_threshold: float = SIMILARITY_THRESHOLD,
    ) -> None:
        """``shared_domain_hashes``: hashes of big platforms (google.com, facebook.com...),
        computed with the server secret at startup (see ``pipeline.shared_domain_hashes``)."""
        self.repo = repo
        self._shared = shared_domain_hashes
        self._window = window
        self._threshold = similarity_threshold

    def _candidates(self, item: IncomingItem) -> dict[str, list[Link]]:
        since = item.received_at - self._window
        candidates: dict[str, list[Link]] = {}

        entities = linkable(item.entities, self._shared)
        hits = self.repo.open_cases_by_hash(item.user_id, {e.hash for e in entities}, since)
        for e in entities:
            for case_id in sorted(hits.get(e.hash, ())):
                link = Link("entity", entity_kind=str(e.kind), entity_hash=e.hash)
                if link not in candidates.setdefault(case_id, []):
                    candidates[case_id].append(link)

        if item.conversation_key:
            case_id = self.repo.open_case_by_conversation(
                item.user_id, item.conversation_key, since
            )
            if case_id:
                candidates.setdefault(case_id, []).append(Link("conversation"))

        if not candidates and item.embedding is not None:
            best = self.repo.most_similar(item.user_id, item.embedding, since)
            if best and best[1] >= self._threshold:
                candidates[best[0]] = [Link("similarity", score=round(best[1], 4))]

        return candidates

    def _replay(self, case_id: str) -> CaseState:
        return run(stored.item.evidence() for stored in self.repo.items_of(case_id))

    def ingest(self, item: IncomingItem) -> IngestResult:
        at = item.received_at
        log: list[CaseLogEntry] = []
        candidates = self._candidates(item)
        merged: list[str] = []

        if not candidates:
            case = self.repo.create_case(item.user_id, at)
            links: tuple[Link, ...] = (Link("new_case"),)
            log.append(CaseLogEntry(case.id, at, item.item_id, "opened"))
            state = case.state
        else:
            cases = sorted(
                (self.repo.get_case(cid) for cid in candidates), key=lambda c: (c.created_at, c.id)
            )
            case, others = cases[0], cases[1:]
            links = tuple(link for c in cases for link in candidates[c.id])
            for other in others:
                self.repo.move_items(other.id, case.id)
                other.merged_into = case.id
                self.repo.save_case(other)
                log.append(CaseLogEntry(other.id, at, item.item_id, "merged", {"into": case.id}))
                merged.append(other.id)
            if merged:
                # Replay every item of the merged case, in time order, before the new one.
                state = self._replay(case.id)
                log.append(
                    CaseLogEntry(
                        case.id,
                        at,
                        item.item_id,
                        "merged",
                        {
                            "from": merged,
                            "stage": state.stage.label,
                            "level": state.level.label,
                            "risk": state.risk,
                        },
                    )
                )
            else:
                state = case.state

        new_state, transitions = step(state, item.evidence())
        self.repo.add_item(StoredItem(item, case.id, links))
        log.append(
            CaseLogEntry(
                case.id,
                at,
                item.item_id,
                "item_attached",
                {"links": [link.as_dict() for link in links]},
            )
        )
        log += [
            CaseLogEntry(
                case.id,
                at,
                item.item_id,
                t.kind,
                {"before": t.before, "after": t.after, "risk": t.risk, "reasons": list(t.reasons)},
            )
            for t in transitions
        ]

        case.state = new_state
        case.updated_at = max(case.updated_at, at)
        self.repo.save_case(case)
        self.repo.log(log)
        return IngestResult(case.id, links, tuple(merged), new_state, tuple(log))
