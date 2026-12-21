"""Incident-time reads from the checkpoint management simulator."""

from typing import Literal

from pydantic import Field

from app.modules.agent.tools.devices import SimulatorInput, Vendor


class Logs(SimulatorInput):
    window_s: int = Field(default=30, ge=1, le=300, description="Seconds of traffic logs, e.g. 30")
    service: str | None = Field(
        default=None, min_length=1, max_length=80, description="Filter by service, e.g. files-a"
    )
    action: Literal["Accept", "Drop"] | None = Field(
        default=None, description="Traffic decision, e.g. Drop"
    )


class Inventory(SimulatorInput):
    member_id: str | None = Field(
        default=None, min_length=1, max_length=40, description="Optional gateway filter, e.g. CP-01"
    )


management = Vendor(kind="checkpoint_management", station=1)

TOOLS = {
    "management_logs": (
        "run_logs_query",
        Logs,
        "Read firewall traffic logs by service and action to check policy decisions. Use CP-MGMT-01 as a component ID.",
    ),
    "management_gateways": (
        "management-logs__show_gateways_and_servers",
        Inventory,
        "List managed gateways and servers to verify inventory or locate a member. Use CP-MGMT-01 as a component ID.",
    ),
}

for name, (mcp_tool, model, description) in TOOLS.items():
    management.function(name=name, mcp_tool=mcp_tool, input=model, description=description)
