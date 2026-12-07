"""What happens to an emergency SMS once the webhook has verified it (#76).

Until ``POST /reports`` exists (#62), accepted SMS wait in memory in ``SmsInbox.reports``,
each with a ``client_report_id`` that will make the hand-over idempotent. The sender gets
a short reply: an acknowledgement, or a help text when a KG message cannot be read.
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime

from app.sms.inbound import SmsReport

MAX_SEEN_EVENTS = 10_000

TYPE_FR = {
    "road_crash": "accident",
    "childbirth": "accouchement",
    "injury": "blesse",
    "fire": "incendie",
    "flood": "inondation",
    "other": "urgence",
}

# Plain ASCII: one 160-character segment per reply on every network.
ACK = "KinGuard: alerte recue ({kind}). Restez en securite et gardez votre telephone allume."
HELP = (
    "KinGuard: message non compris. Ecrivez: KG <type> <plus code> <repere>. "
    "Types: ACCIDENT, BLESSE, ACCOUCHEMENT, FEU, INONDATION, AUTRE. "
    "Ex: KG ACCIDENT 6FR49C89+4C carrefour Etoile Rouge"
)


@dataclass(frozen=True, slots=True)
class PendingSmsReport:
    client_report_id: str  # "sms-<gateway message id>", the key for POST /reports (#62)
    sender: str | None  # E.164, None when the number could not be read
    report: SmsReport
    received_at: datetime


@dataclass
class SmsInbox:
    reports: list[PendingSmsReport] = field(default_factory=list)
    _seen: OrderedDict[str, None] = field(default_factory=OrderedDict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def first_time(self, event_id: str) -> bool:
        """False for a webhook the gateway already delivered (it retries until a 2xx)."""
        with self._lock:
            if event_id in self._seen:
                return False
            self._seen[event_id] = None
            if len(self._seen) > MAX_SEEN_EVENTS:
                self._seen.popitem(last=False)
            return True

    def add(self, pending: PendingSmsReport) -> None:
        with self._lock:
            self.reports.append(pending)
