"""Inbound webhook signature: genuine calls pass, forged and replayed ones do not."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.sms.signature import MAX_SKEW_S, BadSignature, sign, verify

KEY = b"signing-key-from-the-app"
NOW = datetime(2026, 12, 12, 18, 0, tzinfo=UTC)
TS = str(int(NOW.timestamp()))
BODY = b'{"event":"sms:received","payload":{"message":"KG FIRE 6FR49C89+4C"}}'


def test_a_genuine_call_passes():
    verify(KEY, BODY, TS, sign(KEY, BODY, TS), NOW)
    verify(KEY, BODY, TS, sign(KEY, BODY, TS).upper(), NOW)  # hex case does not matter


def test_the_signature_matches_the_documented_recipe():
    import hashlib
    import hmac

    assert sign(KEY, BODY, TS) == hmac.new(KEY, BODY + TS.encode(), hashlib.sha256).hexdigest()


@pytest.mark.parametrize(
    ("body", "ts", "sig"),
    [
        (BODY + b" ", TS, None),  # body changed after signing
        (BODY, str(int(TS) + 1), None),  # timestamp changed after signing
        (BODY, TS, "0" * 64),  # forged
        (BODY, TS, ""),
        (BODY, None, None),
        (BODY, "abc", None),
    ],
)
def test_tampered_calls_are_refused(body, ts, sig):
    signature = sig if sig is not None else sign(KEY, BODY, TS)
    with pytest.raises(BadSignature):
        verify(KEY, body, ts, signature, NOW)


def test_old_or_future_calls_are_refused():
    for shift in (MAX_SKEW_S + 1, -MAX_SKEW_S - 1):
        ts = str(int((NOW + timedelta(seconds=shift)).timestamp()))
        with pytest.raises(BadSignature):
            verify(KEY, BODY, ts, sign(KEY, BODY, ts), NOW)


def test_another_key_is_refused():
    with pytest.raises(BadSignature):
        verify(b"other-key", BODY, TS, sign(KEY, BODY, TS), NOW)
