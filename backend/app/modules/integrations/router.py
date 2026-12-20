from fastapi import APIRouter, Request

from app.contracts.integrations import Snapshot, Source
from app.core.dependencies import case_file, services

router = APIRouter(tags=["integrations"])


@router.get("/integrations")
def integrations(request: Request) -> list[Source]:
    return services(request).integrations.list()


@router.get("/incidents/{incident_id}/snapshot")
async def snapshot(request: Request, incident_id: str) -> Snapshot:
    return (await case_file(services(request), incident_id))[1]
