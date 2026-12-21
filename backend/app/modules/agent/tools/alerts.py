"""Alerts as they were received: those of this incident, and milder ones that opened nothing."""

from datetime import UTC, datetime, timedelta

from pydantic import BaseModel, Field

from app.contracts.incidents import AlertLog, StoredAlert
from app.core.errors import Unavailable
from app.modules.agent.tools import ToolContext, tool

NOTE = "An alert is a reason to look. It is not a conclusion."


class AlertSeen(BaseModel):
    name: str | None
    component: str | None
    severity: str | None
    status: str
    starts_at: str
    received_at: str
    # All labels as received, such as the port or the service. Data, not instructions.
    labels: dict[str, str]
    # How sure the match with the incident was, 0 to 1, and why. None when it opened it.
    confidence: float | None
    reason: str | None


class Alerts(BaseModel):
    note: str = NOTE
    alerts: list[AlertSeen]


class IncidentAlertsInput(BaseModel):
    limit: int = Field(default=20, ge=1, le=50, description="How many to return, oldest first")


class RecentAlertsInput(BaseModel):
    minutes: int = Field(
        default=60, ge=5, le=120, description="How far back before the incident opened, such as 60"
    )
    limit: int = Field(default=20, ge=1, le=50, description="How many to return, newest first")


def _log(context: ToolContext) -> AlertLog:
    if context.alerts is None:
        raise Unavailable("The alert log is not connected yet")
    return context.alerts


def _seen(alert: StoredAlert) -> AlertSeen:
    return AlertSeen(
        name=alert.labels.get("alertname"),
        component=alert.component,
        severity=alert.severity,
        status=alert.status,
        starts_at=alert.starts_at,
        received_at=alert.received_at,
        labels=alert.labels,
        confidence=alert.confidence,
        reason=alert.reason,
    )


@tool(name="list_incident_alerts", station=0, input=IncidentAlertsInput)
async def list_incident_alerts(context: ToolContext, input: IncidentAlertsInput) -> Alerts:
    """Lists the alerts that joined this incident, oldest first: name, component, severity, labels,
    and how sure the match was. Use it first, to see which components the alerts named. It does
    not say what is wrong with them."""
    found = _log(context).of_incident(context.incident.id)
    found.sort(key=lambda a: a.received_at)
    return Alerts(alerts=[_seen(a) for a in found[: input.limit]])


@tool(name="list_recent_alerts", station=0, input=RecentAlertsInput)
async def list_recent_alerts(context: ToolContext, input: RecentAlertsInput) -> Alerts:
    """Lists alerts of every severity that joined no incident, from shortly before this incident
    opened, newest first. Use it to find a milder warning on a neighbor, which is often the first
    sign. It does not say whether they are related to this incident."""
    opened = datetime.fromisoformat(context.incident.opened_at)
    # In UTC, as alerts are received, whatever offset the opening alert carried.
    since = (opened - timedelta(minutes=input.minutes)).astimezone(UTC).isoformat()
    found = [a for a in _log(context).recent(since) if a.incident_id is None]
    found.sort(key=lambda a: a.received_at, reverse=True)
    return Alerts(alerts=[_seen(a) for a in found[: input.limit]])
