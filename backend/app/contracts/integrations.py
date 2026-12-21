from __future__ import annotations

from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from .incidents import Incident
from .telemetry import TelemetryReader


class Source(BaseModel):
    name: str
    mode: Literal["recorded", "live"]
    devices: list[str]


class Sample(BaseModel):
    model_config = ConfigDict(extra="allow")
    t_s: int
    observed_at: str
    # None means "not measured". Never replace it with zero.
    probe_a_ms: int | None
    probe_b_ms: int | None
    volume_ms: int | None
    sw01_crc: int | None
    sw02_crc: int | None
    cpu_pct: int | None
    local_wait_ms: int | None
    sync: str | None


class Marks(BaseModel):
    """Times of the samples worth showing. None means that the moment was not observed."""

    baseline_s: int | None = None
    warning_s: int | None = None
    impact_s: int | None = None
    recovery_s: int | None = None


class Snapshot(BaseModel):
    # Where these measurements came from. A stored snapshot keeps its own answer.
    mode: Literal["recorded", "live"] = "recorded"
    # Empty when nothing was measured yet.
    telemetry_run_id: str
    samples: list[Sample]
    lldp: list[dict]
    interfaces: list[dict]
    hosts: dict[str, dict]
    gateway: dict
    calls: list[dict] = Field(default_factory=list)
    marks: Marks = Field(default_factory=Marks)
    # Component IDs without a valid measurement.
    missing: list[str] = Field(default_factory=list)

    @classmethod
    def empty(cls, mode: Literal["recorded", "live"]) -> Snapshot:
        return cls(
            mode=mode,
            telemetry_run_id="",
            samples=[],
            lldp=[],
            interfaces=[],
            hosts={},
            gateway={},
        )


class Reading(BaseModel):
    """What one connector knows at one moment. The integrations service merges them."""

    sample: dict[str, Any] = Field(default_factory=dict)
    lldp: list[dict] = Field(default_factory=list)
    interfaces: list[dict] = Field(default_factory=list)
    hosts: dict[str, dict] = Field(default_factory=dict)
    gateway: dict = Field(default_factory=dict)
    # Tool results worth citing: {"tool": name, "arguments": {...}, "result": {...}}.
    calls: list[dict] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)


class Connector(Protocol):
    """One per vendor, in app/modules/integrations/<vendor>.py."""

    source: Source

    async def read(self, telemetry: TelemetryReader, at_s: int) -> Reading: ...


class LogEntry(BaseModel):
    """One change in the recorded measurements. See modules/integrations/logs.py."""

    observed_at: str
    datacenter_id: str
    incident_id: str
    device: str
    level: Literal["info", "warning", "error"]
    message: str


class IntegrationProvider(Protocol):
    def list(self) -> list[Source]: ...
    def preview(self, incident: Incident) -> Snapshot:
        """What to show before the first investigation. Never reads telemetry."""
        ...

    async def snapshot(self, incident: Incident) -> Snapshot:
        """The measurements of an investigation. Raises Unavailable when there are none."""
        ...

    def from_telemetry(self, incident: Incident) -> bool:
        """True when the telemetry service measures this incident, so its tools can be read.
        False when its measurements are recorded or come from the monitoring metrics."""
        ...

    async def check(self) -> str | None:
        """What a metrics source of the datacenters answers now. None when there is none, and
        measurements come from the telemetry service or a recording."""
        ...
