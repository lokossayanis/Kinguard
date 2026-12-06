"""Signed, expiring read-only links to one resource: the pre-alert sheet for the
receiving facility and the link sent to the victim's relative (#68, #75).

A token is ``v1.<payload>.<mac>`` (URL-safe base64, no padding), payload being the JSON
``[resource_id, owner_id, expires_unix]``. Stateless: nothing is stored, so a link cannot
be revoked before it expires (72 h). Acceptable for v1; a table is the fix if needed.

The key is derived from the service secret under a fixed label, so no new secret has to
be deployed and the MAC cannot collide with another use of the same secret.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

SHARE_TTL = timedelta(hours=72)
_VERSION = "v1"
_LABEL = b"kinguard/share-link/v1"
MAX_TOKEN_CHARS = 512


class BadShareToken(Exception):
    """Malformed or forged: the caller answers 404, like an unknown resource."""


class ExpiredShareToken(Exception):
    """Genuine but past its expiry: the caller answers 410 so the page can say so."""


@dataclass(frozen=True, slots=True)
class ShareClaim:
    resource_id: str
    owner_id: str
    expires_at: datetime


def share_key(secret: bytes) -> bytes:
    return hmac.new(secret, _LABEL, hashlib.sha256).digest()


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _mac(key: bytes, payload: str) -> str:
    return _b64(hmac.new(key, f"{_VERSION}.{payload}".encode(), hashlib.sha256).digest())


def sign(key: bytes, resource_id: str, owner_id: str, expires_at: datetime) -> str:
    payload = _b64(json.dumps([resource_id, owner_id, int(expires_at.timestamp())]).encode())
    return f"{_VERSION}.{payload}.{_mac(key, payload)}"


def verify(key: bytes, token: str, now: datetime) -> ShareClaim:
    parts = token.split(".") if len(token) <= MAX_TOKEN_CHARS else []
    if len(parts) != 3 or parts[0] != _VERSION:
        raise BadShareToken
    _, payload, mac = parts
    # The MAC is checked before the payload is even decoded: nothing forged is parsed.
    if not hmac.compare_digest(mac.encode(), _mac(key, payload).encode()):
        raise BadShareToken
    try:
        resource_id, owner_id, expires = json.loads(_unb64(payload))
        expires_at = datetime.fromtimestamp(int(expires), UTC)
    except (ValueError, TypeError) as exc:  # cannot happen with our own signature
        raise BadShareToken from exc
    if expires_at <= now:
        raise ExpiredShareToken
    return ShareClaim(str(resource_id), str(owner_id), expires_at)
