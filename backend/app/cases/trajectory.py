"""Trajectory state machine and risk score, per case (#12).

The reader LLM labels each message (stage + signals). This module decides, with plain
rules, how the *case* escalates:

- the case stage only goes up (``contact → trust → isolation → urgency → payment``),
  and can skip stages: a strong signal moves it straight to the stage it implies;
- the **fast path** (PIN/OTP request, or a fake mobile money confirmation followed by a
  money request) jumps to ``payment`` and alerts the trusted person on that message;
- a money request after any manipulation signal in the same case alerts too;
- otherwise the alert level follows a risk score with fixed thresholds.

``step`` is a pure function: ``(state, evidence) -> (new state, events)``. The case
engine (#11) stores the state and writes the events to ``case_events``.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from enum import IntEnum, StrEnum

from app.cases.labels import MANIPULATION_SIGNALS, MONEY_SIGNALS, ItemLabel, Signal, Stage
from app.entities.models import Entity, EntityKind, HashedEntity, MomoSms, Tag

# Below this confidence the LLM's stage is ignored (its signals still count).
MIN_STAGE_CONFIDENCE = 0.5


class AlertLevel(IntEnum):
    NONE = 0
    WATCH = 1
    WARN_USER = 2
    ALERT_TRUSTED = 3

    @property
    def label(self) -> str:
        return self.name.lower()


THRESHOLDS = {AlertLevel.WATCH: 20, AlertLevel.WARN_USER: 45, AlertLevel.ALERT_TRUSTED: 70}


class Fact(StrEnum):
    """Facts established by deterministic code (entities, SMS parsing, reputation)."""

    FAKE_TRANSACTION = "fake_transaction"  # "you received" SMS from an ordinary number
    WALLET = "wallet"
    MOBILE_MONEY = "mobile_money"
    MESSAGING_INVITE = "messaging_invite"
    DECEPTIVE_LINK = "deceptive_link"  # obfuscated, look-alike host, userinfo trick
    SHORTENER = "shortener"
    MALICIOUS_URL = "malicious_url"
    SUSPICIOUS_URL = "suspicious_url"
    READER_DEGRADED = "reader_degraded"
    CROSS_CHANNEL = "cross_channel"


# The minimum case stage each signal implies.
SIGNAL_STAGE = {
    Signal.UNREALISTIC_OFFER: Stage.TRUST,
    Signal.IMPERSONATION: Stage.TRUST,
    Signal.OFF_PLATFORM_MOVE: Stage.ISOLATION,
    Signal.SECRECY_REQUEST: Stage.ISOLATION,
    Signal.URGENCY: Stage.URGENCY,
    Signal.THREAT: Stage.URGENCY,
    Signal.PAYMENT_REQUEST: Stage.PAYMENT,
    Signal.UNLOCK_FEE: Stage.PAYMENT,
    Signal.REVERSAL_REQUEST: Stage.PAYMENT,
    Signal.CREDENTIAL_REQUEST: Stage.PAYMENT,
}

# Risk weights. Kept small for the stage itself: a friend asking for taxi money reaches
# the payment stage too, it is the combination with manipulation that makes a scam.
STAGE_WEIGHT = {
    Stage.NONE: 0,
    Stage.CONTACT: 0,
    Stage.TRUST: 5,
    Stage.ISOLATION: 15,
    Stage.URGENCY: 20,
    Stage.PAYMENT: 25,
}
SIGNAL_WEIGHT = {
    Signal.UNREALISTIC_OFFER: 10,
    Signal.IMPERSONATION: 10,
    Signal.OFF_PLATFORM_MOVE: 10,
    Signal.SECRECY_REQUEST: 15,
    Signal.URGENCY: 10,
    Signal.THREAT: 15,
    Signal.PAYMENT_REQUEST: 10,
    Signal.UNLOCK_FEE: 20,
    Signal.REVERSAL_REQUEST: 25,
    Signal.CREDENTIAL_REQUEST: 40,
}
FACT_WEIGHT = {
    Fact.FAKE_TRANSACTION: 30,
    Fact.WALLET: 10,
    Fact.MOBILE_MONEY: 5,
    Fact.MESSAGING_INVITE: 0,  # counted through the OFF_PLATFORM_MOVE signal it implies
    Fact.DECEPTIVE_LINK: 10,
    Fact.SHORTENER: 5,
    Fact.MALICIOUS_URL: 30,
    Fact.SUSPICIOUS_URL: 10,
    Fact.READER_DEGRADED: 10,
    Fact.CROSS_CHANNEL: 10,
}


@dataclass(frozen=True, slots=True)
class Evidence:
    """Everything known about one new item of the case."""

    item_id: str
    channel: str
    label: ItemLabel
    entities: Sequence[Entity | HashedEntity] = ()  # only kind and tags are read
    momo: MomoSms | None = None
    url_verdicts: frozenset[str] = frozenset()  # from reputation (#13): "malicious", "suspicious"


@dataclass(frozen=True, slots=True)
class CaseEvent:
    turn: int
    item_id: str
    kind: str  # "stage", "level", "fast_path"
    before: str | None
    after: str
    risk: int
    reasons: tuple[str, ...]  # machine codes, rendered by the UI; never LLM free text


@dataclass(frozen=True, slots=True)
class CaseState:
    stage: Stage = Stage.CONTACT
    level: AlertLevel = AlertLevel.NONE
    risk: int = 0
    signals: frozenset[Signal] = frozenset()
    facts: frozenset[Fact] = frozenset()
    channels: frozenset[str] = frozenset()
    turns: int = 0
    first_alert_turn: int | None = None  # exposed for the evaluation (#26)
    fast_path: bool = False
    history: tuple[CaseEvent, ...] = field(default=(), compare=False)


# --- helpers ---------------------------------------------------------------------------


def facts_from(evidence: Evidence) -> set[Fact]:
    facts: set[Fact] = set()
    if evidence.momo is not None and evidence.momo.spoofed:
        facts.add(Fact.FAKE_TRANSACTION)
    for e in evidence.entities:
        if e.kind == EntityKind.WALLET:
            facts.add(Fact.WALLET)
        elif e.kind == EntityKind.PHONE and Tag.MOBILE_MONEY in e.tags:
            facts.add(Fact.MOBILE_MONEY)
        elif e.kind == EntityKind.URL:
            if Tag.MESSAGING_INVITE in e.tags:
                facts.add(Fact.MESSAGING_INVITE)
            if e.tags & {Tag.OBFUSCATED, Tag.IDN, Tag.USERINFO}:
                facts.add(Fact.DECEPTIVE_LINK)
            if Tag.SHORTENER in e.tags:
                facts.add(Fact.SHORTENER)
    if "malicious" in evidence.url_verdicts:
        facts.add(Fact.MALICIOUS_URL)
    elif "suspicious" in evidence.url_verdicts:
        facts.add(Fact.SUSPICIOUS_URL)
    if evidence.label.degraded:
        facts.add(Fact.READER_DEGRADED)
    return facts


def item_signals(evidence: Evidence, facts: Iterable[Fact]) -> set[Signal]:
    """LLM signals plus the ones code can establish on its own."""
    signals = set(evidence.label.signals)
    if Fact.MESSAGING_INVITE in facts:
        signals.add(Signal.OFF_PLATFORM_MOVE)  # a wa.me / t.me link is a move off-platform
    return signals


def risk_score(stage: Stage, signals: Iterable[Signal], facts: Iterable[Fact]) -> int:
    score = STAGE_WEIGHT[stage]
    score += sum(SIGNAL_WEIGHT[s] for s in set(signals))
    score += sum(FACT_WEIGHT[f] for f in set(facts))
    return min(score, 100)


def level_for(risk: int) -> AlertLevel:
    for level in (AlertLevel.ALERT_TRUSTED, AlertLevel.WARN_USER, AlertLevel.WATCH):
        if risk >= THRESHOLDS[level]:
            return level
    return AlertLevel.NONE


# --- the state machine -----------------------------------------------------------------


def step(state: CaseState, evidence: Evidence) -> tuple[CaseState, list[CaseEvent]]:
    turn = state.turns + 1
    new_facts = facts_from(evidence)
    channels = state.channels | {evidence.channel}
    if len(channels) >= 2:
        new_facts.add(Fact.CROSS_CHANNEL)
    facts = state.facts | new_facts
    signals_now = item_signals(evidence, facts)
    signals = state.signals | signals_now

    # 1. Stage: the highest of the current stage, the LLM label and the signals' stages.
    stage_reasons: list[str] = []
    proposed = state.stage
    label = evidence.label
    if not label.degraded and label.confidence >= MIN_STAGE_CONFIDENCE and label.stage > proposed:
        proposed = label.stage
        stage_reasons.append(f"label:{label.stage.label}")
    for signal in sorted(signals_now):
        if SIGNAL_STAGE[signal] > state.stage:
            stage_reasons.append(f"signal:{signal}")
            proposed = max(proposed, SIGNAL_STAGE[signal])

    # 2. Hard rules, before the score.
    forced = AlertLevel.NONE
    rule_reasons: list[str] = []
    fast_path_reasons: list[str] = []
    money_now = signals_now & MONEY_SIGNALS

    if Signal.CREDENTIAL_REQUEST in signals_now:
        fast_path_reasons.append("fast_path:credential_request")
    if Fact.FAKE_TRANSACTION in facts and money_now:
        fast_path_reasons.append("fast_path:fake_transaction_then_money_request")
    if fast_path_reasons:
        forced = AlertLevel.ALERT_TRUSTED
        proposed = Stage.PAYMENT
        rule_reasons += fast_path_reasons

    if money_now and signals & MANIPULATION_SIGNALS:
        forced = AlertLevel.ALERT_TRUSTED
        rule_reasons.append("rule:money_request_after_manipulation")
    if Signal.REVERSAL_REQUEST in signals_now and Fact.FAKE_TRANSACTION not in facts:
        # Real mistaken transfers happen: ask the user to check their real balance first.
        forced = max(forced, AlertLevel.WARN_USER)
        rule_reasons.append("rule:unverified_reversal_request")
    if Fact.MALICIOUS_URL in new_facts:
        forced = max(forced, AlertLevel.WARN_USER)
        rule_reasons.append("rule:malicious_url")

    # 3. Score and level. Neither ever goes down: one reassuring message changes nothing.
    stage = max(state.stage, proposed)
    risk = max(state.risk, risk_score(stage, signals, facts))
    score_level = level_for(risk)
    level = max(state.level, score_level, forced)

    events: list[CaseEvent] = []
    if stage != state.stage:
        events.append(
            CaseEvent(
                turn,
                evidence.item_id,
                "stage",
                state.stage.label,
                stage.label,
                risk,
                tuple(stage_reasons),
            )
        )
    if fast_path_reasons and not state.fast_path:
        events.append(
            CaseEvent(
                turn,
                evidence.item_id,
                "fast_path",
                None,
                Stage.PAYMENT.label,
                risk,
                tuple(fast_path_reasons),
            )
        )
    if level != state.level:
        reasons = list(rule_reasons) if forced >= score_level else []
        if score_level >= forced:
            reasons.append(f"score:{risk}>={THRESHOLDS[score_level]}")
        events.append(
            CaseEvent(
                turn,
                evidence.item_id,
                "level",
                state.level.label,
                level.label,
                risk,
                tuple(reasons),
            )
        )

    first_alert = state.first_alert_turn
    if first_alert is None and level == AlertLevel.ALERT_TRUSTED:
        first_alert = turn

    new_state = replace(
        state,
        stage=stage,
        level=level,
        risk=risk,
        signals=frozenset(signals),
        facts=frozenset(facts),
        channels=frozenset(channels),
        turns=turn,
        first_alert_turn=first_alert,
        fast_path=state.fast_path or bool(fast_path_reasons),
        history=state.history + tuple(events),
    )
    return new_state, events


def run(evidence: Iterable[Evidence], state: CaseState | None = None) -> CaseState:
    """Replay a sequence of items (tests, evaluation, demo replay)."""
    state = state or CaseState()
    for item in evidence:
        state, _ = step(state, item)
    return state
