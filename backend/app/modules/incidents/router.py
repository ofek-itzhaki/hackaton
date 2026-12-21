import asyncio
import hmac
import time
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import AwareDatetime

from app.contracts.agent import Report, ToolCall
from app.contracts.incidents import (
    Datacenter,
    Event,
    Incident,
    IncidentAlert,
    Run,
    Start,
    StoredAlert,
    Webhook,
)
from app.core.dependencies import case_file, services
from app.modules.incidents.investigation import investigate

router = APIRouter(tags=["incidents"])
# How long one alert stream connection stays open before the browser reconnects.
ALERT_STREAM_S = 30


@router.get("/datacenters")
def datacenters(request: Request) -> list[Datacenter]:
    return services(request).incidents.datacenters()


@router.get("/incidents")
def incidents(request: Request, datacenter_id: str | None = None) -> list[Incident]:
    return services(request).incidents.list(datacenter_id)


@router.get("/incidents/{incident_id}")
def incident(request: Request, incident_id: str) -> Incident:
    return services(request).incidents.get(incident_id)


@router.get("/incidents/{incident_id}/report")
async def report(request: Request, incident_id: str) -> Report:
    return case_file(services(request), incident_id)[2]


def start_run(request, case, bg, dedup=None):
    deps = services(request)
    run, created = deps.incidents.start(case, dedup)
    if created:
        bg.add_task(investigate, deps, run)
    return run, created


@router.post("/investigations", status_code=202)
def start(request: Request, body: Start, bg: BackgroundTasks) -> Run:
    return start_run(request, services(request).incidents.get(body.incident_id), bg)[0]


@router.get("/incidents/{incident_id}/runs")
def runs(request: Request, incident_id: str) -> list[Run]:
    return services(request).incidents.runs(incident(request, incident_id).id)


def verify_webhook(request: Request, authorization: Annotated[str, Header()] = ""):
    token = request.app.state.settings.webhook_token
    expected = f"Bearer {token.get_secret_value()}" if token else ""
    if token and not hmac.compare_digest(authorization.encode(), expected.encode()):
        raise HTTPException(401, "Invalid webhook token")


@router.post("/webhooks/grafana", status_code=202, dependencies=[Depends(verify_webhook)])
def grafana(request: Request, body: Webhook, bg: BackgroundTasks) -> list[Run]:
    deps = services(request)
    settings = request.app.state.settings
    polling = settings.grafana_polling and deps.connections.grafana_sources()
    if polling and not settings.demo:
        raise HTTPException(409, "Polling enabled. Alerts are read from Grafana.")
    if polling and any(not a.labels.get("incident_id") for a in body.alerts):
        raise HTTPException(409, "Polling enabled. Only explicit demo incidents are accepted.")
    results = deps.incidents.receive(body.alerts)
    for run, created in results:
        if created:
            bg.add_task(investigate, deps, run)
    return [run for run, _ in results]


@router.get("/alerts")
def recent_alerts(
    request: Request,
    since: AwareDatetime | None = None,
    until: AwareDatetime | None = None,
    unassigned: bool = False,
    incident_id: Annotated[str | None, Query(max_length=64)] = None,
    after: Annotated[str | None, Query(max_length=64)] = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 200,
) -> list[StoredAlert]:
    """Deliveries received in [since, until), defaulting to the last hour.
    With incident_id and no since, every delivery that joined the incident.
    Pass the last alert id as after to continue reading the same interval.
    """
    start = since
    if start is None and incident_id is None:
        start = (until or datetime.now(UTC)) - timedelta(hours=1)
    return services(request).incidents.recent(
        start.isoformat() if start else None,
        until=until.isoformat() if until else None,
        unassigned=unassigned,
        after=after,
        limit=limit,
        incident_id=incident_id,
    )


@router.get("/incidents/{incident_id}/alerts")
def incident_alerts(request: Request, incident_id: str) -> list[IncidentAlert]:
    return services(request).incidents.alerts(incident_id)


@router.get(
    "/incidents/{incident_id}/alerts/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def alert_stream(
    request: Request,
    incident_id: str,
    after: Annotated[str | None, Query(max_length=64)] = None,
    last_event_id: Annotated[str | None, Header(max_length=64)] = None,
):
    """Every delivery that joins the incident, as it is stored. Each message is a StoredAlert."""
    repo = services(request).incidents
    repo.get(incident_id)
    cursor = last_event_id or after
    # Fail before the stream opens when the cursor is unknown.
    repo.recent(None, incident_id=incident_id, after=cursor, limit=1)

    async def generate():
        nonlocal cursor
        # The browser reconnects with Last-Event-ID, so a connection never has to live long.
        yield "retry: 1000\n\n"
        deadline = time.monotonic() + ALERT_STREAM_S
        while not await request.is_disconnected():
            for alert in repo.recent(None, incident_id=incident_id, after=cursor, limit=200):
                yield f"id: {alert.id}\ndata: {alert.model_dump_json()}\n\n"
                cursor = alert.id
            if time.monotonic() >= deadline:
                return
            await asyncio.sleep(1)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


@router.get("/investigations/{run_id}/events")
def events(request: Request, run_id: str) -> list[Event]:
    repo = services(request).incidents
    return repo.events(repo.get_run(run_id).id, 0)


@router.get("/investigations/{run_id}/tool-calls")
def tool_calls(request: Request, run_id: str) -> list[ToolCall]:
    """Every tool the model called in this investigation, in order, as stored. Reads nothing new."""
    deps = services(request)
    return deps.archive.tool_calls(deps.incidents.get_run(run_id).id)


@router.get(
    "/investigations/{run_id}/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def stream(
    request: Request,
    run_id: str,
    after: Annotated[int, Query(ge=0)] = 0,
    last_event_id: Annotated[int, Header(ge=0)] = 0,
):
    repo = services(request).incidents
    repo.get_run(run_id)

    async def generate():
        cursor = max(last_event_id, after)
        while not await request.is_disconnected():
            state = repo.get_run(run_id)
            for event in repo.events(run_id, cursor):
                yield f"id: {event.seq}\ndata: {event.model_dump_json()}\n\n"
                cursor = event.seq
            if state.status != "running":
                return
            await asyncio.sleep(0.12)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )
