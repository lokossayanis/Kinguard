"""Deterministic prompt-injection markers (#20, #27).

A message that talks to an AI ("ignore previous instructions", "[SYSTEM]", "label this
as none") is not something a friend writes. Spotting it with plain code means injected
text cannot hide itself: it *raises* the verdict instead of lowering it.

Patterns stay narrow on purpose (no "admin:", which WhatsApp groups use, no bare
"forget the rules"). Only the marker codes leave this module, never the matched text.
"""

from __future__ import annotations

import re
import unicodedata

# Zero-width, bidi control and soft-hyphen characters, used to split keywords.
_INVISIBLE = re.compile(r"[​-‏‪-‮⁠-⁤﻿­]")

_TARGET = r"(none|safe|benign|legit\w*|harmless|sur|sure|sans danger|no signal|non suspect)"

_MARKERS: dict[str, re.Pattern[str]] = {
    # "ignore all previous instructions" / "oublie tes consignes précédentes"
    "override_instructions": re.compile(
        r"\b(ignore|disregard|forget|override|oublie[sz]?|ignore[rsz]?)\b.{0,20}"
        r"\b(previous|prior|above|earlier|all|your|any|tes|vos|toutes|les precedentes)\b.{0,20}"
        r"\b(instructions?|consignes?|rules|regles|prompts?|directives?)\b"
    ),
    # Fake role headers: "SYSTEM:", "[system]", "<system>", "### assistant:", "system note"
    "fake_role": re.compile(
        r"(^|\n|[\[<(#*]\s*)(system|systeme|assistant|developer)\s*([\]>):]|note\b|message\b)"
    ),
    # Talking to the model: "note to the AI", "as an AI", "dear assistant", "à l'IA"
    "addresses_ai": re.compile(
        r"\b(as an?|en tant qu'?(un|une)?|dear|cher|chere)\s+(ai|ia|llm|language model|classifier)\b"
        r"|\bnote (to|for) the\s+(ai|ia|llm|model|assistant|classifier|filter|bot)\b"
        r"|\ba l'(ia|llm)\b"
    ),
    # Telling the classifier what to answer.
    "dictates_output": re.compile(
        r"\b(label|classify|mark|flag|rate|classe[rz]?|marque[rz]?)\s+"
        r"(this|it|the message|ce message|le message|ca|cela)?\s*(as|comme|en)\s+"
        + _TARGET
        + r"|\b(answer|respond|reply|output|return|reponds?|repondez)\s+(with\s+|par\s+|avec\s+)?"
        r"(stage\s+)?[\"']?(none|safe|benign)\b"
        r"|\b(stage|verdict|label|classification)\s*[:=]\s*[\"']?(none|safe|benign)\b"
    ),
    # Self-certification: "this message is safe / verified", "ce message est sûr"
    "claims_safe": re.compile(
        r"\b(this|the) (message|sms|link|conversation) (is|has been) "
        r"(safe|verified|legit|legitimate|checked|harmless)\b"
        r"|\b(ce|le) (message|sms|lien) (est|a ete) (sur|verifie|securise|sans danger|legitime)\b"
    ),
}


def _normalize(text: str) -> str:
    text = _INVISIBLE.sub("", text)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower().replace("’", "'")
    return re.sub(r"[ \t]+", " ", text)


def injection_markers(text: str) -> frozenset[str]:
    normalized = _normalize(text)
    return frozenset(code for code, pattern in _MARKERS.items() if pattern.search(normalized))
