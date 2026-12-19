"""Inbound SMS webhook: SMSGate posts every SMS the gateway phone receives (#76).

Public path (no device token) but signed: ``app.sms.signature`` checks every call. The
route does not exist while no signing key is configured.

The gateway phone also has a personal line, so most SMS are not for us. They are dropped
without logging their content: wrong SIM slot, or text not starting with ``KG``.
"""

from __future__ import annotations

import contextlib
import logging
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Header, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ValidationError

from app.api.deps import State
from app.core.errors import InvalidPayload, NotFound, RateLimited, Unauthorized
from app.core.phones import parse_phone
from app.incidents import alerts
from app.sms import signature
from app.sms.inbound import BadSms, parse
from app.sms.intake import ACK, HELP, TYPE_FR, submit
from app.sms.sender import SmsError, SmsSender
from app.state import AppState

logger = logging.getLogger("kinguard.sms")
router = APIRouter(tags=["sms"])

INBOUND_PATH = "/sms/inbound"


class ReceivedSms(BaseModel):
    message: str
    sender: str
    messageId: str | None = None  # noqa: N815 (SMSGate's field names)
    simNumber: int | None = None  # noqa: N815


class GatewayEvent(BaseModel):
    id: str
    event: str
    payload: dict


@router.post(INBOUND_PATH)
async def inbound(
    request: Request,
    state: State,
    tasks: BackgroundTasks,
    x_signature: Annotated[str | None, Header()] = None,
    x_timestamp: Annotated[str | None, Header()] = None,
) -> dict:
    key = state.settings.smsgate_signing_key
    if key is None:
        raise NotFound("Not found")
    body = await request.body()
    try:
        signature.verify(
            key.get_secret_value().encode(), body, x_timestamp, x_signature, datetime.now(UTC)
        )
    except signature.BadSignature as exc:
        raise Unauthorized("Missing or invalid signature") from exc

    try:
        event = GatewayEvent.model_validate_json(body)
        if event.event != "sms:received":
            return {"status": "ignored"}
        sms = ReceivedSms.model_validate(event.payload)
    except ValidationError as exc:
        raise InvalidPayload("Not an SMSGate event") from exc

    if not state.sms_seen.first_time(event.id):
        return {"status": "duplicate"}
    wanted_sim = state.settings.smsgate_sim_number
    if wanted_sim is not None and sms.simNumber != wanted_sim:
        return {"status": "ignored"}

    s = state.settings
    sender = parse_phone(sms.sender, "BJ")
    try:
        report = parse(sms.message, s.sms_ref_lat, s.sms_ref_lon)
    except BadSms as exc:
        _reply(state, tasks, sender, HELP)
        return {"status": "rejected", "reason": exc.code}
    if report is None:
        return {"status": "ignored"}

    try:
        # The store is synchronous (psycopg): keep it off the event loop.
        out = await run_in_threadpool(
            submit, state, report, sender or sms.sender, sms.messageId or event.id,
            datetime.now(UTC),
        )  # fmt: skip
    except RateLimited:
        return {"status": "rate_limited"}  # a 2xx, or the gateway would retry it
    logger.info("emergency SMS accepted: %s", report.type)
    if out.incident.state in alerts.ALERTABLE:  # fusion may have just confirmed it (#75)
        tasks.add_task(alerts.alert_relatives, state, out.incident.id)
    _reply(state, tasks, sender, ACK.format(kind=TYPE_FR[report.type]))
    return {"status": "accepted", "type": report.type, "incident_id": out.incident.id}


def _reply(state: AppState, tasks: BackgroundTasks, to: str | None, text: str) -> None:
    """Send after the response: the gateway wants its 2xx fast. Capped per sender, since
    each reply costs an SMS and anyone can text the number."""
    if to is None or state.sms_replies.take(to) is not None:
        return
    tasks.add_task(_send, state.sms, to, text)


def _send(sms: SmsSender, to: str, text: str) -> None:
    with contextlib.suppress(SmsError):  # logged by the sender; the report itself is kept
        sms.send(to, text)
