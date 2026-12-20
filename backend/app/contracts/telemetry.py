"""Read-only measurements. Mirrors plans/CONTRACT.md in the telemetry repository."""

from typing import Any, Literal, Protocol

from pydantic import BaseModel


class Observation(BaseModel):
    run_id: str
    t_s: int
    observed_at: str
    source: Literal["cisco", "netapp", "checkpoint", "servers"]
    component: str
    kind: str
    path: Literal["a", "b", "shared"]
    quality: Literal["ok", "stale", "unknown"]
    last_seen_s: int | None
    data: dict[str, Any]


class ToolResult(BaseModel):
    run_id: str
    as_of_s: int
    items: list[Observation]
    missing: list[str]


class TelemetryReader(Protocol):
    """One consistent telemetry run. A reset during the session raises TelemetryError."""

    run_id: str | None

    async def call(self, tool: str, **arguments: Any) -> ToolResult: ...
