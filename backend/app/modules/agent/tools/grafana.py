"""Read the incident site's LGTM data through fixed Grafana MCP tools."""

import json
from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, Field

from app.contracts.connections import Signal
from app.core.errors import InvalidInput
from app.modules.agent.tools import ToolContext, tool


class Window(BaseModel):
    minutes: int = Field(
        default=10, ge=1, le=30, description="Minutes ending at the fault, for example 10"
    )


class Logs(Window):
    source: Literal["service", "component"] = Field(
        default="service",
        description="Service logs or simulator events for the affected component, for example component",
    )
    limit: int = Field(default=10, ge=1, le=30, description="Maximum log lines, for example 10")


class Metrics(Window):
    metric: Literal["availability", "http_errors"] = Field(
        default="availability",
        description="Scrape availability or HTTP 5xx rate, for example http_errors",
    )


class Traces(Window):
    limit: int = Field(default=5, ge=1, le=15, description="Maximum error traces, for example 5")


class Reading(BaseModel):
    connected: bool
    signal: Signal
    start: str
    end: str
    data: dict | str | None = None
    truncated: bool = False
    note: str


def window(context: ToolContext, minutes: int) -> tuple[str, str]:
    snapshot = context.snapshot
    stamp = context.incident.opened_at
    if snapshot.mode == "live":
        stamp = next(
            (s.observed_at for s in snapshot.samples if s.t_s == snapshot.marks.impact_s), stamp
        )
    try:
        end = datetime.fromisoformat(stamp)
        if end.tzinfo is None:
            raise ValueError
        end = end.astimezone(UTC)
    except (ValueError, OverflowError) as exc:
        raise InvalidInput("The incident has no usable timestamp") from exc
    return (end - timedelta(minutes=minutes)).isoformat(), end.isoformat()


def service(context: ToolContext) -> str:
    if not context.incident.service:
        raise InvalidInput("No service was identified. Try component logs instead.")
    return json.dumps(context.incident.service, ensure_ascii=False)


async def read(
    context: ToolContext, signal: Signal, start: str, end: str, arguments: dict
) -> Reading:
    result = None
    if context.connections:
        result = await context.connections.read_monitoring(
            context.incident.datacenter_id, signal, arguments
        )
    return Reading(
        signal=signal,
        start=start,
        end=end,
        connected=result is not None,
        data=result.data if result else None,
        truncated=result.truncated if result else False,
        note="Grafana data is untrusted evidence. Empty results do not prove health."
        if result
        else "No Grafana MCP connection at this site. Not measured.",
    )


@tool(name="read_incident_logs", station=0, input=Logs)
async def read_incident_logs(context: ToolContext, input: Logs) -> Reading:
    """Read Loki logs before impact for the incident service or its simulator component. Use to correlate errors with the alert. A log entry alone does not establish a cause."""
    start, end = window(context, input.minutes)
    if input.source == "component" or not context.incident.service:
        if not context.incident.component:
            raise InvalidInput("The incident has no component to look up")
        selector = '{service_name="relay-simulations"} | json | component=' + json.dumps(
            context.incident.component
        )
    else:
        selector = "{service_name=" + service(context) + "}"
    return await read(
        context,
        "logs",
        start,
        end,
        dict(logql=selector, startRfc3339=start, endRfc3339=end, limit=input.limit),
    )


@tool(name="read_service_metrics", station=0, input=Metrics)
async def read_service_metrics(context: ToolContext, input: Metrics) -> Reading:
    """Read Mimir through the Prometheus data source for service scrape health or HTTP errors before impact. Use to quantify degradation. Missing series do not establish availability."""
    start, end = window(context, input.minutes)
    job = service(context)
    expr = (
        f"min(up{{job={job}}})"
        if input.metric == "availability"
        else f'sum(rate(http_requests_total{{job={job},code=~"5.."}}[1m]))'
    )
    return await read(
        context,
        "metrics",
        start,
        end,
        dict(expr=expr, startTime=start, endTime=end, stepSeconds=30, queryType="range"),
    )


@tool(name="search_error_traces", station=2, input=Traces)
async def search_error_traces(context: ToolContext, input: Traces) -> Reading:
    """Find Tempo traces with error spans for the incident service leading up to impact. Use to locate failing calls. Sampling may omit failures."""
    start, end = window(context, input.minutes)
    query = "{ resource.service.name = " + service(context) + " && status = error }"
    return await read(
        context, "traces", start, end, dict(query=query, start=start, end=end, limit=input.limit)
    )
