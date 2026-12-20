from fastapi import APIRouter, Request

from app.contracts.integrations import Snapshot, Source
from app.core.dependencies import services

router = APIRouter(tags=["integrations"])


@router.get("/integrations")
def integrations(request: Request) -> list[Source]:
    return services(request).integrations.list()


@router.get("/incidents/{incident_id}/snapshot")
def snapshot(request: Request, incident_id: str) -> Snapshot:
    deps = services(request)
    return deps.integrations.snapshot(deps.incidents.get(incident_id))
