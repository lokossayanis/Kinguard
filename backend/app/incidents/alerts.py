"""Alert the victim's relative when an incident is confirmed (#75).

Who: the trusted person saved in the settings of each paired phone that reported as the
victim (SOS). Witnesses' relatives are never alerted. What: one SMS with a signed link
to the incident's page (``/i/{token}``, audience "relative", valid 72 h).

When: right after anything that can confirm an incident (a report through fusion, a
dispatcher's confirmation or assignment), in the background. Each relative gets one SMS
per incident: the key ``incident:phone`` is remembered, and an incident confirmed more
than ``ALERT_WINDOW`` ago is never alerted, so a restart cannot replay old alerts.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from app.incidents import share
from app.sms.intake import TYPE_FR
from app.sms.sender import SmsError
from app.state import AppState
from app.store.models import IncidentState

logger = logging.getLogger("kinguard.alerts")

ALERT_WINDOW = timedelta(minutes=10)
ALERTABLE: frozenset[IncidentState] = frozenset({"confirmed", "assigned", "en_route", "arrived"})
# Plain ASCII so the link is the only long part. ~2 SMS segments with the link.
RELATIVE_SMS = "KinGuard: alerte confirmee pour {name} ({kind}). Suivez l'intervention: {url}"


def alert_relatives(state: AppState, incident_id: str, now: datetime | None = None) -> int:
    """Send the SMS that are due; returns how many were sent. Never raises on SMS errors."""
    now = now or datetime.now(UTC)
    detail = state.store.incident_detail(incident_id)
    if detail is None or detail.incident.state not in ALERTABLE:
        return 0
    confirmed_at = next((e.at for e in detail.events if e.state == "confirmed"), None)
    if confirmed_at is None or now - confirmed_at > ALERT_WINDOW:
        return 0
    web = state.settings.public_web_url
    if not web:
        logger.warning("relative alert skipped: KINGUARD_PUBLIC_WEB_URL is not set")
        return 0

    sent = 0
    for report in detail.reports:
        if report.role != "victim" or report.device_id is None:
            continue
        device = state.store.get_device(report.device_id)
        user = state.store.get_user(device.user_id) if device else None
        person = user.settings.trusted_person if user else None
        if user is None or person is None:
            continue
        if not state.relatives_alerted.first_time(f"{incident_id}:{person.phone}"):
            continue
        link = share.issue(state.share_key, incident_id, "relative", now)
        text = RELATIVE_SMS.format(
            name=user.name, kind=TYPE_FR[detail.incident.type], url=f"{web}{link.path}"
        )
        try:
            state.sms.send(person.phone, text)
            sent += 1
        except SmsError:
            pass  # logged by the sender, without the number
    if sent:
        logger.info("relative alert sent for %s (%d SMS)", incident_id, sent)
    return sent
