from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from app.contracts.integrations import Snapshot
from app.contracts.topology import (
    Architecture,
    Device,
    Link,
    Location,
    Topology,
    TopologyProvider,
)
from app.core.config import Settings
from app.core.samples import incident_sample, slow
from app.data import folder


class Component(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str = Field(min_length=1, max_length=40)
    vendor: str
    datacenter_id: str
    path: Literal["a", "b", "shared"]
    role: Literal["gateway", "switch", "storage", "host", "aggregate", "other"] = "other"
    targets: tuple[str, ...] = ()
    counter: Literal["sw01_crc", "sw02_crc"] | None = None


class TopologyService:
    def __init__(self, components: list[Component], design: Architecture | None = None) -> None:
        self.components = {item.id: item for item in components}
        # A topology built only to place alerts needs no drawing.
        design = design or Architecture(site="", devices=[], links=[])
        self.design = design
        if len(self.components) != len(components):
            raise ValueError("Duplicate component ID in topology")
        if any(target not in self.components for item in components for target in item.targets):
            raise ValueError("Unknown link target in topology")
        drawn = {d.id for d in design.devices}
        if len(drawn) != len(design.devices):
            raise ValueError("Duplicate device ID in the lab design")
        if any({x.source, x.target} - drawn for x in design.links):
            raise ValueError("Unknown link end in the lab design")

    def locate(self, component: str) -> Location | None:
        item = self.components.get(component)
        return Location(item.datacenter_id, item.path) if item else None

    def architecture(self) -> Architecture:
        return self.design

    def build(self, snapshot: Snapshot) -> Topology:
        point = incident_sample(snapshot)
        nodes = []
        links = []
        for item in self.components.values():
            if item.role == "aggregate":
                continue
            key = item.id
            facts = {}
            status = "unknown"
            for target in item.targets:
                origin = "service mapping" if item.role == "host" else "mapping"
                links.append(Link(source=key, target=target, origin=origin))
            if key not in snapshot.missing:
                if item.role == "gateway":
                    facts = snapshot.gateway
                    status = facts.get(key) or status
                elif item.role == "host":
                    facts = snapshot.hosts.get(key, {})
                    if facts.get("write_ms") is not None:
                        status = "slow" if slow(facts["write_ms"]) else "healthy"
                elif item.role in ("switch", "storage"):
                    facts = neighbor(snapshot, key)
                    if item.role == "switch":
                        facts = {**facts, **port(snapshot, key)}
                        if facts.get("neighbor"):
                            links.append(Link(source=key, target=facts["neighbor"], origin="lldp"))
                        if facts.get("oper") == "down":
                            status = "down"
                        elif (facts.get("crc_delta") or 0) > 0:
                            status = "errors"
                        elif "oper" in facts or (
                            point and item.counter and getattr(point, item.counter) is not None
                        ):
                            status = "healthy"
                    else:
                        interface = next(
                            (d for d in snapshot.interfaces if d.get("current_node") == key), {}
                        )
                        facts = {**facts, **interface}
                        if interface.get("status"):
                            status = "healthy" if interface["status"] == "up" else "down"
            nodes.append(
                Device(id=key, vendor=item.vendor, status=status, path=item.path, facts=facts)
            )
        # Every device of the lab design is on the map. One nobody measured stays unknown.
        measured = {node.id: node for node in nodes}
        drawn = [
            measured.pop(d.id, None)
            or Device(id=d.id, vendor=d.model, status="unknown", path=d.side, facts={})
            for d in self.design.devices
        ]
        # A cable already reported by a device or the service mapping keeps that origin.
        known = {frozenset((x.source, x.target)) for x in links}
        for x in self.design.links:
            if frozenset((x.source, x.target)) not in known:
                known.add(frozenset((x.source, x.target)))
                links.append(Link(source=x.source, target=x.target, origin="lab design"))
        return Topology(devices=drawn + list(measured.values()), links=links)


def neighbor(snapshot, device):
    return next((x for x in snapshot.lldp if x.get("local") == device), {})


def port(snapshot, switch):
    for call in snapshot.calls:
        if call.get("tool") == "get_nd_fabric_network_analytics":
            for item in call.get("result", {}).get("items", []):
                if item.get("component") == switch and item.get("kind") == "port":
                    if item.get("quality") == "ok":
                        return item["data"]
    return {}


def build(*, settings: Settings) -> TopologyProvider:
    return TopologyService(
        TypeAdapter(list[Component]).validate_json((folder / "topology.json").read_bytes()),
        Architecture.model_validate_json((folder / "architecture.json").read_bytes()),
    )
