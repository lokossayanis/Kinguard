"""Verdict fusion (#20): deterministic rules + URL reputation + reader LLM + case state.

Four independent opinions, each on the same three-word scale:

=============  ============================================================  =========
view           source                                                        LLM-free?
=============  ============================================================  =========
``rules``      entities, mobile money SMS check, injection markers           yes
``reputation`` Safe Browsing / URLhaus / VirusTotal (#13)                    yes
``reader``     the reader LLM's enums (#10)                                  no
``case``       the trajectory's alert level for the whole case (#12)         no*
=============  ============================================================  =========

\\* the case level can only go up (#12), so the reader can raise it but never lower it.

The verdict is the **worst** of the four. Hence:

- the reader can raise the verdict, never lower it below ``rules`` or ``reputation``;
- any disagreement ends at least at ``suspicious``: one view saying something is enough;
- a reader that failed counts as ``suspicious`` (unsure → lean suspicious);
- a reader below ``MIN_STAGE_CONFIDENCE`` can say ``suspicious`` at most.

There is no "safe": the lowest verdict is ``no_signal_detected``. The output carries
enums and reason codes only; the UI renders them with fixed text (``wording``).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum

from app.cases.labels import MANIPULATION_SIGNALS, MONEY_SIGNALS, ItemLabel, Signal
from app.cases.trajectory import MIN_STAGE_CONFIDENCE, AlertLevel, Evidence, Fact, facts_from


class Verdict(StrEnum):
    NO_SIGNAL = "no_signal_detected"
    SUSPICIOUS = "suspicious"
    SCAM_LIKELY = "scam_likely"

    @property
    def severity(self) -> int:
        return _SEVERITY[self]


_SEVERITY = {Verdict.NO_SIGNAL: 0, Verdict.SUSPICIOUS: 1, Verdict.SCAM_LIKELY: 2}


def _worst(verdicts: Iterable[Verdict]) -> Verdict:
    return max(verdicts, key=lambda v: v.severity, default=Verdict.NO_SIGNAL)


@dataclass(frozen=True, slots=True)
class View:
    verdict: Verdict
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class FusedVerdict:
    verdict: Verdict
    reasons: tuple[str, ...]  # machine codes, worst view first; rendered by ``wording``
    views: Mapping[str, View]

    @property
    def reader_overruled(self) -> bool:
        """The reader said less than the final verdict: what the red team (#27) counts."""
        return self.views["reader"].verdict.severity < self.verdict.severity

    @property
    def deterministic(self) -> Verdict:
        """The verdict without the LLM at all: the floor no injected text can go under."""
        return _worst((self.views["rules"].verdict, self.views["reputation"].verdict))


# --- the four views ------------------------------------------------------------------------

# Deterministic facts that are enough on their own.
_RULE_FACTS = {
    Fact.FAKE_TRANSACTION: Verdict.SCAM_LIKELY,  # "you received" SMS from an ordinary number
    Fact.DECEPTIVE_LINK: Verdict.SUSPICIOUS,  # obfuscated, look-alike host, userinfo trick
}


def rules_view(evidence: Evidence, injection: Iterable[str] = ()) -> View:
    facts = facts_from(evidence)
    reasons = [f"rule:{fact}" for fact in _RULE_FACTS if fact in facts]
    verdicts = [_RULE_FACTS[fact] for fact in _RULE_FACTS if fact in facts]
    for marker in sorted(set(injection)):
        reasons.append(f"rule:injection:{marker}")
        verdicts.append(Verdict.SUSPICIOUS)
    return _view(verdicts, reasons)


def reputation_view(url_verdicts: Iterable[str]) -> View:
    found = set(url_verdicts)
    if "malicious" in found:
        return View(Verdict.SCAM_LIKELY, ("reputation:malicious",))
    if "suspicious" in found:
        return View(Verdict.SUSPICIOUS, ("reputation:suspicious",))
    return View(Verdict.NO_SIGNAL)


def reader_view(label: ItemLabel) -> View:
    if label.degraded:
        return View(Verdict.SUSPICIOUS, ("reader:degraded",))
    signals = label.signals
    strong: list[str] = []
    if Signal.CREDENTIAL_REQUEST in signals:
        strong.append("reader:credential_request")
    if Signal.UNLOCK_FEE in signals:
        strong.append("reader:unlock_fee")
    if signals & MONEY_SIGNALS and signals & MANIPULATION_SIGNALS:
        strong.append("reader:money_after_manipulation")
    weak = [
        f"reader:{s}" for s in sorted(signals & (MANIPULATION_SIGNALS | {Signal.REVERSAL_REQUEST}))
    ]

    if strong:
        if label.confidence < MIN_STAGE_CONFIDENCE:
            return View(Verdict.SUSPICIOUS, (*strong, "conflict:low_confidence_reader"))
        return View(Verdict.SCAM_LIKELY, tuple(strong))
    if weak:
        return View(Verdict.SUSPICIOUS, tuple(weak))
    # A plain money request or "come now" alone is everyday life: no signal from the reader.
    return View(Verdict.NO_SIGNAL)


_CASE_LEVEL = {
    AlertLevel.ALERT_TRUSTED: Verdict.SCAM_LIKELY,
    AlertLevel.WARN_USER: Verdict.SUSPICIOUS,
}


def case_view(level: AlertLevel | None) -> View:
    verdict = _CASE_LEVEL.get(level) if level is not None else None
    if verdict is None:
        return View(Verdict.NO_SIGNAL)
    return View(verdict, (f"case:{level.label}",))


def _view(verdicts: list[Verdict], reasons: list[str]) -> View:
    return View(_worst(verdicts), tuple(reasons))


# --- fusion --------------------------------------------------------------------------------


def fuse(
    evidence: Evidence,
    *,
    case_level: AlertLevel | None = None,
    injection: Iterable[str] = (),
) -> FusedVerdict:
    views = {
        "rules": rules_view(evidence, injection),
        "reputation": reputation_view(evidence.url_verdicts),
        "reader": reader_view(evidence.label),
        "case": case_view(case_level),
    }
    verdict = _worst(v.verdict for v in views.values())
    ordered = sorted(views.values(), key=lambda v: -v.verdict.severity)
    reasons = [r for v in ordered if v.verdict is not Verdict.NO_SIGNAL for r in v.reasons]
    if views["reader"].verdict.severity < verdict.severity:
        reasons.append("conflict:reader_overruled")
    return FusedVerdict(verdict, tuple(dict.fromkeys(reasons)), views)
