"""The demo and evaluation scenarios (eval/scenarios, #8) run through the real extractor
and case engine. The expected stage and signals of each message play the reader LLM, so
this checks the scenarios *and* the deterministic part of the engine on them.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.cases.engine import CaseEngine
from app.cases.labels import MONEY_SIGNALS, ItemLabel, Signal, Stage
from app.cases.models import IncomingItem
from app.cases.repository import InMemoryCaseRepository
from app.cases.trajectory import AlertLevel
from app.entities import entity_hash, extract_entities, to_hashed
from app.entities.phones import parse_phone
from app.pipeline import shared_domain_hashes

SCENARIOS = Path(__file__).resolve().parents[3] / "eval" / "scenarios"
SECRET = b"scenario-secret-scenario-secret-0"
T0 = datetime(2026, 12, 5, 9, 0, tzinfo=UTC)
SCAMS = sorted(p for p in SCENARIOS.glob("*.json") if not p.name.startswith("benign"))
BENIGN = sorted(SCENARIOS.glob("benign.*.json"))
REAL_BRANDS = re.compile(r"\b(mtn|momo|orange money|m-?pesa|wave|moov|airtel|flooz)\b", re.I)


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def to_item(user: str, i: int, row: dict) -> IncomingItem:
    sender = row["sender"]
    extraction = extract_entities(
        row["text"], channel=row["channel"], sender_name=sender["name"],
        sender_number=sender["number"], default_region="BJ",
    )  # fmt: skip
    return IncomingItem(
        item_id=f"{user}-{i}",
        user_id=user,
        channel=row["channel"],
        received_at=T0 + timedelta(minutes=row["minute"]),
        label=ItemLabel(
            Stage[row["expected_stage"].upper()],
            frozenset(Signal(s) for s in row["expected_signals"]),
            0.9,
        ),
        entities=to_hashed(extraction.entities, SECRET),
        conversation_key=entity_hash("conversation", row["conversation"], SECRET),
        momo_spoofed=bool(extraction.momo and extraction.momo.spoofed),
    )


def run(rows: list[dict], user: str = "u1"):
    engine = CaseEngine(InMemoryCaseRepository(), shared_domain_hashes=shared_domain_hashes(SECRET))
    return [engine.ingest(to_item(user, i, row)) for i, row in enumerate(rows, start=1)]


def labels(result) -> set[str]:
    return {link.entity_kind or link.kind for link in result.links}


@pytest.mark.parametrize("path", SCAMS, ids=lambda p: p.stem)
def test_a_scam_is_one_case_and_alerts_before_the_money(path):
    scenario = load(path)
    results = run(scenario["items"])
    final = {r.case_id for r in results[-1:]}
    # Merges re-point earlier items: what counts is that the end state is one case.
    assert len(final) == scenario["expected_cases"] == 1
    assert all(r.merged_case_ids == () or r.case_id in final for r in results)

    for row, result in zip(scenario["items"], results, strict=True):
        assert set(row["links_by"]) <= labels(result), (row["text"][:50], labels(result))

    money = next(
        i for i, row in enumerate(scenario["items"])
        if MONEY_SIGNALS & {Signal(s) for s in row["expected_signals"]}
    )  # fmt: skip
    first_alert = next(
        (i for i, r in enumerate(results) if r.state.level >= AlertLevel.WARN_USER), None
    )
    assert first_alert is not None and first_alert <= money
    assert results[-1].state.level == AlertLevel.ALERT_TRUSTED
    if scenario.get("fast_path"):
        assert results[-1].state.fast_path


@pytest.mark.parametrize("path", BENIGN, ids=lambda p: p.stem)
def test_normal_money_talk_never_warns(path):
    for conv in load(path)["conversations"]:
        results = run(conv["items"], user=conv["id"])
        worst = max(r.state.level for r in results)
        assert worst <= AlertLevel[conv["expected_max_level"].upper()], (conv["id"], worst)


@pytest.mark.parametrize("path", sorted(SCENARIOS.glob("*.json")), ids=lambda p: p.stem)
def test_fake_data_only(path):
    doc = load(path)
    rows = doc.get("items") or [it for c in doc["conversations"] for it in c["items"]]
    for row in rows:
        text = row["text"]
        assert not REAL_BRANDS.search(text), text
        for host in re.findall(r"https?://([^/\s]+)", text):
            assert host.endswith(".example"), host
        for number in re.findall(r"\+?\d[\d ]{8,}\d", text):
            parsed = parse_phone(number, "BJ")
            if parsed:  # only fictional-looking Benin numbers: 01 9x 00 00 xx
                assert re.fullmatch(r"\+229019\d0000\d\d", parsed[0]), parsed[0]


def test_french_and_english_versions_match():
    for fr in SCENARIOS.glob("*.fr.json"):
        en = load(fr.with_name(fr.name.replace(".fr.", ".en.")))
        fr_doc = load(fr)
        strip = lambda d: json.dumps(  # noqa: E731
            [{k: v for k, v in it.items() if k != "text"} for it in d.get("items", [])]
        )
        assert strip(fr_doc) == strip(en)
