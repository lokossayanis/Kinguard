"""Bodies of the report API (docs/api/incidents-api.md). Validation happens here, before
any service code runs."""

from __future__ import annotations

from typing import Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, field_validator, model_validator

from app.ingest.schemas import Body
from app.store.models import IncidentState, IncidentType, PositionSource, ReporterRole


class PositionIn(Body):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    accuracy_m: float = Field(gt=0, le=100_000)
    source: PositionSource
    fixed_at: AwareDatetime  # a time without a timezone is refused: we cannot guess it

    @model_validator(mode="after")
    def _not_null_island(self) -> Self:
        # 0,0 is what a broken location provider sends, never a real place in our area.
        if self.lat == 0 and self.lon == 0:
            raise ValueError("position 0,0 is not a real fix")
        return self


class ReportIn(Body):
    type: IncidentType
    position: PositionIn
    landmark: str | None = Field(default=None, max_length=200)
    saved_place: str | None = Field(default=None, max_length=40)  # label only: "Home"
    role: ReporterRole = "witness"
    client_report_id: UUID
    # Web (PWA) only: a random id the page draws once and keeps in local storage, so that
    # the same browser never counts as two witnesses. Ignored with a device token.
    client_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{16,64}$")

    @field_validator("landmark", "saved_place")
    @classmethod
    def _blank_is_none(cls, value: str | None) -> str | None:
        return value or None

    @model_validator(mode="after")
    def _saved_place_matches_source(self) -> Self:
        if (self.position.source == "saved_place") != (self.saved_place is not None):
            raise ValueError("saved_place is required with source saved_place, and only then")
        return self


class ReportOut(BaseModel):
    report_id: str
    incident_id: str
    incident_state: IncidentState
    confirmations: int
