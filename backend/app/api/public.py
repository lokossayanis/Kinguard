"""Routes without a token."""

from __future__ import annotations

from fastapi import APIRouter, Request, status

from app.api.deps import State
from app.ingest import pairing, sharing
from app.ingest.schemas import PairRequest, PairResponse

router = APIRouter(tags=["public"])

# Paths reachable without a token. tests/api/test_routes.py checks this list.
# /share/{token} is public by design: the signed, expiring token is the credential.
PUBLIC_PATHS = frozenset({"/health", "/pair", "/share/{token}"})


@router.get("/health")
def health(state: State) -> dict:
    return {"status": "ok", "store": state.store.name, "reader": state.settings.reader}


@router.post("/pair", status_code=status.HTTP_201_CREATED)
def pair(body: PairRequest, request: Request, state: State) -> PairResponse:
    return pairing.pair(state, body.code, body.device, _client_ip(request))


@router.get("/share/{token}")
def open_share(token: str, request: Request, state: State) -> sharing.SharedCase:
    return sharing.open_link(state, token, _client_ip(request))


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
