"""Routes without a token."""

from __future__ import annotations

from fastapi import APIRouter, Request, status

from app.api.deps import State
from app.ingest import pairing
from app.ingest.schemas import PairRequest, PairResponse

router = APIRouter(tags=["public"])

# Paths reachable without a token. tests/api/test_routes.py checks this list.
PUBLIC_PATHS = frozenset({"/health", "/pair"})


@router.get("/health")
async def health(state: State) -> dict:
    return {"status": "ok", "store": state.store.name, "reader": state.settings.reader}


@router.post("/pair", status_code=status.HTTP_201_CREATED)
async def pair(body: PairRequest, request: Request, state: State) -> PairResponse:
    client_ip = request.client.host if request.client else "unknown"
    return pairing.pair(state, body.code, body.device, client_ip)
