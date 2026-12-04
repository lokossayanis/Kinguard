"""Reader output schema: enums and one number, no free text.

The JSON schema is sent to the API as a structured output constraint; the Pydantic
model re-validates the answer in code. Nothing the model writes is ever rendered.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.cases.labels import ItemLabel, Signal, Stage

STAGES = tuple(s.label for s in Stage)  # none, contact, trust, isolation, urgency, payment
SIGNALS = tuple(s.value for s in Signal)
LANGUAGES = ("fr", "en", "fon", "yo", "mixed", "other")

Language = Literal["fr", "en", "fon", "yo", "mixed", "other"]

JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "stage": {"type": "string", "enum": list(STAGES)},
        "signals": {"type": "array", "items": {"type": "string", "enum": list(SIGNALS)}},
        "language": {"type": "string", "enum": list(LANGUAGES)},
        "confidence": {"type": "number"},
    },
    "required": ["stage", "signals", "language", "confidence"],
    "additionalProperties": False,
}


class ReaderOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    stage: Literal["none", "contact", "trust", "isolation", "urgency", "payment"]
    signals: list[Signal] = Field(max_length=len(SIGNALS) * 2)
    language: Language
    confidence: float = Field(ge=0.0, le=1.0)

    def to_label(self) -> ItemLabel:
        return ItemLabel(
            stage=Stage[self.stage.upper()],
            signals=frozenset(self.signals),
            confidence=self.confidence,
            language=self.language,
        )
