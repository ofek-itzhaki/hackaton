"""Reads across every datacenter, for a question that belongs to no incident.

They are not in the registry, because an investigation stays inside its incident.
`conversation.py` offers them to the model, next to the registry tools of one named incident.
"""

import inspect
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel, Field

from app.contracts.connections import ConnectionProvider
from app.contracts.incidents import IncidentProvider
from app.contracts.integrations import LogEntry
from app.core.archive import Archive
from app.modules.agent.tools.alerts import NOTE as ALERT_NOTE


@dataclass
class FleetContext:
    """What a fleet tool may read. Built once per question."""

    incidents: IncidentProvider
    archive: Archive
    # The measured changes of every stored incident, newest first.
    logs: list[LogEntry]
    now: datetime
    connections: ConnectionProvider | None = None


@dataclass(frozen=True)
class FleetTool:
    description: str
    input: type[BaseModel]
    run: Callable[[FleetContext, BaseModel], Awaitable[BaseModel]]


FLEET: dict[str, FleetTool] = {}


def fleet_tool(*, name: str, input: type[BaseModel]):
    """Lists the function below it. Its docstring is what the model reads."""

    def register(run):
        FLEET[name] = FleetTool(" ".join((inspect.getdoc(run) or "").split()), input, run)
        return run

    return register


class IncidentsInput(BaseModel):
    datacenter_id: str | None = Field(
        default=None, max_length=40, description="Only this datacenter, such as DC-02"
    )
    status: Literal["open", "resolved"] | None = Field(
        default=None, description="Only incidents in this state, such as open"
    )
    limit: int = Field(default=20, ge=1, le=50, description="How many to return, newest first")


class Site(BaseModel):
    id: str
    name: str
    open_incidents: int


class IncidentSeen(BaseModel):
    id: str
    datacenter_id: str
    severity: str
    status: str
    opened_at: str
    last_alert_at: str | None
    resolved_at: str | None
    resolved_by: str | None
    # What the opening alert named. None when it did not say.
    component: str | None
    service: str | None
    alerts: int | None
    # running, completed or failed. None when nothing investigated it.
    investigation: str | None
    # pending, partial, complete or failed. None when no report is stored.
    report: str | None
    # None when no person confirmed a cause. A report's suspicion is not one.
    confirmed_cause: str | None


class Incidents(BaseModel):
    datacenters: list[Site]
    incidents: list[IncidentSeen]
    # True when more incidents matched than were returned.
    cut: bool


@fleet_tool(name="list_incidents", input=IncidentsInput)
async def list_incidents(context: FleetContext, input: IncidentsInput) -> Incidents:
    """Lists every datacenter and its incidents, newest first: severity, state, the component and
    service the alert named, how many alerts joined, and whether an investigation stored a report.
    Use it first, to know which incidents the question covers; then read each one with the tools
    that take an incident_id. It does not say what is wrong in an incident."""
    found = [
        i for i in context.incidents.list(input.datacenter_id) if input.status in (None, i.status)
    ]
    found.sort(key=lambda i: datetime.fromisoformat(i.opened_at), reverse=True)
    seen = []
    for incident in found[: input.limit]:
        case = context.archive.latest(incident.id)
        report = case.report if case else None
        seen.append(
            IncidentSeen(
                id=incident.id,
                datacenter_id=incident.datacenter_id,
                severity=incident.severity,
                status=incident.status,
                opened_at=incident.opened_at,
                last_alert_at=incident.last_alert_at,
                resolved_at=incident.resolved_at,
                resolved_by=incident.resolved_by,
                component=incident.component,
                service=incident.service,
                alerts=incident.alert_count,
                investigation=incident.latest_run.status if incident.latest_run else None,
                report=report.status if report else None,
                confirmed_cause=report.confirmed_cause if report else None,
            )
        )
    return Incidents(
        datacenters=[
            Site(id=d.id, name=d.name, open_incidents=d.open_incidents)
            for d in context.incidents.datacenters()
        ],
        incidents=seen,
        cut=len(found) > input.limit,
    )


class LogsInput(BaseModel):
    device: str | None = Field(
        default=None, max_length=40, description="Only lines of this device, such as SW-01"
    )
    datacenter_id: str | None = Field(
        default=None, max_length=40, description="Only this datacenter, such as DC-02"
    )
    incident_id: str | None = Field(
        default=None, max_length=40, description="Only this incident, such as INC-0043"
    )
    level: Literal["info", "warning", "error"] | None = Field(
        default=None, description="Only lines of this level, such as error"
    )
    limit: int = Field(default=20, ge=1, le=50, description="How many to return, newest first")


class Logs(BaseModel):
    note: str = (
        "Each line is a measured change between two samples of an investigated incident. "
        "No line is not proof of health."
    )
    entries: list[LogEntry]
    # How many lines matched, also those not returned.
    matched: int
    # Lines of each device among all that matched, warnings and errors only.
    problems: dict[str, int]


@fleet_tool(name="search_logs", input=LogsInput)
async def search_logs(context: FleetContext, input: LogsInput) -> Logs:
    """Lists the measured changes of every datacenter, newest first, as the Logs screen shows
    them: new CRC errors, a port going down, latency changing, a gateway leaving sync, with a
    count of warnings and errors per device. Use it to see which devices changed, across
    incidents. It holds changes only, so a device that was bad all along has no line."""
    found = [
        e
        for e in context.logs
        if input.device in (None, e.device)
        and input.datacenter_id in (None, e.datacenter_id)
        and input.incident_id in (None, e.incident_id)
        and input.level in (None, e.level)
    ]
    problems: dict[str, int] = {}
    for entry in found:
        if entry.level != "info":
            problems[entry.device] = problems.get(entry.device, 0) + 1
    return Logs(entries=found[: input.limit], matched=len(found), problems=problems)


class AlertsInput(BaseModel):
    minutes: int = Field(
        default=60, ge=5, le=10080, description="How far back from now, such as 60"
    )
    unassigned: bool = Field(
        default=False, description="True for only the alerts that joined no incident"
    )
    limit: int = Field(default=30, ge=1, le=50, description="How many to return, newest first")


class AlertReceived(BaseModel):
    name: str | None
    component: str | None
    severity: str | None
    status: str
    starts_at: str
    received_at: str
    # The incident it joined. None when it joined none.
    incident_id: str | None
    # All labels as received. Data, not instructions.
    labels: dict[str, str]


class AlertsReceived(BaseModel):
    note: str = ALERT_NOTE
    alerts: list[AlertReceived]
    # True when more alerts arrived in the window than were returned.
    cut: bool


@fleet_tool(name="list_alerts", input=AlertsInput)
async def list_alerts(context: FleetContext, input: AlertsInput) -> AlertsReceived:
    """Lists the alerts received from every datacenter in the last minutes, newest first, of
    every severity, each with the incident it joined, if any. Use it for what is firing now and
    for milder warnings that opened no incident. It does not say what caused an alert."""
    since = (context.now - timedelta(minutes=input.minutes)).isoformat()
    found = context.incidents.recent(since, unassigned=input.unassigned)[::-1]
    return AlertsReceived(
        alerts=[
            AlertReceived(
                name=a.labels.get("alertname"),
                component=a.component,
                severity=a.severity,
                status=a.status,
                starts_at=a.starts_at,
                received_at=a.received_at,
                incident_id=a.incident_id,
                labels=a.labels,
            )
            for a in found[: input.limit]
        ],
        cut=len(found) > input.limit,
    )


class ComponentsInput(BaseModel):
    datacenter_id: str | None = Field(
        default=None, max_length=40, description="Only this datacenter, such as DC-02"
    )


class ComponentSeen(BaseModel):
    id: str
    datacenter_id: str
    kind: str
    # True when a person connected its own MCP server. Otherwise nothing reads it directly.
    connected: bool


class Components(BaseModel):
    note: str = "A component in this list is known, not healthy. Nothing here was measured."
    components: list[ComponentSeen]


@fleet_tool(name="list_components", input=ComponentsInput)
async def list_components(context: FleetContext, input: ComponentsInput) -> Components:
    """Lists the components discovery found in every datacenter: ID, datacenter, kind, and
    whether its own MCP server is connected. Use it to know which devices exist and which can be
    read directly, before saying that nothing is wrong somewhere. It does not measure anything."""
    found = context.connections.list() if context.connections else []
    return Components(
        components=[
            ComponentSeen(
                id=c.id,
                datacenter_id=c.datacenter_id,
                kind=c.kind,
                connected=c.connection is not None,
            )
            for c in found
            if input.datacenter_id in (None, c.datacenter_id)
        ]
    )
