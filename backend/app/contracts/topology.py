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


class TopologyProvider(Protocol):
    def locate(self, component: str) -> Location | None: ...
    def build(self, snapshot: Snapshot) -> Topology: ...
