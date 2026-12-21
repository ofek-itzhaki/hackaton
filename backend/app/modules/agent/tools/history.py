"""Past incidents of this datacenter, read from their stored reports and alerts.

History suggests what to check. It never proves the cause of the incident under investigation,
and it never carries a past incident's scenario or title, which can name the fault.
"""

from datetime import datetime

from pydantic import BaseModel, Field

from app.contracts.incidents import Incident
from app.core.errors import InvalidInput, NotFound
from app.modules.agent.tools import ToolContext, tool

NOTE = "History suggests what to check. It does not prove the cause of this incident."
NO_ALERTS = "The alerts of past incidents are not stored yet."


class ListInput(BaseModel):
    component: str | None = Field(
        default=None, max_length=40, description="Only incidents that involved it, such as SW-01"
    )
    service: str | None = Field(
        default=None, max_length=40, description="Only incidents of this service, such as orders"
    )
    limit: int = Field(default=5, ge=1, le=10, description="How many to return, newest first")


class PastIncidentSummary(BaseModel):
    id: str
    opened_at: str
    status: str
    resolved_at: str | None
    component: str | None
    service: str | None
    # The components its alerts named. None when alerts are not stored.
    alert_components: list[str] | None
    has_report: bool
    # None when no person confirmed a cause.
    confirmed_cause: str | None


class ListOutput(BaseModel):
    note: str = NOTE
    incidents: list[PastIncidentSummary]
    missing: list[str]


class ReadInput(BaseModel):
    incident_id: str = Field(
        max_length=40, description="An ID from list_past_incidents, such as INC-0042"
    )


class PastFinding(BaseModel):
    title: str
    text: str
    tool: str
    result: dict


class PastAlert(BaseModel):
    name: str | None
    component: str | None
    severity: str | None
    starts_at: str


class PastIncident(BaseModel):
    note: str = NOTE
    id: str
    opened_at: str
    resolved_at: str | None
    resolved_by: str | None
    component: str | None
    service: str | None
    # None when alerts are not stored.
    alerts: list[PastAlert] | None
    report_status: str | None
    findings: list[PastFinding]
    # What that investigation could not check.
    not_checked: list[str]
    # None when no person confirmed a cause.
    confirmed_cause: str | None
    missing: list[str]


def _opened(incident: Incident) -> datetime:
    # Compared as times: an alert brings Grafana's own offset and precision.
    return datetime.fromisoformat(incident.opened_at)


def _past(context: ToolContext) -> list[Incident]:
    """Incidents of the same datacenter opened before this one, newest first."""
    now = context.incident
    found = [
        incident
        for incident in context.incidents.list(now.datacenter_id)
        if incident.id != now.id and _opened(incident) < _opened(now)
    ]
    return sorted(found, key=_opened, reverse=True)


def _alert_components(context: ToolContext, incident_id: str) -> list[str] | None:
    if context.alerts is None:
        return None
    found = {a.component for a in context.alerts.of_incident(incident_id) if a.component}
    return sorted(found)


@tool(name="list_past_incidents", station=4, input=ListInput)
async def list_past_incidents(context: ToolContext, input: ListInput) -> ListOutput:
    """Lists earlier incidents of this datacenter, newest first, with whether a report exists and
    the cause a person confirmed, if any. Use it once you know the suspect component or the
    affected service, to find what happened there before; then read one with read_past_incident.
    It does not describe the current incident."""
    found = []
    for incident in _past(context):
        components = _alert_components(context, incident.id)
        if input.component and input.component not in {incident.component, *(components or [])}:
            continue
        if input.service and input.service != incident.service:
            continue
        case = context.archive.latest(incident.id)
        report = case.report if case else None
        found.append(
            PastIncidentSummary(
                id=incident.id,
                opened_at=incident.opened_at,
                status=incident.status,
                resolved_at=incident.resolved_at,
                component=incident.component,
                service=incident.service,
                alert_components=components,
                has_report=report is not None,
                confirmed_cause=report.confirmed_cause if report else None,
            )
        )
        if len(found) == input.limit:
            break
    return ListOutput(incidents=found, missing=[NO_ALERTS] if context.alerts is None else [])


@tool(name="read_past_incident", station=4, input=ReadInput)
async def read_past_incident(context: ToolContext, input: ReadInput) -> PastIncident:
    """Returns one earlier incident of this datacenter: its alerts, the findings of its last report
    with the tool and result behind each, what was not checked, and the cause a person confirmed,
    if any. Use it after list_past_incidents, to see what was checked before and what helped. It
    does not prove the cause of the current incident."""
    if input.incident_id == context.incident.id:
        raise InvalidInput("This is the current incident. Read past incidents only.")
    incident = next((i for i in _past(context) if i.id == input.incident_id), None)
    if incident is None:
        raise NotFound(f"No earlier incident {input.incident_id} in this datacenter")
    case = context.archive.latest(incident.id)
    report = case.report if case else None
    alerts = None
    if context.alerts is not None:
        alerts = [
            PastAlert(
                name=a.labels.get("alertname"),
                component=a.component,
                severity=a.severity,
                starts_at=a.starts_at,
            )
            for a in context.alerts.of_incident(incident.id)
        ]
    missing = [] if report else ["No investigation of this incident stored a report."]
    if alerts is None:
        missing.append(NO_ALERTS)
    return PastIncident(
        id=incident.id,
        opened_at=incident.opened_at,
        resolved_at=incident.resolved_at,
        resolved_by=incident.resolved_by,
        component=incident.component,
        service=incident.service,
        alerts=alerts,
        report_status=report.status if report else None,
        findings=[
            PastFinding(title=f.title, text=f.text, tool=f.tool, result=f.result)
            for f in (report.findings if report else [])
        ],
        not_checked=report.missing if report else [],
        confirmed_cause=report.confirmed_cause if report else None,
        missing=missing,
    )
