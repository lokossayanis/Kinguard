"""Team-only routes: pairing codes, device roles, simulated units. A tester gets a
pairing code with:

    curl -X POST $API/admin/pairing-codes -H "X-Admin-Token: $KINGUARD_ADMIN_TOKEN" \
         -H "Content-Type: application/json" -d '{"name": "Awa"}'
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Path, Response, status

from app.api.deps import RequireAdmin, State
from app.incidents import dispatch
from app.incidents.schemas import UNIT_ID, RoleIn, UnitIn, UnitOut
from app.ingest import pairing
from app.ingest.schemas import PairingCodeOut, PairingCodeRequest

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[RequireAdmin])


@router.post("/pairing-codes", status_code=status.HTTP_201_CREATED)
def create_pairing_code(body: PairingCodeRequest, state: State) -> PairingCodeOut:
    return pairing.issue_code(state, body.name, body.user_id)


@router.put("/devices/{device_id}/role", status_code=status.HTTP_204_NO_CONTENT)
def set_device_role(
    device_id: Annotated[str, Path(max_length=40)], body: RoleIn, state: State
) -> Response:
    """Make a paired device a dispatcher console, a responder, a partner driver or a fleet
    console (``buyer``, #65)."""
    dispatch.set_role(state, device_id, body.role)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/units/{unit_id}")
def put_unit(unit_id: Annotated[str, Path(pattern=UNIT_ID)], body: UnitIn, state: State) -> UnitOut:
    """Create or move a (simulated) ambulance."""
    return dispatch.put_unit(state, unit_id, body)
