"""Incident-time reads of the lab's Cisco UCS servers, through the Cisco MCP server.

The MCP server lives in the simulator repository, hackaton-simulations, as `cisco_mcp`. One
process serves every Cisco server, so every server is connected to the same URL and Relay names
the server in `server_id`. It keeps the samples of the current run, so Relay reads the time of
the fault and refuses an answer of another run or second.

To add a function, add an entry to TOOLS: its name, the tool's name on the MCP server, its input
and a description for the model. The rules are in devices.py. Then add it to
docs/architecture.md.
"""

from pydantic import Field

from app.modules.agent.tools.devices import SimulatorInput, Vendor


class Server(SimulatorInput):
    component_key = "server_id"


class Changes(Server):
    limit: int = Field(default=20, ge=1, le=50, description="How many, newest first, e.g. 20")


server = Vendor(kind="cisco_server", station=2)

TOOLS = {
    "cisco_server_read_system": (
        "get_system",
        Server,
        "Read a Cisco server's power state, CPU usage and whether its hardware and network ports "
        "are healthy. Use it first for an alert about a Cisco server, then read the part that is "
        "not OK. It does not say which part failed. Components include SRV-01 and SRV-02.",
    ),
    "cisco_server_read_hardware": (
        "get_hardware",
        Server,
        "Read the health of each measured part of a Cisco server: fan, power supply, disk and "
        "DIMM. Use it when the hardware is not OK. Parts are not measured while the server is "
        "off. Components include SRV-01 and SRV-02.",
    ),
    "cisco_server_read_network_ports": (
        "get_network_ports",
        Server,
        "Read the link of each cabled port of a Cisco server, the VIC, the Fibre Channel HBA and the CIMC, "
        "the switch port at its other end and its link changes in the last minute. Use it to "
        "tell a server port that is down or flapping from a switch fault. It does not read the "
        "switch. Components include SRV-01 and SRV-02.",
    ),
    "cisco_server_read_cpu_usage": (
        "get_cpu_usage",
        Server,
        "Read a Cisco server's CPU usage and the samples before it, with the 90 percent alert "
        "threshold, to see whether the server itself was busy. None means not measured, as "
        "while the server is off. Components include SRV-01 and SRV-02.",
    ),
    "cisco_server_read_changes": (
        "get_changes",
        Changes,
        "List what changed on a Cisco server up to the fault, newest first: power, port links, "
        "hardware parts and CPU over the threshold, each with its second. Use it to learn when "
        "something changed and in which order. Components include SRV-01 and SRV-02.",
    ),
}

for name, (mcp_tool, model, description) in TOOLS.items():
    server.function(name=name, mcp_tool=mcp_tool, input=model, description=description)
