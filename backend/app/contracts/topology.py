from typing import Protocol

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


class TopologyProvider(Protocol):
    def build(self, snapshot: Snapshot) -> Topology: ...
