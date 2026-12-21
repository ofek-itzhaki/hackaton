"""Read tools for Cisco UCS C-Series servers, through the MCP server connected to each server.

To add a function, copy one below, give it a name that says what it reads, set `mcp_tool` to
the tool's name on the MCP server and describe it for the model. The rules are in devices.py.
Then add the name to docs/architecture.md.

The MCP server is cisco_mcp/ in the simulator repository. It reads the lab's components API,
which keeps no history, so every function reads now.
"""

from app.modules.agent.tools.devices import DeviceInput, Vendor

server = Vendor(kind="cisco_server", station=2)

server.function(
    name="cisco_server_read_system",
    mcp_tool="get_system",
    input=DeviceInput,
    description="Returns a Cisco server's power state, overall health and the parts that failed, "
    "with its model, rack and operating system. Use it first for an alert about a Cisco server. "
    "It reads now, not at the time of the fault, and does not measure load.",
)
server.function(
    name="cisco_server_read_hardware",
    mcp_tool="get_hardware",
    input=DeviceInput,
    description="Returns the health of each monitored part of a Cisco server: fans, power "
    "supplies, disks and memory modules such as DIMM-A1. Use it when the server's health is not "
    "OK. It reads now and does not tell whether the rack's PDU lost power.",
)
server.function(
    name="cisco_server_read_network_ports",
    mcp_tool="get_network_ports",
    input=DeviceInput,
    description="Returns the link of each port of a Cisco server, the VIC, the Fibre Channel HBA "
    "and the CIMC, with the switch port it is cabled to and the operating system's counters. "
    "Use it when a path through the server may be down. It reads now and does not show errors on "
    "the switch side.",
)
server.function(
    name="cisco_server_read_performance",
    mcp_tool="get_performance",
    input=DeviceInput,
    description="Returns a Cisco server's CPU usage, the time a write of the service takes, and "
    "the operating system's local wait, runnable tasks and memory usage. Use it to tell whether "
    "slow writes come from the server itself. Null means not measured, such as when the server "
    "is off. It reads now, not at the time of the fault.",
)
