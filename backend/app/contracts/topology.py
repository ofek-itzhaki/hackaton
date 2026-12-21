from typing import Literal, NamedTuple, Protocol

from pydantic import BaseModel

from .integrations import Snapshot


class Device(BaseModel):
    id: str
    vendor: str
    status: str
    path: str
    facts: dict


class Link(BaseModel):
    source: str
    target: str
    origin: str


class Topology(BaseModel):
    devices: list[Device]
    links: list[Link]


class Location(NamedTuple):
    datacenter_id: str
    path: Literal["a", "b", "shared"]


# The lab as it was designed, the drawing the Devices page shows. Nothing here was measured.
Plane = Literal["data", "san", "management"]


class LabDevice(BaseModel):
    id: str
    # The hostname on the lab drawing, such as netapp1.
    name: str
    role: Literal[
        "upstream",
        "gateway",
        "switch",
        "storage",
        "server",
        "management",
        "oob_switch",
        "core",
        "power",
    ]
    model: str
    rack: str | None = None
    unit: str | None = None
    side: Literal["a", "b", "shared"]
    mgmt_ip: str | None = None
    note: str | None = None


class LabLink(BaseModel):
    plane: Plane
    source: str
    target: str
    kind: Literal[
        "ethernet", "standby", "vpc_peer", "ha_sync", "cluster", "fc_a", "fc_b", "oob", "uplink"
    ]
    source_port: str | None = None
    target_port: str | None = None
    label: str | None = None


class Architecture(BaseModel):
    site: str
    devices: list[LabDevice]
    links: list[LabLink]


class TopologyProvider(Protocol):
    def locate(self, component: str) -> Location | None: ...
    def build(self, snapshot: Snapshot) -> Topology: ...
    def architecture(self) -> Architecture: ...
