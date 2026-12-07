"""Routes without a token."""

from __future__ import annotations

from fastapi import APIRouter, Request, status

from app.api.deps import State
from app.ingest import pairing
from app.ingest.schemas import PairRequest, PairResponse

router = APIRouter(tags=["public"])

# Paths reachable without a token. tests/api/test_routes.py checks this list.
# POST /reports (witness PWA) and GET /share/{token} (signed link) will join it (#62, #68).
# /sms/inbound has no token but every call is signed by the SMS gateway (app/api/sms.py).
PUBLIC_PATHS = frozenset({"/health", "/pair", "/sms/inbound"})


@router.get("/health")
def health(state: State) -> dict:
    return {"status": "ok", "store": state.store.name}


@router.post("/pair", status_code=status.HTTP_201_CREATED)
def pair(body: PairRequest, request: Request, state: State) -> PairResponse:
    return pairing.pair(state, body.code, body.device, _client_ip(request))


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
