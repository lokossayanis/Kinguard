"""Buyer view (#65): a fleet console reads its fleet's incidents. The web app builds the
CSV export for the insurer from this answer (web/src/app/fleet/export)."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import Buyer, State
from app.incidents import fleet
from app.incidents.schemas import FleetReport

router = APIRouter(tags=["fleet"])


@router.get("/fleet/incidents")
def fleet_incidents(
    state: State,
    device: Buyer,
    start: Annotated[date, Query(alias="from")],
    end: Annotated[date, Query(alias="to")],
) -> FleetReport:
    return fleet.report(state, device, start, end)
