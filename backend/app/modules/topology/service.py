from app.contracts.topology import Device, Link, Topology, TopologyProvider
from app.core.config import Settings


class TopologyService:
    def build(self, snapshot):
        nodes = []
        links = []
        for prefix, vendor in [
            ("CP", "Check Point"),
            ("SW", "Cisco Nexus"),
            ("NA", "NetApp"),
            ("SRV", "Linux"),
        ]:
            for n, path in enumerate(["a", "b"], 1):
                key = f"{prefix}-0{n}"
                facts = {}
                status = "healthy"
                if prefix == "CP":
                    facts = snapshot.gateway
                    status = facts[key]
                    for target in ["SW-01", "SW-02"]:
                        links.append(Link(source=key, target=target, origin="mapping"))
                elif prefix == "SRV":
                    facts = snapshot.hosts[key]
                    status = "slow" if facts["write_ms"] > 5 else "healthy"
                    links.append(Link(source=key, target=f"SW-0{n}", origin="service mapping"))
                else:
                    facts = next((d for d in snapshot.lldp if d["local"] == key), {})
                    if prefix == "SW":
                        if facts:
                            links.append(Link(source=key, target=facts["neighbor"], origin="lldp"))
                        for call in snapshot.calls:
                            if call.get("tool") != "get_nd_fabric_network_analytics":
                                continue
                            for item in call.get("result", {}).get("items", []):
                                if item.get("component") == key and item.get("kind") == "port":
                                    facts = {**facts, **item["data"]}
                        if facts.get("crc_delta", 0) > 0:
                            status = "errors"
                    else:
                        facts = {**facts, **snapshot.interfaces[n - 1]}
                nodes.append(
                    Device(
                        id=key,
                        vendor=vendor,
                        status=status,
                        path="shared" if prefix == "CP" else path,
                        facts=facts,
                    )
                )
        return Topology(devices=nodes, links=links)


def build(*, settings: Settings) -> TopologyProvider:
    return TopologyService()
