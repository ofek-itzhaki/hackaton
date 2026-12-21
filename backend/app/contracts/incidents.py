from __future__ import annotations

from typing import Literal, Protocol

from pydantic import BaseModel, Field

# A new incident is "unknown" until the evidence classifies it.
Scenario = Literal["network", "ha", "server", "storage", "unknown"]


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
    alert_count: int | None = None
    # When the last alert joined. An alert can join until MATCH_FAR_S after it.
    last_alert_at: str | None = None
    resolved_at: str | None = None
    resolved_by: Literal["person", "measurements"] | None = None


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
    # Set when a tool failed. The check counts as not made.
    failed: bool | None = None


class Alert(BaseModel):
    fingerprint: str = Field(min_length=1, max_length=128)
    startsAt: str = Field(min_length=1, max_length=64)
    labels: dict[str, str]
    status: Literal["firing", "resolved"] = "firing"


class IncidentAlert(Alert):
    confidence: float | None = None
    reason: str | None = None


class ClassifiedAlert(Alert):
    """Internal Loki delivery. The webhook cannot supply its storage identity."""

    log_event_id: str


class PolledAlert(Alert):
    """An observed state change, with a stable source identity."""

    annotation_id: int
    changed_at: str


class Webhook(BaseModel):
    alerts: list[Alert] = Field(min_length=1, max_length=30)


class StoredAlert(BaseModel):
    """An alert as it was received. Every alert is stored, also one that joins no incident."""

    id: str
    fingerprint: str
    status: Literal["firing", "resolved"]
    starts_at: str
    received_at: str
    annotation_id: int | None = None
    changed_at: str | None = None
    labels: dict[str, str]
    # Copied from the labels. Empty when the alert did not say.
    severity: str | None = None
    component: str | None = None
    # Empty when it matched no incident and was not severe enough to open one.
    incident_id: str | None = None
    # How sure the match was, 0 to 1, and why. Empty when the alert opened the incident.
    confidence: float | None = None
    reason: str | None = None
    # The investigation that was told about it. Empty until one reads it.
    seen_by: str | None = None


class AlertMatch(BaseModel):
    incident_id: str
    confidence: float = Field(ge=0, le=1)
    # Why, in words for the person on call: "same component", "neighbor of SW-01".
    reason: str


class AlertMatcher(Protocol):
    """Decides whether an alert belongs to an incident. In modules/incidents/matching.py."""

    def match(
        self, alert: Alert, candidates: list[Incident], history: dict[str, list[StoredAlert]]
    ) -> AlertMatch | None:
        """The most likely candidate, or None when none fits.

        `candidates` are the incidents whose last alert, or resolution, is at most
        MATCH_FAR_S old. The caller compares `confidence` with the limit for that age.
        """
        ...


class AlertLog(Protocol):
    """Every alert and the incident it joined. In modules/incidents/alerts.py."""

    def save(self, alert: Alert, match: AlertMatch | None) -> tuple[StoredAlert, bool]:
        """Stores the alert. False when the same delivery was already stored."""
        ...

    def of_incident(self, incident_id: str) -> list[StoredAlert]: ...

    def recent(self, since: str) -> list[StoredAlert]:
        """Alerts of every severity received after `since`, attached or not."""
        ...

    def take(self, incident_id: str, run_id: str) -> list[StoredAlert]:
        """The alerts of the incident that no investigation has read. Marks them as read."""
        ...


class IncidentProvider(Protocol):
    def recent(
        self,
        since: str | None,
        *,
        until: str | None = None,
        unassigned: bool = False,
        after: str | None = None,
        limit: int | None = None,
        incident_id: str | None = None,
    ) -> list[StoredAlert]: ...
    def receive(self, batch: list[Alert]) -> list[tuple[Run, bool]]: ...
    def delivered(self, ids: list[str]) -> dict[str, str | None]:
        """The stored deliveries among `ids`, each with the incident it joined, if any."""
        ...

    def alerts(self, incident_id: str) -> list[IncidentAlert]: ...
    def take(self, incident_id: str, run_id: str) -> list[StoredAlert]: ...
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
