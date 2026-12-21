"""Incident-time reads from the cisco switch simulator."""

from pydantic import Field

from app.modules.agent.tools.devices import Samples, SimulatorInput, Vendor, Window


class Switch(SimulatorInput):
    component_key = "switch_id"


class SwitchSamples(Switch, Samples):
    pass


class SwitchWindow(Switch, Window):
    pass


class Port(SwitchSamples):
    # No default: a default port would point the model at one link before it looked.
    port: str = Field(min_length=1, max_length=40, description="Switch port, e.g. Eth1/1")


class Logging(Switch):
    port: str | None = Field(
        default=None,
        min_length=1,
        max_length=40,
        description="Optional interface from the alert, e.g. Eth1/7",
    )


class Anomaly(Window):
    anomaly_id: str = Field(
        min_length=1, max_length=120, description="ID returned by switch_anomalies, e.g. A-0001"
    )


switch = Vendor(kind="cisco_switch", station=2)

TOOLS = {
    "switch_fabric": (
        "get_nd_fabric_summary",
        SimulatorInput,
        "Summarize the fabric to check whether a loss affects more than one switch. Components include SW-01 and SW-02.",
    ),
    "switch_details": (
        "get_nd_fabric_details",
        Switch,
        "Read switch identity and state to verify which fabric device an alert names. Components include SW-01 and SW-02.",
    ),
    "switch_crc": (
        "get_nd_fabric_network_analytics",
        Port,
        "Read port CRC totals and deltas to compare a noisy link with its parallel path. Components include SW-01 and SW-02.",
    ),
    "switch_topology": (
        "get_nd_unified_topology",
        Switch,
        "Read neighbor links to identify the storage path attached to this switch. Components include SW-01 and SW-02.",
    ),
    "switch_anomalies": (
        "get_nd_anomalies_advisories_summary",
        SwitchWindow,
        "List recent switch anomalies to find an anomaly ID for closer inspection. Components include SW-01 and SW-02.",
    ),
    "switch_anomaly": (
        "get_nd_anomaly_details",
        Anomaly,
        "Inspect one anomaly returned by switch_anomalies to check the event evidence. Components include SW-01 and SW-02.",
    ),
    "switch_rates": (
        "cisco_get_interface_rates",
        SwitchSamples,
        "Read interface traffic rates to compare load between the two switch paths. Components include SW-01 and SW-02.",
    ),
    "switch_queues": (
        "cisco_get_queue_counters",
        SwitchSamples,
        "Read queue counters to check whether congestion accompanied a slow write. Components include SW-01 and SW-02.",
    ),
    "switch_optics": (
        "cisco_get_transceiver",
        Switch,
        "Read optical transmit and receive levels to check for a weak link signal. Components include SW-01 and SW-02.",
    ),
    "switch_resources": (
        "cisco_get_system_resources",
        SwitchSamples,
        "Read switch CPU and memory samples to check for resource pressure. Components include SW-01 and SW-02.",
    ),
    "switch_environment": (
        "cisco_get_environment",
        Switch,
        "Read fans, power and temperature to investigate a switch hardware warning. Components include SW-01 and SW-02.",
    ),
    "switch_show_logging": (
        "cisco_show_logging",
        Logging,
        "Run show logging for a switch port outage. Check the affected interface, shutdown "
        "command origin and subsequent link recovery. A down link alone cannot identify who disabled it.",
    ),
    "switch_syslog": (
        "cisco_get_syslog",
        SwitchWindow,
        "Read switch log entries around an alert to check for earlier port events. Components include SW-01 and SW-02.",
    ),
}

for name, (mcp_tool, model, description) in TOOLS.items():
    switch.function(name=name, mcp_tool=mcp_tool, input=model, description=description)
