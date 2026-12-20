import asyncio
import hashlib
import logging
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Header, Query, Request
from fastapi.responses import StreamingResponse

from app.contracts.agent import Report
from app.contracts.incidents import Datacenter, Event, Incident, Run, Start, Webhook
from app.core.dependencies import Services, services

router = APIRouter(tags=["incidents"])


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
def report(request: Request, incident_id: str) -> Report:
    deps = services(request)
    case = deps.incidents.get(incident_id)
    return deps.agent.report(case, deps.integrations.snapshot(case))


async def investigate(deps: Services, run: Run):
    seq = 0

    def emit(kind, label, step=None, detail=None):
        nonlocal seq
        seq += 1
        event = Event(seq=seq, type=kind, label=label, step=step, detail=detail)
        deps.incidents.record(run.id, event)

    try:
        emit("investigation.started", "Review started")
        case = deps.incidents.get(run.incident_id)
        snapshot = deps.integrations.snapshot(case)
        async for update in deps.agent.investigate(case, snapshot):
            emit(update.type, update.label, update.step, update.detail)
        emit("investigation.completed", "Review complete")
    except Exception:
        logging.exception("Investigation failed")
        emit("investigation.failed", "A provider failed")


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


@router.post("/webhooks/grafana", status_code=202)
def grafana(request: Request, body: Webhook, bg: BackgroundTasks) -> list[Run]:
    alerts = [a for a in body.alerts if a.status == "firing"]
    resolved = [
        incident(request, a.labels["incident_id"]).id
        for a in body.alerts
        if a.status == "resolved" and "incident_id" in a.labels
    ]
    # Resolve the entire batch before persisting anything.
    pairs = [(a, incident(request, a.labels.get("incident_id", "INC-0043"))) for a in alerts]
    unique = {}
    for alert, case in pairs:
        key = hashlib.sha256(str((case.id, alert.fingerprint, alert.startsAt)).encode()).hexdigest()
        if key not in unique:
            run, created = start_run(request, case, bg, key)
            unique[key] = run
            # A repeated delivery of the same alert must not reopen a resolved incident.
            if created:
                services(request).incidents.reopen(case.id, alert.startsAt)
    for incident_id in resolved:
        services(request).incidents.resolve(incident_id)
    return list(unique.values())


@router.get("/investigations/{run_id}/events")
def events(request: Request, run_id: str) -> list[Event]:
    repo = services(request).incidents
    return repo.events(repo.get_run(run_id).id, 0)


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
