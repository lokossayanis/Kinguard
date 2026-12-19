"""Stable pseudonymous key for a web (PWA) reporter.

The PWA draws a random ``client_id`` once and keeps it in local storage. The server stores
only a keyed hash of it, so a database reader cannot replay it as a ``client_id``. The
key is derived from the service secret under a fixed label, like signed links.
"""

from __future__ import annotations

import hashlib
import hmac

_LABEL = b"kinguard/web-reporter/v1"


def reporter_key_secret(secret: bytes) -> bytes:
    return hmac.new(secret, _LABEL, hashlib.sha256).digest()


def web_reporter_key(key: bytes, client_id: str) -> str:
    return "web:" + hmac.new(key, client_id.encode(), hashlib.sha256).hexdigest()[:40]


def sms_reporter_key(key: bytes, phone_e164: str) -> str:
    """Same idea for an SMS sender (#76): the number itself is never stored as the key."""
    return "sms:" + hmac.new(key, phone_e164.encode(), hashlib.sha256).hexdigest()[:40]
