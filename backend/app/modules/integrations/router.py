from fastapi import APIRouter, Query, Request

from app.contracts.integrations import LogEntry, Snapshot, Source
from app.contracts.log_events import LogEvent
from app.core.dependencies import case_file, infrastructure_logs, services
from app.modules.integrations.log_events import recent

router = APIRouter(tags=["integrations"])


@router.get("/integrations")
def integrations(request: Request) -> list[Source]:
    return services(request).integrations.list()


@router.get("/incidents/{incident_id}/snapshot")
async def snapshot(request: Request, incident_id: str) -> Snapshot:
    return case_file(services(request), incident_id)[1]


@router.get("/logs")
async def logs(request: Request) -> list[LogEntry]:
    return await infrastructure_logs(services(request))


@router.get("/log-events")
def log_events(
    request: Request, telemetry_run_id: str | None = None, limit: int = Query(100, ge=1, le=500)
) -> list[LogEvent]:
    return recent(request.app.state.db, telemetry_run_id, limit, feed=services(request).log_feed)
