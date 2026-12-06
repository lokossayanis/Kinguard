"""Run an eval scenario through the real case engine and print the case as the API returns it.

Regenerates the mock data of the case page (src/lib/api/fixtures/):

    cd backend && PYTHONPATH=. .venv/bin/python ../web/scripts/make_fixture.py \
        ../eval/scenarios/task_scam.fr.json > ../web/src/lib/api/fixtures/task-scam.json
"""
import json, sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from app.cases.engine import CaseEngine
from app.cases.labels import ItemLabel, Signal, Stage
from app.cases.models import IncomingItem
from app.cases.repository import InMemoryCaseRepository
from app.entities import entity_hash, extract_entities, to_hashed
from app.pipeline import shared_domain_hashes

SECRET = b"fixture-secret-fixture-secret-000"
T0 = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)
EVENT_KEYS = {"before", "after", "risk", "reasons", "into", "from", "stage", "level"}

def item(i, row):
    s = row["sender"]
    ex = extract_entities(row["text"], channel=row["channel"], sender_name=s["name"],
                          sender_number=s["number"], default_region="BJ")
    return IncomingItem(
        item_id=f"itm_{i:02d}", user_id="usr_demo", channel=row["channel"],
        received_at=T0 + timedelta(minutes=row["minute"]),
        label=ItemLabel(Stage[row["expected_stage"].upper()],
                        frozenset(Signal(x) for x in row["expected_signals"]), 0.9),
        entities=to_hashed(ex.entities, SECRET),
        conversation_key=entity_hash("conversation", row["conversation"], SECRET),
        momo_spoofed=bool(ex.momo and ex.momo.spoofed))

def iso(d): return d.isoformat().replace("+00:00", "Z")

def jsonable(v):
    if isinstance(v, (list, tuple, set, frozenset)): return [jsonable(x) for x in v]
    if hasattr(v, "label"): return v.label
    if isinstance(v, datetime): return iso(v)
    return v if isinstance(v, (str, int, float, bool, type(None))) else str(v)

rows = json.loads(Path(sys.argv[1]).read_text())["items"]
repo = InMemoryCaseRepository()
eng = CaseEngine(repo, shared_domain_hashes=shared_domain_hashes(SECRET))
res = [eng.ingest(item(i, r)) for i, r in enumerate(rows, 1)]
case = repo.get_case(res[-1].case_id)
items = repo.items_of(case.id)
st = case.state
detail = {
    "case_id": "case_demo", "stage": st.stage.label, "level": st.level.label, "risk": st.risk,
    "channels": sorted(st.channels), "items": len(items), "fast_path": st.fast_path,
    "opened_at": iso(case.created_at), "updated_at": iso(case.updated_at), "merged_into": None,
    "timeline": [{"item_id": s.item.item_id, "channel": s.item.channel, "at": iso(s.item.received_at),
                  "stage": s.item.label.stage.label, "signals": sorted(str(x) for x in s.item.label.signals),
                  "linked_by": [l.entity_kind or l.kind for l in s.links]} for s in items],
    "events": [{"at": iso(e.at), "item_id": e.item_id, "kind": e.kind,
                "data": {k: jsonable(v) for k, v in e.data.items() if k in EVENT_KEYS}}
               for e in repo.events_of(case.id)],
}
print(json.dumps(detail, indent=2, ensure_ascii=False))
