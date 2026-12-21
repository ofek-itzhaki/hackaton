from fastapi import APIRouter, Request

from app.contracts.connections import (
    Component,
    MonitoringServer,
    NewConnection,
    NewMonitoringServer,
    Signal,
)
from app.core.dependencies import services
from app.core.errors import NotFound

router = APIRouter(tags=["connections"])


@router.get("/monitoring")
def monitoring(request: Request) -> list[MonitoringServer]:
    return services(request).connections.monitoring()


@router.put("/monitoring/{site}")
def save_monitoring(request: Request, site: str, new: NewMonitoringServer) -> MonitoringServer:
    if site not in {dc.id for dc in services(request).incidents.datacenters()}:
        raise NotFound(site)
    return services(request).connections.save_monitoring(site, new)


@router.delete("/monitoring/{site}", status_code=204)
def remove_monitoring(request: Request, site: str) -> None:
    services(request).connections.remove_monitoring(site)


@router.post("/monitoring/{site}/check")
async def check_monitoring(request: Request, site: str) -> list[Signal]:
    return await services(request).connections.check_monitoring(site)


@router.get("/components")
def components(request: Request) -> list[Component]:
    return services(request).connections.list()


@router.put("/components/{component_id}/connection")
def connect(request: Request, component_id: str, new: NewConnection) -> Component:
    return services(request).connections.connect(component_id, new)


@router.delete("/components/{component_id}/connection", status_code=204)
def disconnect(request: Request, component_id: str) -> None:
    services(request).connections.disconnect(component_id)
