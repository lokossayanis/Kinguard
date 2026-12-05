"""Team-only routes. Until the WhatsApp bot hands out codes (#7), this is how a tester
gets a pairing code:

    curl -X POST $API/admin/pairing-codes -H "X-Admin-Token: $KINGUARD_ADMIN_TOKEN" \
         -H "Content-Type: application/json" -d '{"name": "Awa"}'
"""

from __future__ import annotations

from fastapi import APIRouter, status

from app.api.deps import RequireAdmin, State
from app.ingest import pairing
from app.ingest.schemas import PairingCodeOut, PairingCodeRequest

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[RequireAdmin])


@router.post("/pairing-codes", status_code=status.HTTP_201_CREATED)
async def create_pairing_code(body: PairingCodeRequest, state: State) -> PairingCodeOut:
    return pairing.issue_code(state, body.name, body.user_id)
