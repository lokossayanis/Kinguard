"""Who is alerted by SMS when an incident is confirmed (#75).

**The nearest trained responders** (zem drivers who volunteered and are on duty): the
``responder_max`` nearest within ``responder_radius_m``, once per incident, for a crash or
an injury only. The SMS says what, how far and where, never who. The store remembers who
was asked (``claim_responders``), so neither a retry nor a restart alerts anyone twice.

**The victim's relative.** Who: the trusted person saved in the settings of each paired phone that reported as the
victim (SOS). Witnesses' relatives are never alerted. What: one SMS with a signed link
to the incident's page (``/i/{token}``, audience "relative", valid 72 h).

When: right after anything that can confirm an incident (a report through fusion, a
dispatcher's confirmation or assignment), in the background. Each relative gets one SMS
per incident: the key ``incident:phone`` is remembered, and an incident confirmed more
than ``ALERT_WINDOW`` ago is never alerted, so a restart cannot replay old alerts.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from datetime import UTC, datetime, timedelta

from app.incidents import share
from app.sms.intake import TYPE_FR
from app.sms.sender import SmsError
from app.state import AppState
from app.store.models import IncidentDetail, IncidentState, IncidentType

logger = logging.getLogger("kinguard.alerts")

ALERT_WINDOW = timedelta(minutes=10)
ALERTABLE: frozenset[IncidentState] = frozenset({"confirmed", "assigned", "en_route", "arrived"})
# Plain ASCII so the link is the only long part. ~2 SMS segments with the link.
RELATIVE_SMS = "KinGuard: alerte confirmee pour {name} ({kind}). Suivez l'intervention: {url}"

# Once help has arrived nobody else is called; births and fires need other skills.
RESPONDER_STATES: frozenset[IncidentState] = frozenset({"confirmed", "assigned", "en_route"})
RESPONDER_TYPES: frozenset[IncidentType] = frozenset({"road_crash", "injury"})
# One 160-character segment, whatever the landmark.
RESPONDER_SMS = (
    "KG ALERTE: {kind} a {distance} m, {place}. Ne deplacez pas la victime. Repondez OUI ou NON"
)
LANDMARK_MAX = 50


def alert_confirmed(state: AppState, incident_id: str) -> None:
    """Everything a confirmation triggers. Responders first: their minutes count."""
    alert_responders(state, incident_id)
    alert_relatives(state, incident_id)


def _just_confirmed(state: AppState, incident_id: str, now: datetime) -> IncidentDetail | None:
    detail = state.store.incident_detail(incident_id)
    if detail is None or detail.incident.state not in ALERTABLE:
        return None
    confirmed_at = next((e.at for e in detail.events if e.state == "confirmed"), None)
    if confirmed_at is None or now - confirmed_at > ALERT_WINDOW:
        return None
    return detail


def _place(detail: IncidentDetail) -> str:
    """The first landmark a witness gave, else a map link. Landmarks are free text typed by
    anyone: plain ASCII without links or phone numbers, cut to keep the SMS in one segment."""
    for report in detail.reports:
        text = unicodedata.normalize("NFKD", report.landmark or "")
        text = text.encode("ascii", "ignore").decode()
        text = re.sub(r"\+?\d(?:[ .-]?\d){7,}", " ", text)
        text = re.sub(r"[^A-Za-z0-9 ,'-]+", " ", text)
        text = " ".join(text.split())[:LANDMARK_MAX].strip(" ,'-")
        if text:
            return text
    return f"https://maps.google.com/?q={detail.incident.lat:.5f},{detail.incident.lon:.5f}"


def alert_responders(state: AppState, incident_id: str, now: datetime | None = None) -> int:
    """Alert the nearest responders; returns how many SMS were sent. Never raises on SMS
    errors: a responder the gateway could not reach is not shown as alerted."""
    now = now or datetime.now(UTC)
    detail = _just_confirmed(state, incident_id, now)
    if (
        detail is None
        or detail.incident.state not in RESPONDER_STATES
        or detail.incident.type not in RESPONDER_TYPES
    ):
        return 0
    s = state.settings
    claimed = state.store.claim_responders(incident_id, s.responder_radius_m, s.responder_max, now)
    sent = 0
    for alert in claimed:
        text = RESPONDER_SMS.format(
            kind=TYPE_FR[detail.incident.type],
            distance=max(10, 10 * round(alert.distance_m / 10)),
            place=_place(detail),
        )
        try:
            state.sms.send(alert.responder.phone, text)
            sent += 1
        except SmsError:  # logged by the sender, without the number
            state.store.drop_responder_alert(incident_id, alert.responder.id)
    if claimed:
        logger.info("responders alerted for %s (%d of %d SMS)", incident_id, sent, len(claimed))
    return sent


def alert_relatives(state: AppState, incident_id: str, now: datetime | None = None) -> int:
    """Send the SMS that are due; returns how many were sent. Never raises on SMS errors."""
    now = now or datetime.now(UTC)
    detail = _just_confirmed(state, incident_id, now)
    if detail is None:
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
