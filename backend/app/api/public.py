"""Routes without a token."""

from __future__ import annotations

from fastapi import APIRouter, Request, status

from app.api.deps import State, client_ip
from app.ingest import pairing
from app.ingest.schemas import PairRequest, PairResponse

router = APIRouter(tags=["public"])

# Paths reachable without a token. tests/api/test_routes.py checks this list.
# /reports also takes an optional device token (app/api/reports.py).
# /sms/inbound has no token but every call is signed by the SMS gateway (app/api/sms.py).
# /share/{token} is a signed read-only link (app/api/share.py).
PUBLIC_PATHS = frozenset({"/health", "/pair", "/reports", "/sms/inbound", "/share/{token}"})


@router.get("/health")
def health(state: State) -> dict:
    return {"status": "ok", "store": state.store.name}


@router.post("/pair", status_code=status.HTTP_201_CREATED)
def pair(body: PairRequest, request: Request, state: State) -> PairResponse:
    return pairing.pair(state, body.code, body.device, client_ip(request, state))
