"""The samples of the snapshot this investigation stored. They outlive the telemetry."""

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
