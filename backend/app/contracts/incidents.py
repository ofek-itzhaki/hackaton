from __future__ import annotations

from typing import Literal, Protocol

from pydantic import BaseModel, Field

# A new incident is "unknown" until the evidence classifies it.
Scenario = Literal["network", "ha", "server", "unknown"]


class Start(BaseModel):
    incident_id: str


class Run(Start):
    id: str
    status: Literal["running", "completed", "failed"]
    created_at: str


class Incident(BaseModel):
    id: str
    datacenter_id: str
    scenario: Scenario
    title: str
    severity: Literal["critical", "warning"]
    status: Literal["open", "resolved"]
    opened_at: str
    # What the alert named. Empty when the alert did not say.
    component: str | None = None
    service: str | None = None
    path: Literal["a", "b", "shared"] | None = None
    # The measured run. An investigation is identified by latest_run.id.
    telemetry_run_id: str | None = None
    # "Under investigation" is derived from latest_run.status == "running".
    latest_run: Run | None = None


class Datacenter(BaseModel):
    id: str
    name: str
    location: str
    open_incidents: int = 0
    # The newest open incident, shown as the notification on the datacenter card.
    alert: Incident | None = None


class Event(BaseModel):
    seq: int
    type: Literal[
        "investigation.started",
        "agent.thinking",
        "tool.started",
        "tool.completed",
        "investigation.completed",
        "investigation.failed",
    ]
    label: str
    step: int | None = None
    detail: str | None = None


class Alert(BaseModel):
    fingerprint: str = Field(min_length=1, max_length=128)
    startsAt: str = Field(min_length=1, max_length=64)
    labels: dict[str, str]
    status: Literal["firing", "resolved"] = "firing"


class Webhook(BaseModel):
    alerts: list[Alert] = Field(min_length=1, max_length=30)


class IncidentProvider(Protocol):
    def datacenters(self) -> list[Datacenter]: ...
    def list(self, datacenter_id: str | None = None) -> list[Incident]: ...
    def get(self, incident_id: str) -> Incident: ...
    def reopen(self, incident_id: str, opened_at: str) -> None: ...
    def resolve(self, incident_id: str) -> None: ...
    def start(self, incident: Incident, dedup: str | None = None) -> tuple[Run, bool]: ...
    def get_run(self, run_id: str) -> Run: ...
    def events(self, run_id: str, after: int) -> list[Event]: ...
    def record(self, run_id: str, event: Event) -> None: ...
    def runs(self, incident_id: str) -> list[Run]: ...
