from fastapi import APIRouter, Request

from app.contracts.integrations import LogEntry, Snapshot, Source
from app.core.dependencies import Services, case_file, services

from .logs import read_logs

router = APIRouter(tags=["integrations"])


@router.get("/integrations")
def integrations(request: Request) -> list[Source]:
    return services(request).integrations.list()


@router.get("/incidents/{incident_id}/snapshot")
async def snapshot(request: Request, incident_id: str) -> Snapshot:
    return (await case_file(services(request), incident_id))[1]


async def infrastructure_logs(deps: Services) -> list[LogEntry]:
    """Every datacenter together, newest first. Reads the stored cases."""
    entries = []
    for incident in deps.incidents.list():
        _, stored, _ = await case_file(deps, incident.id)
        entries += read_logs(incident, stored)
    return sorted(entries, key=lambda e: e.observed_at, reverse=True)


@router.get("/logs")
async def logs(request: Request) -> list[LogEntry]:
    return await infrastructure_logs(services(request))
