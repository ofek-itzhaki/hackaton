from app.contracts.topology import Device, Link, Topology, TopologyProvider
from app.core.config import Settings
from app.core.samples import crc_total, incident_sample, slow


class TopologyService:
    """The eight devices of the site. One that was not measured is "unknown", not healthy."""

    def build(self, snapshot):
        point = incident_sample(snapshot)
        nodes = []
        links = []
        for n, path in enumerate(["a", "b"], 1):
            gateway, switch, storage, server = (f"{p}-0{n}" for p in ["CP", "SW", "NA", "SRV"])
            nodes.append(
                Device(
                    id=gateway,
                    vendor="Check Point",
                    status=snapshot.gateway.get(gateway) or "unknown",
                    path="shared",
                    facts=snapshot.gateway,
                )
            )
            links += [Link(source=gateway, target=s, origin="mapping") for s in ["SW-01", "SW-02"]]

            facts = {**neighbor(snapshot, switch), **port(snapshot, switch)}
            if facts.get("neighbor"):
                links.append(Link(source=switch, target=facts["neighbor"], origin="lldp"))
            status = "unknown"
            if facts.get("oper") == "down":
                status = "down"
            elif (facts.get("crc_delta") or 0) > 0:
                status = "errors"
            elif "oper" in facts or (point and crc_total(point, switch) is not None):
                status = "healthy"
            nodes.append(
                Device(id=switch, vendor="Cisco Nexus", status=status, path=path, facts=facts)
            )

            lif = next((x for x in snapshot.interfaces if x.get("current_node") == storage), {})
            status = "unknown" if not lif else "healthy" if lif.get("status") == "up" else "down"
            facts = {**neighbor(snapshot, storage), **lif}
            nodes.append(Device(id=storage, vendor="NetApp", status=status, path=path, facts=facts))

            facts = snapshot.hosts.get(server, {})
            write = facts.get("write_ms")
            status = "unknown" if write is None else "slow" if slow(write) else "healthy"
            nodes.append(Device(id=server, vendor="Linux", status=status, path=path, facts=facts))
            links.append(Link(source=server, target=switch, origin="service mapping"))
        order = ["CP", "SW", "NA", "SRV"]
        nodes.sort(key=lambda d: order.index(d.id.split("-")[0]))
        return Topology(devices=nodes, links=links)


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
    return TopologyService()
