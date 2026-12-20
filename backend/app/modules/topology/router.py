from fastapi import APIRouter, Request

from app.contracts.topology import Device, Topology
from app.core.dependencies import services

router = APIRouter(tags=["topology"])


@router.get("/topology")
def topology(request: Request, incident_id: str = "INC-0043") -> Topology:
    deps = services(request)
    return deps.topology.build(deps.integrations.snapshot(deps.incidents.get(incident_id)))


@router.get("/devices/{device_id}")
def device(request: Request, device_id: str, incident_id: str = "INC-0043") -> Device:
    for d in topology(request, incident_id).devices:
        if d.id == device_id:
            return d
    raise KeyError(device_id)
