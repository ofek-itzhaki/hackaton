"""Incident-time reads of the lab's NetApp storage, through the NetApp MCP server.

One process serves the whole cluster, so both storage systems are connected to the same URL.
A function about one controller names it in `node_id`. The others describe the shared volume
or the cluster, whichever storage system the model names. The server keeps the samples of the
current run, so Relay reads the time of the fault and refuses an answer of another run or second.

To add a function, add an entry to TOOLS: its name, the tool's name on the MCP server, its input
and a description for the model. The rules are in devices.py. Then add it to
docs/architecture.md.
"""

from app.modules.agent.tools.devices import Samples, SimulatorInput, Vendor, Window


class Node(SimulatorInput):
    component_key = "node_id"


class NodeSamples(Node, Samples):
    pass


class NodeWindow(Node, Window):
    pass


storage = Vendor(kind="netapp_storage", station=3)

TOOLS = {
    "storage_volume_performance": (
        "get_volume_performance",
        Samples,
        "Read the shared volume's write and read latency, write queue depth, operations and "
        "throughput. Use it to tell a slow volume from a slow path: this is the time inside the "
        "storage, not what a server waited. Components include NA-01 and NA-02.",
    ),
    "storage_volume_state": (
        "get_volumes",
        SimulatorInput,
        "Read whether the shared volume is online, its aggregate and how full it is. Use it when "
        "writes fail or the volume may be full. It does not read latency. Components include "
        "NA-01 and NA-02.",
    ),
    "storage_qos": (
        "list_qos_policies",
        SimulatorInput,
        "Read the volume's QoS policy, its cap and whether it throttles now. Use it when the "
        "volume is slow while its controllers and ports look healthy. Components include NA-01 "
        "and NA-02.",
    ),
    "storage_interfaces": (
        "get_lifs",
        SimulatorInput,
        "Read each data interface of the storage, the controller and port it sits on now and "
        "its status. Use it to see whether a path's interface is down or moved to the other "
        "controller. Components include NA-01 and NA-02.",
    ),
    "storage_ports": (
        "get_network_ports",
        NodeSamples,
        "Read a storage controller's data port: link state, receive errors, discards and rates. "
        "Use it to check the storage end of a link whose switch port shows errors. It does not "
        "read the switch. Components include NA-01 and NA-02.",
    ),
    "storage_neighbors": (
        "get_lldp_neighbors",
        Node,
        "Read which switch port a storage controller sees at the other end of its links. Use it "
        "to confirm the path between a controller and a switch. A missing neighbor is not proof "
        "of a cut cable. Components include NA-01 and NA-02.",
    ),
    "storage_nodes": (
        "get_nodes",
        NodeSamples,
        "Read a storage controller's CPU and memory usage and uptime. Use it to check whether "
        "the controller was busy or restarted around the fault. Components include NA-01 and "
        "NA-02.",
    ),
    "storage_health": (
        "get_cluster_health",
        SimulatorInput,
        "Read whether the storage cluster is healthy and how many controllers are eligible. Use "
        "it first for an alert about the storage. It does not say which part failed. Components "
        "include NA-01 and NA-02.",
    ),
    "storage_ha": (
        "get_ha_status",
        SimulatorInput,
        "Read whether each storage controller's partner is available and ready to take over. "
        "Use it when a controller is down or a takeover is suspected. Components include NA-01 "
        "and NA-02.",
    ),
    "storage_events": (
        "get_ems_events",
        NodeWindow,
        "List the event log of a storage controller up to the fault, with each event's severity. "
        "Use it to learn what the storage itself reported and when. Components include NA-01 and "
        "NA-02.",
    ),
}

for name, (mcp_tool, model, description) in TOOLS.items():
    storage.function(name=name, mcp_tool=mcp_tool, input=model, description=description)
