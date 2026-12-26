"""``POST /reports``: public for the web (PWA), or with a device token (Android)."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Request, Response, status

from app.api.deps import OptionalDevice, State, client_ip
from app.incidents import alerts, reports
from app.incidents.schemas import ReportIn, ReportOut

router = APIRouter(tags=["reports"])


@router.post("/reports", status_code=status.HTTP_201_CREATED)
def create_report(
    body: ReportIn,
    request: Request,
    response: Response,
    state: State,
    device: OptionalDevice,
    tasks: BackgroundTasks,
) -> ReportOut:
    out = reports.submit(state, body, device, client_ip(request, state))
    if out.incident.state in alerts.ALERTABLE:  # fusion may have just confirmed it (#75)
        tasks.add_task(alerts.alert_confirmed, state, out.incident.id)
    if not out.created:
        response.status_code = status.HTTP_200_OK  # a retry of a report we already have
    return ReportOut(
        report_id=out.report_id,
        incident_id=out.incident.id,
        incident_state=out.incident.state,
        confirmations=out.confirmations,
    )
