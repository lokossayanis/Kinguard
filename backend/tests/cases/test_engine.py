"""Case engine tests: one case per scam, never across users."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.cases.engine import CaseEngine
from app.cases.labels import ItemLabel, Signal, Stage
from app.cases.repository import InMemoryCaseRepository
from app.cases.trajectory import AlertLevel
from app.pipeline import RawItem, process, shared_domain_hashes
from app.reader import ReaderResult
from tests.scenarios import (
    BENIGN,
    INVESTMENT,
    SECRET,
    SEND_IT_BACK,
    TASK_SCAM,
    first_money_turn,
    incoming,
)

T0 = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
SCENARIOS = {"task": TASK_SCAM, "send_it_back": SEND_IT_BACK, "investment": INVESTMENT}


def engine():
    return CaseEngine(InMemoryCaseRepository(), shared_domain_hashes=shared_domain_hashes(SECRET))


def feed(eng, user, rows, start=T0, step=timedelta(minutes=7), prefix="item"):
    return [
        eng.ingest(incoming(user, i, row, start + i * step, prefix=prefix))
        for i, row in enumerate(rows, start=1)
    ]


def open_cases(eng, user):
    return [c for c in eng.repo.cases.values() if c.user_id == user and c.is_open]


def case_items(eng, case_id):
    return [s.item.item_id for s in eng.repo.items_of(case_id)]


@pytest.mark.parametrize("name", SCENARIOS)
def test_each_scenario_ends_as_exactly_one_case(name):
    eng = engine()
    results = feed(eng, "u1", SCENARIOS[name])
    [case] = open_cases(eng, "u1")
    assert len(case_items(eng, case.id)) == len(SCENARIOS[name])
    assert results[-1].case_id == case.id
    assert case.state.level == AlertLevel.ALERT_TRUSTED
    assert case.state.first_alert_turn <= first_money_turn(SCENARIOS[name])


def test_task_scam_sms_whatsapp_and_telegram_end_in_the_same_case():
    eng = engine()
    results = feed(eng, "u1", TASK_SCAM)
    # Telegram message 4 shares nothing yet: it opens its own case...
    assert results[3].links[0].kind == "new_case"
    # ...and message 5 (same group + the momo number seen on WhatsApp) merges both.
    assert results[4].merged_case_ids == (results[3].case_id,)
    [case] = open_cases(eng, "u1")
    assert {"sms", "whatsapp_notification", "telegram_notification"} == case.state.channels
    merged_event = next(e for e in eng.repo.events_of(case.id) if e.kind == "merged")
    assert merged_event.data["from"] == [results[3].case_id]
    assert eng.repo.get_case(results[3].case_id).merged_into == case.id


def test_every_attachment_says_why():
    eng = engine()
    results = feed(eng, "u1", SEND_IT_BACK)
    assert [link.kind for link in results[0].links] == ["new_case"]
    second = results[1].links
    assert {link.kind for link in second} == {"entity"}
    assert {link.entity_kind for link in second} >= {"phone"}  # the fraudster's number
    attached = [e for e in eng.repo.events_of(results[1].case_id) if e.kind == "item_attached"]
    assert attached[-1].data["links"][0]["kind"] == "entity"


def test_no_cross_user_linking_ever():
    eng = engine()
    feed(eng, "alice", TASK_SCAM, prefix="a")
    feed(eng, "bob", TASK_SCAM, prefix="b")
    alice, bob = open_cases(eng, "alice"), open_cases(eng, "bob")
    assert len(alice) == len(bob) == 1
    assert all(i.startswith("a-") for i in case_items(eng, alice[0].id))
    assert all(i.startswith("b-") for i in case_items(eng, bob[0].id))


def test_interleaved_scams_and_benign_chats_stay_apart():
    eng = engine()
    streams = {name: rows for name, rows in SCENARIOS.items()} | {
        f"benign_{k}": v for k, v in BENIGN.items()
    }
    events = []
    for s, (name, rows) in enumerate(streams.items()):
        for i, row in enumerate(rows, start=1):
            events.append((T0 + timedelta(minutes=10 * i + s), name, i, row))
    case_of = {}
    for at, name, i, row in sorted(events, key=lambda e: e[0]):
        result = eng.ingest(incoming("u1", i, row, at, prefix=name))
        case_of[f"{name}-u1-{i}"] = result.case_id
    final = {item: eng.repo.items[item].case_id for item in case_of}
    for name, rows in SCENARIOS.items():
        cases = {final[f"{name}-u1-{i}"] for i in range(1, len(rows) + 1)}
        assert len(cases) == 1, name
        [scam_case] = cases
        others = {
            item for item, case in final.items() if case == scam_case and not item.startswith(name)
        }
        assert others == set(), f"{name} absorbed {others}"


def test_amounts_alone_never_link():
    eng = engine()
    a = eng.ingest(
        incoming(
            "u1",
            1,
            (
                "whatsapp_notification",
                "Je t'envoie 50 000 FCFA ce soir",
                "Junior",
                Stage.PAYMENT,
                [],
            ),
            T0,
        )
    )
    b = eng.ingest(
        incoming(
            "u1",
            2,
            (
                "whatsapp_notification",
                "Le loyer c'est 50 000 FCFA",
                "Tonton Paul",
                Stage.PAYMENT,
                [],
            ),
            T0,
        )
    )
    assert a.case_id != b.case_id


def test_shared_domains_do_not_link_but_the_exact_url_does():
    eng = engine()
    a = eng.ingest(
        incoming("u1", 1, ("sms", "Ecris sur wa.me/2290195000001", "PROMO1", Stage.CONTACT, []), T0)
    )
    b = eng.ingest(
        incoming("u1", 2, ("sms", "Ecris sur wa.me/2290195000002", "PROMO2", Stage.CONTACT, []), T0)
    )
    c = eng.ingest(
        incoming(
            "u1", 3, ("sms", "Regarde https://www.google.com/maps", "ALERTE1", Stage.NONE, []), T0
        )
    )
    d = eng.ingest(
        incoming(
            "u1", 4, ("sms", "Info sur google.com/search?q=meteo", "ALERTE2", Stage.NONE, []), T0
        )
    )
    e = eng.ingest(
        incoming(
            "u1",
            5,
            ("whatsapp_notification", "Le coach: wa.me/2290195000001", "Ami", Stage.CONTACT, []),
            T0,
        )
    )
    assert len({a.case_id, b.case_id, c.case_id, d.case_id}) == 4
    assert e.case_id == a.case_id


def test_same_conversation_links_without_shared_entities():
    eng = engine()
    row1 = ("telegram_notification", "Salut, bienvenue", "X", Stage.CONTACT, [])
    row2 = ("telegram_notification", "Tu es là ?", "Y", Stage.CONTACT, [])
    a = eng.ingest(incoming("u1", 1, row1, T0, conversation_id="telegram:chat-42"))
    b = eng.ingest(
        incoming("u1", 2, row2, T0 + timedelta(hours=1), conversation_id="telegram:chat-42")
    )
    assert b.case_id == a.case_id
    assert b.links[0].kind == "conversation"


def test_similarity_attaches_only_above_the_threshold_and_only_without_exact_match():
    eng = engine()
    row = ("sms", "Gagnez des sous facilement", "PROMO", Stage.CONTACT, [S.UNREALISTIC_OFFER])
    other = ("sms", "Offre speciale aujourd'hui", "AUTRE", Stage.CONTACT, [])
    a = eng.ingest(incoming("u1", 1, row, T0, embedding=[1.0, 0.0, 0.0]))
    near = eng.ingest(incoming("u1", 2, other, T0, embedding=[0.99, 0.05, 0.0]))
    far = eng.ingest(
        incoming(
            "u1", 3, ("sms", "Bonjour", "BANQUE", Stage.NONE, []), T0, embedding=[0.0, 1.0, 0.0]
        )
    )
    assert near.case_id == a.case_id and near.links[0].kind == "similarity"
    assert near.links[0].score >= 0.92
    assert far.case_id != a.case_id


def test_old_cases_are_not_reopened():
    eng = engine()
    a = feed(eng, "u1", SEND_IT_BACK[:1])[0]
    late = eng.ingest(incoming("u1", 9, SEND_IT_BACK[1], T0 + timedelta(days=45)))
    assert late.case_id != a.case_id


def test_merge_replays_the_trajectory_on_all_items():
    eng = engine()
    wallet = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"
    first = eng.ingest(
        incoming(
            "u1",
            1,
            (
                "whatsapp_notification",
                "Rejoins vite, ne dis rien à ta famille",
                "Coach",
                Stage.ISOLATION,
                [S.SECRECY_REQUEST],
            ),
            T0,
        )
    )
    second = eng.ingest(
        incoming(
            "u1",
            2,
            (
                "telegram_notification",
                f"Notre wallet officiel : {wallet}",
                "Support",
                Stage.TRUST,
                [],
            ),
            T0 + timedelta(minutes=5),
        )
    )
    assert first.case_id != second.case_id
    third = eng.ingest(
        incoming(
            "u1",
            3,
            (
                "whatsapp_notification",
                f"Dépose 50 USDT sur {wallet.lower()}",
                "Coach",
                Stage.PAYMENT,
                [S.PAYMENT_REQUEST],
            ),
            T0 + timedelta(minutes=9),
        )
    )
    assert third.case_id == first.case_id
    assert third.merged_case_ids == (second.case_id,)
    # The secrecy request from the first case counts: money after manipulation => alert.
    assert third.state.level == AlertLevel.ALERT_TRUSTED
    assert third.state.turns == 3


# --- the Friday demo path: one message from the phone creates a case with a stage -----


class FakeReader:
    def __init__(self, label):
        self._label = label

    async def label(self, text, channel):
        return ReaderResult(self._label)


def test_pipeline_one_message_creates_a_case_with_a_stage():
    eng = engine()
    raw = RawItem(
        item_id="item-1",
        user_id="u1",
        channel="whatsapp_notification",
        received_at=T0,
        text="Pardon j'ai envoyé 50.000F par erreur sur ton numéro, renvoie stp",
        sender_name="+229 01 66 00 00 00",
        conversation_id="whatsapp:thread-1",
    )
    label = ItemLabel(Stage.PAYMENT, frozenset({S.REVERSAL_REQUEST}), 0.9)
    result = asyncio.run(process(raw, reader=FakeReader(label), engine=eng, secret=SECRET))
    case = eng.repo.get_case(result.ingest.case_id)
    assert case.state.stage == Stage.PAYMENT
    kinds = [e.kind for e in eng.repo.events_of(case.id)]
    assert kinds[:2] == ["opened", "item_attached"]
    assert "stage" in kinds
    # Nothing readable is stored: entities are hashes, the item has no text field.
    stored = eng.repo.items["item-1"].item
    assert not hasattr(stored, "text")
    assert all(len(e.hash) == 64 for e in stored.entities)


S = Signal
