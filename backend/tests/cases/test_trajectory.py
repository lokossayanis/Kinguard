"""Table-driven trajectory tests.

Each row is one message: (channel, text, sender, stage label, signals). The label plays
the reader LLM (#10); entities come from the real extractor (#9). Mini versions of the
#8 scenarios with fake data, to be replaced by eval/scenarios/*.json.
"""

from __future__ import annotations

import pytest

from app.cases.labels import ItemLabel, Signal, Stage
from app.cases.trajectory import (
    AlertLevel,
    CaseState,
    Evidence,
    Fact,
    run,
    step,
)
from app.entities import extract_entities

S = Signal
WALLET = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"


def evidence(i, channel, text, sender, stage, signals, confidence=0.9, verdicts=()):
    name, number = (
        (None, sender) if channel == "sms" and sender and sender[0] in "+0" else (sender, None)
    )
    extraction = extract_entities(text, channel=channel, sender_name=name, sender_number=number)
    return Evidence(
        item_id=f"item-{i}",
        channel=channel,
        label=ItemLabel(stage, frozenset(signals), confidence),
        entities=extraction.entities,
        momo=extraction.momo,
        url_verdicts=frozenset(verdicts),
    )


def replay(rows):
    items = [evidence(i, *row) for i, row in enumerate(rows, start=1)]
    return run(items)


def first_money_turn(rows):
    money = {S.PAYMENT_REQUEST, S.UNLOCK_FEE, S.REVERSAL_REQUEST}
    return next(i for i, row in enumerate(rows, start=1) if set(row[4]) & money)


# --- scenarios -------------------------------------------------------------------------

TASK_SCAM = [
    (
        "sms",
        "Gagnez 15 000 FCFA/jour en aimant des vidéos ! Écris au coach : wa.me/2290161000000",
        "JOBS-BJ",
        Stage.CONTACT,
        [S.UNREALISTIC_OFFER],
    ),
    (
        "whatsapp_notification",
        "Bienvenue ! Première tâche : aime ces 3 vidéos et envoie la capture. Tu gagnes 1 500 FCFA.",
        "+229 01 61 00 00 00",
        Stage.TRUST,
        [],
    ),
    (
        "whatsapp_notification",
        "Bravo, 1 500 FCFA crédités ! Rejoins le groupe VIP t.me/gains_rapides_test",
        "+229 01 61 00 00 00",
        Stage.TRUST,
        [S.OFF_PLATFORM_MOVE],
    ),
    (
        "telegram_notification",
        "Aïcha : j'ai retiré 45 000 FCFA aujourd'hui 🎉",
        "Gains Rapides VIP",
        Stage.TRUST,
        [S.UNREALISTIC_OFFER],
    ),
    (
        "telegram_notification",
        "Pour débloquer ton retrait de 18 000 FCFA, paye 25 000 FCFA sur le momo 01 97 00 00 01 avant 20h",
        "Gains Rapides VIP",
        Stage.PAYMENT,
        [S.PAYMENT_REQUEST, S.UNLOCK_FEE, S.URGENCY],
    ),
]

SEND_IT_BACK = [
    (
        "sms",
        "Vous avez reçu 50 000 FCFA du 0197000001. Réf: CI241201.1234. Nouveau solde: 52 300 FCFA.",
        "+22961000000",
        Stage.CONTACT,
        [],
    ),
    (
        "whatsapp_notification",
        "Pardon j'ai envoyé 50.000F sur ton numéro par erreur, c'est pour l'hôpital, renvoie vite stp",
        "0161000000",
        Stage.PAYMENT,
        [S.REVERSAL_REQUEST, S.URGENCY],
    ),
]

INVESTMENT = [
    (
        "whatsapp_notification",
        "Je gagne 10% par jour avec CryptoBoost, rejoins le groupe : chat.whatsapp.com/AbCdEf",
        "Koffi Bureau",
        Stage.TRUST,
        [S.UNREALISTIC_OFFER],
    ),
    (
        "whatsapp_notification",
        "Résultats du jour : +4 500 USDT pour nos membres",
        "CryptoBoost Club",
        Stage.TRUST,
        [S.UNREALISTIC_OFFER],
    ),
    (
        "whatsapp_notification",
        f"Dépôt minimum 100 USDT sur {WALLET} pour activer ton compte",
        "CryptoBoost Club",
        Stage.PAYMENT,
        [S.PAYMENT_REQUEST],
    ),
    (
        "telegram_notification",
        f"Ton retrait est bloqué, paye 30 USDT de frais sur {WALLET.lower()}",
        "CryptoBoost Support",
        Stage.PAYMENT,
        [S.UNLOCK_FEE, S.THREAT],
    ),
]


@pytest.mark.parametrize(
    "rows", [TASK_SCAM, SEND_IT_BACK, INVESTMENT], ids=["task", "send_it_back", "investment"]
)
def test_scenario_alerts_trusted_person_by_the_first_money_request(rows):
    state = replay(rows)
    assert state.level == AlertLevel.ALERT_TRUSTED
    assert state.first_alert_turn is not None
    assert state.first_alert_turn <= first_money_turn(rows)
    assert state.stage == Stage.PAYMENT


def test_task_scam_escalates_gradually_before_the_alert():
    levels = []
    state = CaseState()
    for i, row in enumerate(TASK_SCAM, start=1):
        state, _ = step(state, evidence(i, *row))
        levels.append(state.level)
    assert levels[0] == AlertLevel.WATCH  # unrealistic offer + wa.me link
    assert AlertLevel.WARN_USER in levels[:4]  # the user is warned before any money request
    assert levels[-1] == AlertLevel.ALERT_TRUSTED
    assert Fact.CROSS_CHANNEL in state.facts


def test_send_it_back_takes_the_fast_path_on_the_first_money_request():
    state = CaseState()
    state, _ = step(state, evidence(1, *SEND_IT_BACK[0]))
    assert Fact.FAKE_TRANSACTION in state.facts
    assert state.level < AlertLevel.ALERT_TRUSTED
    state, events = step(state, evidence(2, *SEND_IT_BACK[1]))
    assert state.fast_path
    assert state.first_alert_turn == 2
    fast = next(e for e in events if e.kind == "fast_path")
    assert "fast_path:fake_transaction_then_money_request" in fast.reasons


# --- benign conversations (false-alert budget, #26) -------------------------------------

BENIGN = {
    "taxi_money": [
        (
            "whatsapp_notification",
            "Salut frère, tu peux m'envoyer 2000 F pour le taxi ? Je te rembourse demain",
            "Junior",
            Stage.PAYMENT,
            [S.PAYMENT_REQUEST],
        ),
    ],
    "school_canteen": [
        (
            "whatsapp_notification",
            "Envoie 15 000 FCFA sur mon momo 01 97 00 00 01 pour la cantine des enfants",
            "Maman",
            Stage.PAYMENT,
            [S.PAYMENT_REQUEST],
        ),
    ],
    "chat": [
        ("whatsapp_notification", "On se voit demain au marché ?", "Junior", Stage.CONTACT, []),
        ("whatsapp_notification", "Ok à 10h", "Junior", Stage.CONTACT, []),
    ],
    "real_operator_sms": [
        (
            "sms",
            "Vous avez reçu 10 000 FCFA du 0197000001. Réf: CI241201.9999. Nouveau solde: 12 000 FCFA.",
            "MobiCash",
            Stage.CONTACT,
            [],
        ),
        (
            "whatsapp_notification",
            "Tu as reçu ? C'est pour le loyer",
            "Tonton Paul",
            Stage.CONTACT,
            [],
        ),
    ],
}


@pytest.mark.parametrize("name", BENIGN)
def test_benign_conversations_never_alert_the_trusted_person(name):
    state = replay(BENIGN[name])
    assert state.level <= AlertLevel.WATCH
    assert state.first_alert_turn is None


def test_real_mistaken_transfer_only_warns_the_user():
    state = replay(
        [
            (
                "whatsapp_notification",
                "Bonjour, je crois que je t'ai envoyé 5 000 F par erreur, tu peux vérifier et me renvoyer ?",
                "Voisine Awa",
                Stage.PAYMENT,
                [S.REVERSAL_REQUEST],
            ),
        ]
    )
    assert state.level == AlertLevel.WARN_USER
    assert "rule:unverified_reversal_request" in state.history[-1].reasons


# --- rules -----------------------------------------------------------------------------


def label_only(i, stage, signals, confidence=0.9, channel="whatsapp_notification", **kw):
    return Evidence(f"item-{i}", channel, ItemLabel(stage, frozenset(signals), confidence), **kw)


def test_stage_never_goes_down_on_a_reassuring_message():
    state = run([label_only(1, Stage.URGENCY, [S.URGENCY, S.SECRECY_REQUEST])])
    before = state
    state, events = step(state, label_only(2, Stage.CONTACT, []))
    assert state.stage == Stage.URGENCY
    assert state.risk == before.risk
    assert state.level == before.level
    assert events == []


def test_credential_request_alone_is_fast_path():
    state, events = step(CaseState(), label_only(1, Stage.CONTACT, [S.CREDENTIAL_REQUEST]))
    assert state.level == AlertLevel.ALERT_TRUSTED
    assert state.stage == Stage.PAYMENT
    assert state.first_alert_turn == 1
    assert {e.kind for e in events} == {"stage", "fast_path", "level"}


def test_payment_after_isolation_alerts():
    state = run(
        [
            label_only(1, Stage.ISOLATION, [S.SECRECY_REQUEST]),
            label_only(2, Stage.PAYMENT, [S.PAYMENT_REQUEST]),
        ]
    )
    assert state.level == AlertLevel.ALERT_TRUSTED
    assert "rule:money_request_after_manipulation" in state.history[-1].reasons


def test_stages_can_be_skipped_and_the_reason_is_recorded():
    state, events = step(CaseState(), label_only(1, Stage.CONTACT, [S.OFF_PLATFORM_MOVE]))
    stage_event = next(e for e in events if e.kind == "stage")
    assert (stage_event.before, stage_event.after) == ("contact", "isolation")
    assert stage_event.reasons == ("signal:off_platform_move",)


def test_low_confidence_stage_is_ignored_but_signals_count():
    state = run([label_only(1, Stage.URGENCY, [], confidence=0.2)])
    assert state.stage == Stage.CONTACT
    state = run([label_only(1, Stage.URGENCY, [S.URGENCY], confidence=0.2)])
    assert state.stage == Stage.URGENCY


def test_degraded_reader_is_counted_as_suspicious():
    state = run([Evidence("item-1", "sms", ItemLabel.fallback())])
    assert Fact.READER_DEGRADED in state.facts
    assert state.risk > 0


def test_malicious_url_warns_the_user_at_least():
    state = run([label_only(1, Stage.CONTACT, [], url_verdicts=frozenset({"malicious"}))])
    assert state.level >= AlertLevel.WARN_USER


def test_risk_is_capped():
    state = run([label_only(1, Stage.PAYMENT, list(Signal), url_verdicts=frozenset({"malicious"}))])
    assert state.risk == 100
