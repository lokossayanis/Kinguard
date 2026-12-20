"""Check that an inbound SMS webhook really comes from our SMSGate phone (#76).

SMSGate signs each call: ``X-Signature`` is the hex HMAC-SHA256 of the raw body followed
by ``X-Timestamp`` (Unix seconds), keyed with the signing key set in the app (Settings →
Webhooks → Signing Key). Without this check anyone could post fake emergencies.
"""

from __future__ import annotations

import hashlib
import hmac
from datetime import datetime

MAX_SKEW_S = 300  # the docs recommend refusing timestamps more than 5 minutes off


class BadSignature(Exception):
    """Missing, forged or replayed: the route answers 401."""


def sign(key: bytes, body: bytes, timestamp: str) -> str:
    return hmac.new(key, body + timestamp.encode(), hashlib.sha256).hexdigest()


def verify(key: bytes, body: bytes, timestamp: str | None, signature: str | None,
           now: datetime) -> None:  # fmt: skip
    if not timestamp or not signature or not timestamp.isdigit():
        raise BadSignature
    if abs(now.timestamp() - int(timestamp)) > MAX_SKEW_S:
        raise BadSignature
    if not hmac.compare_digest(signature.lower().encode(), sign(key, body, timestamp).encode()):
        raise BadSignature
