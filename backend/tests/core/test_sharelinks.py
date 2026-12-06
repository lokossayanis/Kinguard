"""Signed links: forged, tampered and expired tokens are refused."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.core.sharelinks import (
    SHARE_TTL,
    BadShareToken,
    ExpiredShareToken,
    share_key,
    sign,
    verify,
)

KEY = share_key(b"s" * 40)
NOW = datetime(2026, 12, 12, 18, 0, tzinfo=UTC)


def test_a_signed_link_opens_until_it_expires():
    token = sign(KEY, "inc_1", "usr_1", NOW + SHARE_TTL)
    claim = verify(KEY, token, NOW)
    assert (claim.resource_id, claim.owner_id) == ("inc_1", "usr_1")
    with pytest.raises(ExpiredShareToken):
        verify(KEY, token, NOW + SHARE_TTL + timedelta(seconds=1))


@pytest.mark.parametrize(
    "mutate",
    [
        lambda t: t[:-2] + ("AA" if not t.endswith("AA") else "BB"),
        lambda t: "v2" + t[2:],
        lambda t: t.replace(".", "", 1),
        lambda t: t + "x" * 600,
    ],
)
def test_a_tampered_link_is_refused(mutate):
    token = sign(KEY, "inc_1", "usr_1", NOW + SHARE_TTL)
    with pytest.raises(BadShareToken):
        verify(KEY, mutate(token), NOW)


def test_another_key_cannot_open_a_link():
    token = sign(KEY, "inc_1", "usr_1", NOW + SHARE_TTL)
    with pytest.raises(BadShareToken):
        verify(share_key(b"t" * 40), token, NOW)
