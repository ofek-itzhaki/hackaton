from fastapi import APIRouter, Request

from app.contracts.connections import Component, NewConnection
from app.core.dependencies import services

router = APIRouter(tags=["connections"])


@router.get("/components")
def components(request: Request) -> list[Component]:
    return services(request).connections.list()


@router.put("/components/{component_id}/connection")
def connect(request: Request, component_id: str, new: NewConnection) -> Component:
    return services(request).connections.connect(component_id, new)


@router.delete("/components/{component_id}/connection", status_code=204)
def disconnect(request: Request, component_id: str) -> None:
    services(request).connections.disconnect(component_id)
