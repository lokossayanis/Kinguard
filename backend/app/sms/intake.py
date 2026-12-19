"""What happens to an emergency SMS once the webhook has verified it (#76).

It goes through the same service as ``POST /reports`` (``app.incidents.reports.submit``):
same rate limits, same fusion into incidents. The sender counts like a web witness, keyed
on a hash of their number. The sender gets a short reply: an acknowledgement, or a help
text when a KG message cannot be read.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from app.core.webreporter import sms_reporter_key
from app.incidents import reports
from app.incidents.schemas import PositionIn, ReportIn
from app.sms.inbound import SmsReport
from app.state import AppState
from app.store import ReportOutcome

_ID_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://kinguard/sms")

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


def submit(
    state: AppState, sms: SmsReport, sender: str, message_id: str, received_at: datetime
) -> ReportOutcome:
    """Record the SMS as a report. Raises RateLimited like ``POST /reports``.

    ``sender`` is the E.164 number, or the raw sender string when it is not a number.
    ``message_id`` makes a resent SMS land on the same report (stable UUID from it).
    """
    key = sms_reporter_key(state.reporter_secret, sender)
    body = ReportIn(
        type=sms.type,
        position=PositionIn(
            lat=sms.lat, lon=sms.lon, accuracy_m=sms.accuracy_m, source="manual",
            fixed_at=received_at,
        ),
        landmark=sms.landmark,
        role="witness",
        client_report_id=uuid.uuid5(_ID_NAMESPACE, message_id),
    )  # fmt: skip
    # All SMS reach us from the gateway's IP: the per-IP bucket is the sender's instead.
    return reports.submit(state, body, None, key, reporter=key)
