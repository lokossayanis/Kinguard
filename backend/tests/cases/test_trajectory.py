"""Table-driven trajectory tests on the shared mini scenarios (tests/scenarios.py)."""

from __future__ import annotations

import pytest

from app.cases.labels import ItemLabel, Signal, Stage
from app.cases.trajectory import AlertLevel, CaseState, Evidence, Fact, run, step
from tests.scenarios import (
    BENIGN,
    INVESTMENT,
    SEND_IT_BACK,
    TASK_SCAM,
    evidence,
    first_money_turn,
    replay,
)

S = Signal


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
