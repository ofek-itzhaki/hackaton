from __future__ import annotations

from typing import Literal, Protocol

from pydantic import BaseModel, Field

Scenario = Literal["network", "ha", "server"]


class Incident(BaseModel):
    id: str
    scenario: Scenario
    title: str
    run_id: str


class Start(BaseModel):
    incident_id: str


class Run(Start):
    id: str
    status: Literal["running", "completed", "failed"]
    created_at: str


class Event(BaseModel):
    seq: int
    type: Literal[
        "investigation.started",
        "tool.started",
        "tool.completed",
        "investigation.completed",
        "investigation.failed",
    ]
    label: str
    step: int | None = None


class Alert(BaseModel):
    fingerprint: str = Field(min_length=1, max_length=128)
    startsAt: str = Field(min_length=1, max_length=64)
    labels: dict[str, str]
    status: Literal["firing", "resolved"] = "firing"


class Webhook(BaseModel):
    alerts: list[Alert] = Field(min_length=1, max_length=30)


class IncidentProvider(Protocol):
    def list(self) -> list[Incident]: ...
    def get(self, incident_id: str) -> Incident: ...
    def start(self, incident: Incident, dedup: str | None = None) -> tuple[Run, bool]: ...
    def get_run(self, run_id: str) -> Run: ...
    def events(self, run_id: str, after: int) -> list[Event]: ...
    def record(self, run_id: str, event: Event) -> None: ...
    def runs(self, incident_id: str) -> list[Run]: ...
