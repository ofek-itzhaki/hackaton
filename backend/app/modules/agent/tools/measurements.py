"""The samples of the snapshot this investigation stored. They outlive the telemetry."""

from typing import Literal

from pydantic import BaseModel, Field

from app.contracts.integrations import Marks
from app.core.errors import InvalidInput, Unavailable
from app.modules.agent.tools import ToolContext, tool

# Without a window, the samples around the fault: a minute before it to half a minute after.
BEFORE_S = 60
AFTER_S = 30


class SamplesInput(BaseModel):
    from_s: int | None = Field(
        default=None, ge=0, le=86400, description="First second of the run, such as 60"
    )
    to_s: int | None = Field(
        default=None, ge=0, le=86400, description="Last second of the run, such as 150"
    )
    limit: int = Field(default=12, ge=1, le=30, description="Most samples, spread over the window")


class Samples(BaseModel):
    # Seconds of the run when the fault was seen. None when that moment was not observed.
    marks: Marks
    # Each sample as measured. None means not measured, never zero.
    samples: list[dict]
    # Components without a valid measurement.
    missing: list[str]


@tool(name="read_samples", station=0, input=SamplesInput)
async def read_samples(context: ToolContext, input: SamplesInput) -> Samples:
    """Returns the stored samples of this incident for a window of seconds, with the marks of the
    baseline, warning, impact and recovery: probe write times, volume latency, CRC counters, CPU,
    local wait and gateway sync. Without a window it returns the minute around the impact. Use it
    to compare before, during and after the fault. A value of None was not measured."""
    snapshot = context.snapshot
    if not snapshot.samples:
        raise Unavailable("No measurements were stored for this incident")
    center = snapshot.marks.impact_s
    if center is None:
        center = snapshot.samples[-1].t_s
    start = center - BEFORE_S if input.from_s is None else input.from_s
    end = center + AFTER_S if input.to_s is None else input.to_s
    if start > end:
        raise InvalidInput("from_s must not be after to_s")
    window = [s for s in snapshot.samples if start <= s.t_s <= end]
    step = -(-len(window) // input.limit)
    return Samples(
        marks=snapshot.marks,
        samples=[s.model_dump() for s in window[::step]] if window else [],
        missing=snapshot.missing,
    )


class ChangesInput(BaseModel):
    component: str | None = Field(
        default=None, max_length=40, description="Only changes of this device, such as SW-01"
    )
    level: Literal["info", "warning", "error"] | None = Field(
        default=None, description="Only lines of this level, such as error"
    )
    limit: int = Field(default=20, ge=1, le=50, description="How many to return, oldest first")


class Change(BaseModel):
    observed_at: str
    device: str
    level: str
    message: str


class Changes(BaseModel):
    note: str = (
        "Each line is a measured change between two samples. No line is not proof of health."
    )
    changes: list[Change]
    # True when more lines matched than were returned.
    cut: bool
    # Components without a valid measurement. They have no lines.
    missing: list[str]


class SourcesInput(BaseModel):
    vendor: str | None = Field(
        default=None, max_length=40, description="Only this source, such as Cisco Nexus"
    )


class SourceSeen(BaseModel):
    name: str
    # recorded or live.
    mode: str
    devices: list[str]
    # Its devices without a valid measurement in this incident.
    not_measured: list[str]


class Sources(BaseModel):
    note: str = "A device of no source, or one not measured, is unknown. It is not healthy."
    sources: list[SourceSeen]
    # Components without a valid measurement, whatever their source.
    missing: list[str]


@tool(name="list_measured_changes", station=0, input=ChangesInput)
async def list_measured_changes(context: ToolContext, input: ChangesInput) -> Changes:
    """Lists the changes between stored samples of this incident in time order, as the log panel
    shows them: new CRC errors, a port going down, write or volume latency changing, a gateway
    leaving sync. Use it to see what changed first and on which device. It lists changes only,
    so a device that was bad all along has no line."""
    if context.logs is None:
        raise Unavailable("The log of measured changes is not connected")
    if not context.snapshot.samples:
        raise Unavailable("No measurements were stored for this incident")
    found = [
        Change(observed_at=e.observed_at, device=e.device, level=e.level, message=e.message)
        for e in context.logs(context.incident, context.snapshot)
        if input.component in (None, e.device) and input.level in (None, e.level)
    ]
    return Changes(
        changes=found[: input.limit],
        cut=len(found) > input.limit,
        missing=context.snapshot.missing,
    )


@tool(name="list_measurement_sources", station=0, input=SourcesInput)
async def list_measurement_sources(context: ToolContext, input: SourcesInput) -> Sources:
    """Lists the connected measurement sources with the devices each one measures, and which of
    them have no valid measurement in this incident. Use it before concluding that a device is
    healthy, to know whether it was measured at all. It does not return the measurements."""
    missing = context.snapshot.missing
    return Sources(
        sources=[
            SourceSeen(
                name=s.name,
                mode=s.mode,
                devices=s.devices,
                not_measured=[d for d in s.devices if d in missing],
            )
            for s in context.sources
            if input.vendor in (None, s.name)
        ],
        missing=missing,
    )
