"""Case links for the trusted person (#24): issued for the owner, opened without login.

The page behind the link (web/, ``/case/{token}``) shows what ``GET /cases/{id}`` shows
to the owner: enums, counts and timestamps, never message text.
"""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel

from app.core.errors import Gone, NotFound, RateLimited
from app.core.sharelinks import SHARE_TTL, BadShareToken, ExpiredShareToken, sign, verify
from app.ingest.cases import CaseDetail, case_detail
from app.state import AppState

# Dates on the page are shown in the protected user's zone: they lived the story there.
COUNTRY_ZONES = {
    "BJ": "Africa/Porto-Novo",
    "TG": "Africa/Lome",
    "CI": "Africa/Abidjan",
    "SN": "Africa/Dakar",
    "BF": "Africa/Ouagadougou",
    "ML": "Africa/Bamako",
    "NE": "Africa/Niamey",
    "NG": "Africa/Lagos",
    "GH": "Africa/Accra",
    "CM": "Africa/Douala",
    "KE": "Africa/Nairobi",
}
MAX_MERGE_HOPS = 5


class ShareOut(BaseModel):
    token: str
    path: str  # append to the web origin: /case/{token}
    expires_at: datetime


class SharedCase(BaseModel):
    case: CaseDetail
    expires_at: datetime
    time_zone: str


def issue(state: AppState, user_id: str, case_id: str, now: datetime | None = None) -> ShareOut:
    now = now or datetime.now(UTC)
    if state.store.case_view(user_id, case_id) is None:
        raise NotFound("Unknown case")
    expires_at = (now + SHARE_TTL).replace(microsecond=0)
    token = sign(state.share_key, case_id, user_id, expires_at)
    return ShareOut(token=token, path=f"/case/{token}", expires_at=expires_at)


def open_link(state: AppState, token: str, client_ip: str) -> SharedCase:
    # Only failures count, as for pairing: a family reopening a good link is never blocked.
    wait = state.share_failures.retry_after(client_ip)
    if wait:
        raise RateLimited("Too many wrong links, try again later", retry_after=wait)
    try:
        claim = verify(state.share_key, token, datetime.now(UTC))
    except BadShareToken:
        state.share_failures.hit(client_ip)
        raise NotFound("Unknown link") from None
    except ExpiredShareToken:
        raise Gone("This link has expired") from None
    detail = _follow_merges(state, claim.user_id, claim.case_id)
    user = state.store.get_user(claim.user_id)
    zone = COUNTRY_ZONES.get(user.settings.country, "UTC") if user else "UTC"
    return SharedCase(case=detail, expires_at=claim.expires_at, time_zone=zone)


def _follow_merges(state: AppState, user_id: str, case_id: str) -> CaseDetail:
    """A link issued before two cases merged must open the merged case, not a stub."""
    for _ in range(MAX_MERGE_HOPS):
        detail = case_detail(state, user_id, case_id)  # 404 if gone or not this user's
        if detail.merged_into is None:
            return detail
        case_id = detail.merged_into
    raise NotFound("Unknown case")
