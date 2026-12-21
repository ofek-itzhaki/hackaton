"""Read tools for Cisco UCS C-Series servers, through the MCP server connected to each server.

To add a function, copy one below, give it a name that says what it reads, set `mcp_tool` to
the tool's name on the MCP server and describe it for the model. The rules are in devices.py.
Then add the name to the investigator's allow set and to docs/architecture.md.

The MCP server lives in the simulator repository, hackaton-simulations, as `cisco_mcp`. One
process serves every server of the vendor, so every server is connected to the same URL and
Relay names the server in `server_id`. It keeps the samples of the current run, so `at_s` can
read the time of the fault.
"""

from pydantic import Field

from app.modules.agent.tools.devices import DeviceInput, Vendor

server = Vendor(kind="cisco_server", station=2, component_argument="server_id")


class AtInput(DeviceInput):
    at_s: int | None = Field(
        default=None,
        ge=0,
        le=86400,
        description="A simulated second of the current lab run, the clock of the measurements, "
        "such as the fault's impact second 120. Leave it empty for the present.",
    )


class ChangesInput(AtInput):
    limit: int = Field(default=20, ge=1, le=50, description="How many, newest first, such as 20")


server.function(
    name="cisco_server_read_system",
    mcp_tool="get_system",
    input=AtInput,
    description="Returns a Cisco server's model, rack, management port, power state, CPU usage and "
    "the health of its hardware and network ports. Use it first for an alert about a Cisco "
    "server, then read the part that is not OK. It does not say which part failed.",
)
server.function(
    name="cisco_server_read_hardware",
    mcp_tool="get_hardware",
    input=AtInput,
    description="Returns the health of each measured hardware part of a Cisco server: fan, power "
    "supply, disk and DIMM, by slot. Use it when the hardware is not OK. Parts are not measured "
    "while the server is off.",
)
server.function(
    name="cisco_server_read_network_ports",
    mcp_tool="get_network_ports",
    input=AtInput,
    description="Returns the link of each cabled port of a Cisco server, the VIC, the Fibre "
    "Channel HBA and the CIMC, its path segment, the switch and port at the other end, and its link changes in "
    "the last minute. Use it to tell a server port that is down or flapping from a switch fault. "
    "It does not read the switch.",
)
server.function(
    name="cisco_server_read_cpu_usage",
    mcp_tool="get_cpu_usage",
    input=AtInput,
    description="Returns a Cisco server's CPU usage at a moment and in the samples before it, with "
    "the 90 percent alert threshold. Use it to see whether the server itself was busy. None "
    "means it was not measured, as while the server is off.",
)
server.function(
    name="cisco_server_read_changes",
    mcp_tool="get_changes",
    input=ChangesInput,
    description="Returns what changed on a Cisco server up to a moment, newest first: power, port "
    "links, hardware parts and CPU over the threshold, each with its simulated second. Use it to "
    "learn when something changed and in which order, also after it recovered. It covers only the "
    "samples its MCP server kept.",
)
