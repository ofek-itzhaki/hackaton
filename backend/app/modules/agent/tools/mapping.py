"""How components connect: links that devices reported, and the service mapping."""

import csv
import io

from pydantic import BaseModel, Field

from app.core.errors import NotFound, Unavailable
from app.modules.agent.tools import ToolContext, tool

# The starter document that maps each service to the devices it passes.
MAPPING = "mapping"


class NeighborsInput(BaseModel):
    component: str = Field(min_length=2, max_length=40, description="A device ID, such as SW-01")


class Neighbor(BaseModel):
    component: str
    # "lldp" when a device reported it, otherwise the document it comes from.
    origin: str


class Neighbors(BaseModel):
    component: str
    neighbors: list[Neighbor]
    note: str = "A link that nobody reported is not listed. That is missing data, not no cable."


class DeviceInput(BaseModel):
    component: str = Field(min_length=2, max_length=40, description="A device ID, such as SW-01")


class DeviceState(BaseModel):
    component: str
    vendor: str
    # The path it serves: a, b or shared.
    path: str
    # healthy, slow, errors or down, as measured at the fault. "unknown" was not measured.
    status: str
    # False when no valid measurement of it was stored. Then the facts are empty.
    measured: bool
    # What its source reported at the fault, such as the port, the CRC delta or the write time.
    facts: dict
    note: str = "A status of unknown is missing data. It is neither healthy nor faulty."


class PathInput(BaseModel):
    service: str = Field(min_length=1, max_length=40, description="A service, such as files-a")


class Hop(BaseModel):
    gateway: str
    gateway_port: str
    switch: str
    switch_port: str
    svm: str
    lif: str
    volume: str


class ServicePath(BaseModel):
    service: str
    criticality: str
    probe: str
    # One hop for each gateway the service can pass. The gateways of a cluster are redundant.
    hops: list[Hop]
    source: str = "the service mapping document"


@tool(name="neighbors_of_component", station=2, input=NeighborsInput)
async def neighbors_of_component(context: ToolContext, input: NeighborsInput) -> Neighbors:
    """Lists the devices a component connects to, and where each link comes from: reported by a
    device over LLDP, taken from the service mapping, or drawn in the lab design. Use it to find the parallel or upstream
    device to compare with. It does not say whether a link is healthy."""
    if context.topology is None:
        raise Unavailable("The map of the site is not connected")
    site = context.topology.build(context.snapshot)
    if input.component not in {device.id for device in site.devices}:
        raise NotFound(f"No device {input.component} on the map of this site")
    found = [
        Neighbor(
            component=link.target if link.source == input.component else link.source,
            origin=link.origin,
        )
        for link in site.links
        if input.component in (link.source, link.target)
    ]
    return Neighbors(component=input.component, neighbors=found)


@tool(name="read_device", station=2, input=DeviceInput)
async def read_device(context: ToolContext, input: DeviceInput) -> DeviceState:
    """Returns one device as the map shows it at the time of the fault: vendor, path, status and
    the facts its source reported, such as port state, CRC delta or write time. Use it to compare
    a suspect device with its parallel on the other path. It does not explain why a status is bad."""
    if context.topology is None:
        raise Unavailable("The map of the site is not connected")
    site = context.topology.build(context.snapshot)
    device = next((d for d in site.devices if d.id == input.component), None)
    if device is None:
        raise NotFound(f"No device {input.component} on the map of this site")
    return DeviceState(
        component=device.id,
        vendor=device.vendor,
        path=device.path,
        status=device.status,
        # A device only the lab design knows has no status and no facts: it was not measured.
        measured=device.id not in context.snapshot.missing
        and (device.status != "unknown" or bool(device.facts)),
        facts=device.facts,
    )


@tool(name="path_of_service", station=0, input=PathInput)
async def path_of_service(context: ToolContext, input: PathInput) -> ServicePath:
    """Returns the devices a service passes, from the service mapping: its probe, the gateways,
    switch ports, storage SVM, LIF and volume, one hop per redundant gateway. Use it to know which
    devices an affected service depends on. It describes the design, not what is measured now."""
    rows = [
        row
        for row in csv.DictReader(io.StringIO(context.knowledge.read(MAPPING, context.incident.id)))
        if row.get("service") == input.service
    ]
    if not rows:
        raise NotFound(f"No service {input.service} in the service mapping")
    return ServicePath(
        service=input.service,
        criticality=rows[0]["criticality"],
        probe=rows[0]["probe"],
        hops=[Hop(**{k: row[k] for k in Hop.model_fields}) for row in rows],
    )
