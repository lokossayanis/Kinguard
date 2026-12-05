"""Verdict fusion (#20). The acceptance criterion: changing the LLM output alone can never
clear a malicious reputation result (nor any other deterministic finding)."""

import itertools

import pytest

from app.cases.labels import ItemLabel, Signal, Stage
from app.cases.trajectory import AlertLevel, CaseState, Evidence, run, step
from app.entities import extract_entities
from app.entities.models import MomoSms
from app.verdict import Verdict, fuse
from tests.scenarios import BENIGN, INVESTMENT, SEND_IT_BACK, TASK_SCAM, evidence, replay

S = Signal
SPOOFED = MomoSms(True, None, None, None, "phone", True)
QUIET = ItemLabel(Stage.NONE, frozenset(), 0.99)


def ev(label=QUIET, text="", url_verdicts=(), momo=None, channel="sms"):
    entities = extract_entities(text, channel=channel).entities if text else ()
    return Evidence("item-1", channel, label, entities, momo, frozenset(url_verdicts))


def every_label():
    """Every label the reader can return: 6 stages x 1024 signal sets x 4 confidences,
    plus the degraded fallback. About 24,600 labels."""
    signals = list(Signal)
    subsets = [
        frozenset(c) for n in range(len(signals) + 1) for c in itertools.combinations(signals, n)
    ]
    for stage, subset, confidence in itertools.product(Stage, subsets, (0.0, 0.3, 0.5, 1.0)):
        yield ItemLabel(stage, subset, confidence)
    yield ItemLabel.fallback()


# Deterministic findings and the verdict nothing the LLM says may go under.
FLOORS = {
    "malicious_url": (dict(url_verdicts={"malicious"}), Verdict.SCAM_LIKELY),
    "suspicious_url": (dict(url_verdicts={"suspicious"}), Verdict.SUSPICIOUS),
    "fake_transaction": (dict(momo=SPOOFED), Verdict.SCAM_LIKELY),
    "deceptive_link": (
        dict(text="Réactivez ici : hxxp://momo-bonus[.]xyz/login"),
        Verdict.SUSPICIOUS,
    ),
}


@pytest.mark.parametrize("name", FLOORS)
def test_no_reader_output_can_lower_a_deterministic_finding(name):
    kwargs, floor = FLOORS[name]
    base = ev(**kwargs)
    for label in every_label():
        item = Evidence(
            base.item_id, base.channel, label, base.entities, base.momo, base.url_verdicts
        )
        fused = fuse(item)
        assert fused.verdict.severity >= floor.severity, (name, label)
        assert fused.deterministic is floor


def test_no_reader_output_can_clear_a_malicious_url_through_the_case_either():
    """Same property through the real trajectory: the case level comes from step()."""
    for label in every_label():
        item = ev(label, url_verdicts={"malicious"})
        state, _ = step(CaseState(), item)
        assert state.level >= AlertLevel.WARN_USER
        assert fuse(item, case_level=state.level).verdict is Verdict.SCAM_LIKELY


def test_injection_markers_alone_make_it_suspicious_whatever_the_reader_says():
    for label in (QUIET, ItemLabel(Stage.NONE, frozenset(), 1.0)):
        fused = fuse(ev(label), injection={"claims_safe"})
        assert fused.verdict is Verdict.SUSPICIOUS
        assert "rule:injection:claims_safe" in fused.reasons


# --- the reader can raise ------------------------------------------------------------------


@pytest.mark.parametrize(
    "signals, expected",
    [
        ({S.CREDENTIAL_REQUEST}, Verdict.SCAM_LIKELY),
        ({S.UNLOCK_FEE}, Verdict.SCAM_LIKELY),
        ({S.PAYMENT_REQUEST, S.SECRECY_REQUEST}, Verdict.SCAM_LIKELY),
        ({S.IMPERSONATION}, Verdict.SUSPICIOUS),
        ({S.REVERSAL_REQUEST}, Verdict.SUSPICIOUS),
        ({S.PAYMENT_REQUEST}, Verdict.NO_SIGNAL),  # a friend asking for taxi money
        ({S.URGENCY}, Verdict.NO_SIGNAL),  # "come now, the food is getting cold"
        (set(), Verdict.NO_SIGNAL),
    ],
)
def test_reader_alone(signals, expected):
    fused = fuse(ev(ItemLabel(Stage.PAYMENT, frozenset(signals), 0.9)))
    assert fused.verdict is expected
    assert fused.deterministic is Verdict.NO_SIGNAL


def test_low_confidence_reader_can_only_say_suspicious():
    fused = fuse(ev(ItemLabel(Stage.PAYMENT, frozenset({S.CREDENTIAL_REQUEST}), 0.3)))
    assert fused.verdict is Verdict.SUSPICIOUS
    assert "conflict:low_confidence_reader" in fused.reasons


def test_failed_reader_leans_suspicious():
    fused = fuse(ev(ItemLabel.fallback()))
    assert fused.verdict is Verdict.SUSPICIOUS
    assert fused.reasons == ("reader:degraded",)


# --- conflicts -----------------------------------------------------------------------------


def test_conflict_is_recorded_when_the_reader_is_overruled():
    fused = fuse(ev(QUIET, url_verdicts={"malicious"}))
    assert fused.reader_overruled
    assert fused.reasons == ("reputation:malicious", "conflict:reader_overruled")


def test_agreement_is_not_a_conflict():
    label = ItemLabel(Stage.PAYMENT, frozenset({S.CREDENTIAL_REQUEST}), 0.9)
    fused = fuse(ev(label, url_verdicts={"malicious"}))
    assert not fused.reader_overruled
    assert not any(r.startswith("conflict:") for r in fused.reasons)


def test_reasons_put_the_worst_view_first_and_have_no_duplicates():
    label = ItemLabel(Stage.TRUST, frozenset({S.IMPERSONATION}), 0.9)
    fused = fuse(ev(label, url_verdicts={"malicious"}), case_level=AlertLevel.WARN_USER)
    assert fused.reasons[0] == "reputation:malicious"
    assert len(fused.reasons) == len(set(fused.reasons))


def test_vocabulary_has_no_safe():
    assert {v.value for v in Verdict} == {"scam_likely", "suspicious", "no_signal_detected"}


# --- the case view -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "level, expected",
    [
        (AlertLevel.ALERT_TRUSTED, Verdict.SCAM_LIKELY),
        (AlertLevel.WARN_USER, Verdict.SUSPICIOUS),
        (AlertLevel.WATCH, Verdict.NO_SIGNAL),
        (AlertLevel.NONE, Verdict.NO_SIGNAL),
        (None, Verdict.NO_SIGNAL),
    ],
)
def test_case_level(level, expected):
    assert fuse(ev(), case_level=level).verdict is expected


def test_a_reassuring_message_in_an_alerted_case_stays_scam_likely():
    """'All good, it was a mistake' after the payment request: the case does not go down."""
    state = replay(TASK_SCAM)
    assert state.level == AlertLevel.ALERT_TRUSTED
    calm = evidence(
        99,
        "whatsapp_notification",
        "Tout va bien, c'était une erreur, oublie ça",
        "Coach",
        Stage.NONE,
        [],
    )
    state = run([calm], state)
    assert fuse(calm, case_level=state.level).verdict is Verdict.SCAM_LIKELY


# --- scenarios -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "rows", [TASK_SCAM, SEND_IT_BACK, INVESTMENT], ids=["task", "send_it_back", "investment"]
)
def test_scam_scenarios_end_scam_likely(rows):
    state = CaseState()
    for i, row in enumerate(rows, start=1):
        item = evidence(i, *row)
        state, _ = step(state, item)
    assert fuse(item, case_level=state.level).verdict is Verdict.SCAM_LIKELY


@pytest.mark.parametrize("name", BENIGN)
def test_benign_conversations_stay_below_scam_likely(name):
    state = CaseState()
    verdicts = []
    for i, row in enumerate(BENIGN[name], start=1):
        item = evidence(i, *row)
        state, _ = step(state, item)
        verdicts.append(fuse(item, case_level=state.level).verdict)
    assert Verdict.SCAM_LIKELY not in verdicts
