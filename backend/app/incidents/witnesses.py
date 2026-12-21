"""How many people is that, really? (#72)

Fusion confirms an incident when independent people report it. A phone, a browser and a
private window are three senders but can be one person, so senders are grouped into
**witnesses** before anything is counted:

- phones paired on the same account are one witness (``witness_of``), except the phones the
  team vouched for (partner drivers, responders): a fleet pairs all its drivers on one account;
- anonymous web reports from the same network are one witness: a browser identity costs one
  click on "new private window", a second internet connection does not;
- an anonymous web report from the network of a paired phone adds nothing to that phone.

The price, on purpose: two real web witnesses behind one connection count once, so their
incident waits for a third person or for the dispatcher, who sees both reports anyway.
SMS senders are their own witness: a number is tied to a SIM and the sender's network is
unknown.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
from collections.abc import Sequence
from datetime import timedelta
from typing import Protocol

_LABEL = b"kinguard/network/v1"
_IPV6_PREFIX = 64  # what one subscriber gets: the rest of the address changes at will
_ANONYMOUS = "web:"
# The network hash only serves while an incident is being confirmed: both stores forget it
# once it is this old, at the next report.
NETWORK_KEY_TTL = timedelta(days=1)


class Sender(Protocol):
    """What grouping needs to know of a report (``Report`` and ``fusion.Sighting``)."""

    @property
    def witness(self) -> str: ...
    @property
    def network_key(self) -> str | None: ...


def witness_of(reporter_key: str, user_id: str | None, *, vouched: bool) -> str:
    """The person behind a sender: the account of an ordinary paired phone, else itself."""
    return reporter_key if user_id is None or vouched else f"usr:{user_id}"


def network_secret(secret: bytes) -> bytes:
    return hmac.new(secret, _LABEL, hashlib.sha256).digest()


def network_of(key: bytes, client_ip: str) -> str | None:
    """Keyed hash of the sender's network, or None when the address says nothing about the
    sender (private, loopback, not an IP: local development, or a proxy that hides it).
    The address itself is never stored."""
    try:
        ip = ipaddress.ip_address(client_ip)
    except ValueError:
        return None
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if not ip.is_global:
        return None
    if ip.version == 6:
        network = str(ipaddress.ip_network((ip, _IPV6_PREFIX), strict=False))
    else:
        network = str(ip)
    return "net:" + hmac.new(key, network.encode(), hashlib.sha256).hexdigest()[:40]


def independent[S: Sender](reports: Sequence[S]) -> list[list[S]]:
    """The reports grouped by witness. A browser stands for the network of its first report:
    moving between networks never makes a second witness, nor joins two other people."""
    phone_on: dict[str, str] = {}  # network → the identified witness first seen on it
    home: dict[str, str] = {}  # browser → its network, or itself when unknown
    for r in reports:
        if r.witness.startswith(_ANONYMOUS):
            home.setdefault(r.witness, r.network_key or r.witness)
        elif r.network_key:
            phone_on.setdefault(r.network_key, r.witness)

    groups: dict[str, list[S]] = {}
    for r in reports:
        place = home.get(r.witness)
        person = r.witness if place is None else phone_on.get(place, place)
        groups.setdefault(person, []).append(r)
    return list(groups.values())


def count(reports: Sequence[Sender]) -> int:
    """Independent witnesses: the ``confirmations`` shown everywhere."""
    return len(independent(reports))
