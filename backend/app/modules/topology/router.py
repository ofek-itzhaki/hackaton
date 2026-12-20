from fastapi import APIRouter, Request

from app.contracts.topology import Device, Topology
from app.core.dependencies import case_file, services
from app.core.errors import NotFound

router = APIRouter(tags=["topology"])


@router.get("/topology")
async def topology(request: Request, incident_id: str) -> Topology:
    deps = services(request)
    return deps.topology.build((await case_file(deps, incident_id))[1])


@router.get("/devices/{device_id}")
async def device(request: Request, device_id: str, incident_id: str) -> Device:
    for d in (await topology(request, incident_id)).devices:
        if d.id == device_id:
            return d
    raise NotFound(device_id)
