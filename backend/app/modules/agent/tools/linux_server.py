"""Incident-time reads of the lab's servers from inside their operating system.

The MCP server runs on the hosts and reads what the host itself knows: its write probe, load,
memory, interfaces and logs. A Dell or Cisco server function reads the management controller
of the same machine instead. One process serves every host, so every server is connected to the
same URL and Relay names the host in `server_id`. It keeps the samples of the current run, so
Relay reads the time of the fault and refuses an answer of another run or second.

To add a function, add an entry to TOOLS: its name, the tool's name on the MCP server, its input
and a description for the model. The rules are in devices.py. Then add it to
docs/architecture.md.
"""

from app.modules.agent.tools.devices import Samples, SimulatorInput, Vendor, Window


class Host(SimulatorInput):
    component_key = "server_id"


class HostSamples(Host, Samples):
    pass


class HostWindow(Host, Window):
    pass


host = Vendor(kind="linux_server", station=2)

TOOLS = {
    "host_compare_writes": (
        "servers_compare_writes",
        SimulatorInput,
        "Read how long both servers waited for the same write, at one moment. Use it first to "
        "tell whether one path is slow or both. It does not say where the delay starts. "
        "Components include SRV-01 and SRV-02.",
    ),
    "host_status": (
        "servers_get_status",
        Host,
        "Read a server's system state together with its write probe: load, the wait for the "
        "local disk and the write time. Use it to tell a delay inside the server from one on "
        "the path. Components include SRV-01 and SRV-02.",
    ),
    "host_cpu": (
        "get_cpu_information",
        HostSamples,
        "Read a server's CPU usage, runnable tasks and pressure, with the samples before it. "
        "Use it to check whether the server itself was busy. Components include SRV-01 and "
        "SRV-02.",
    ),
    "host_memory": (
        "get_memory_information",
        HostSamples,
        "Read a server's RAM and swap usage, with the samples before it. Use it when the server "
        "is slow and its CPU is not busy. Components include SRV-01 and SRV-02.",
    ),
    "host_interfaces": (
        "get_network_interfaces",
        HostSamples,
        "Read a server's network interfaces: link state, negotiated speed and errors. Use it to "
        "check the server end of a link. It does not read the switch. Components include SRV-01 "
        "and SRV-02.",
    ),
    "host_storage_connection": (
        "get_network_connections",
        Host,
        "Read a server's NFS connection to the storage interface it writes to. Use it to see "
        "whether the server still reaches the storage. Components include SRV-01 and SRV-02.",
    ),
    "host_mounts": (
        "get_disk_usage",
        Host,
        "Read how full a server's root disk and its NFS mount are. Use it when writes fail or a "
        "mount may be full or missing. Components include SRV-01 and SRV-02.",
    ),
    "host_disks": (
        "list_block_devices",
        Host,
        "List a server's local disks with what was observed of their reads and writes. Use it "
        "when the wait is inside the server and not on the path. Components include SRV-01 and "
        "SRV-02.",
    ),
    "host_processes": (
        "list_processes",
        Host,
        "List the processes of a server that use the most CPU. Use it after the CPU is found "
        "busy, to see what is running. Components include SRV-01 and SRV-02.",
    ),
    "host_probe_service": (
        "get_service_status",
        Host,
        "Read the state of the write probe's service on a server: whether it runs and how often "
        "it restarted. Use it when writes are missing, not slow. Components include SRV-01 and "
        "SRV-02.",
    ),
    "host_write_log": (
        "get_service_logs",
        HostWindow,
        "List the write completion records of a server up to the fault, each with its time. Use "
        "it to see when writes became slow and when they recovered. Components include SRV-01 "
        "and SRV-02.",
    ),
    "host_journal": (
        "get_journal_logs",
        HostWindow,
        "List a server's system journal up to the fault: service changes and resource pressure "
        "events. Use it to learn what the server itself reported. Components include SRV-01 and "
        "SRV-02.",
    ),
    "host_history": (
        "servers_get_logs",
        HostWindow,
        "List a server's periodic history up to the fault, including the wait for the local "
        "disk. Use it to compare the server before and during the fault. Components include "
        "SRV-01 and SRV-02.",
    ),
}

for name, (mcp_tool, model, description) in TOOLS.items():
    host.function(name=name, mcp_tool=mcp_tool, input=model, description=description)
