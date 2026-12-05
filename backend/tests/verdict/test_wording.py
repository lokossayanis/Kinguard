import itertools
import re

import pytest

from app.cases.labels import ItemLabel, Signal, Stage
from app.cases.trajectory import AlertLevel, Evidence
from app.entities.models import MomoSms
from app.verdict import Verdict, fuse, render
from app.verdict.markers import _MARKERS
from app.verdict.wording import CAPTIONS, INJECTION, LANGUAGES, REASONS, TITLES, reason_text

ALL_TEXT = [
    *(t for d in TITLES.values() for t in d.values()),
    *(t for d in CAPTIONS.values() for t in d.values()),
    *(t for d in REASONS.values() for t in d.values()),
    *INJECTION.values(),
]


@pytest.mark.parametrize("text", ALL_TEXT)
def test_fixed_text_never_says_safe_has_no_link_and_no_markdown(text):
    lowered = text.lower()
    assert "safe" not in lowered and "sûr" not in lowered and "sans danger" not in lowered
    assert not re.search(r"https?://|www\.|\.[a-z]{2,}/", lowered)
    assert not re.search(r"[*_`#\[\]<>]", text)


def test_every_verdict_and_language_has_text():
    for verdict, language in itertools.product(Verdict, LANGUAGES):
        assert TITLES[verdict][language] and CAPTIONS[verdict][language]
    for entry in REASONS.values():
        assert set(entry) == set(LANGUAGES)


def every_reason_code():
    """Every reason code fusion can emit, from a sweep of its inputs."""
    codes = set()
    spoofed = MomoSms(True, None, None, None, "phone", True)
    labels = [ItemLabel.fallback()] + [
        ItemLabel(Stage.PAYMENT, frozenset(c), conf)
        for n in (1, 2)
        for c in itertools.combinations(Signal, n)
        for conf in (0.3, 0.9)
    ]
    for label in labels:
        for url_verdicts in ({"malicious"}, {"suspicious"}, set()):
            for level in AlertLevel:
                item = Evidence("i", "sms", label, (), spoofed, frozenset(url_verdicts))
                codes |= set(fuse(item, case_level=level, injection=_MARKERS).reasons)
    return codes


def test_every_user_facing_reason_code_has_text():
    for code in every_reason_code():
        if code.startswith("conflict:"):
            assert reason_text(code, "en") is None  # internal, never shown
        else:
            assert reason_text(code, "en") and reason_text(code, "fr"), code


def test_render_fr_and_unknown_language_falls_back_to_en():
    item = Evidence(
        "i", "sms", ItemLabel(Stage.NONE, frozenset(), 0.9), (), None, frozenset({"malicious"})
    )
    fused = fuse(item, injection={"claims_safe", "fake_role"})
    fr = render(fused, "fr")
    assert fr.title == "Arnaque probable"
    # Two injection markers, one line; conflict codes are not shown.
    assert len(fr.reasons) == 2
    assert render(fused, "fon").title == "Scam likely"


def test_no_signal_render():
    item = Evidence("i", "sms", ItemLabel(Stage.NONE, frozenset(), 0.9))
    out = render(fuse(item), "en")
    assert out.title == "No signal detected"
    assert out.reasons == ()
