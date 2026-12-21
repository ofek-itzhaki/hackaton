"""Incident-time reads from the checkpoint firewall simulator."""

from typing import Literal

from pydantic import Field

from app.modules.agent.tools.devices import Samples, SimulatorInput, Vendor, Window


class Member(SimulatorInput):
    component_key = "member_id"


class Metric(SimulatorInput):
    metric: Literal["member", "connections", "interfaces"] = Field(
        default="member", description="Member metric, e.g. connections"
    )


class MemberWindow(Member, Window):
    pass


class MemberRange(MemberWindow, Metric):
    pass


class Denies(Samples):
    service: str = Field(min_length=1, max_length=80, description="Service to check, e.g. files-a")


gateway = Vendor(kind="checkpoint_firewall", station=1)

TOOLS = {
    "gateway_health": (
        "health_summary",
        SimulatorInput,
        "Read cluster roles and availability to check whether either gateway failed. Components include CP-01 and CP-02.",
    ),
    "gateway_system_events": (
        "find_system_events",
        Window,
        "Read cluster system events to check when high availability changed. Components include CP-01 and CP-02.",
    ),
    "gateway_snapshot": (
        "snapshot_at",
        Member,
        "Read the selected gateway member at the incident time to check its state. Components include CP-01 and CP-02.",
    ),
    "gateway_compare": (
        "compare_members",
        Metric,
        "Compare the same metric on both gateway members to find an imbalance. Components include CP-01 and CP-02.",
    ),
    "gateway_range": (
        "query_range",
        MemberRange,
        "Read one member metric over time to check when degradation began. Components include CP-01 and CP-02.",
    ),
    "gateway_events": (
        "find_events",
        MemberWindow,
        "Read recent events for this gateway member to check local state changes. Components include CP-01 and CP-02.",
    ),
    "gateway_denies": (
        "checkpoint_get_denies",
        Denies,
        "Read deny counters for a service to check for blocked application traffic. Components include CP-01 and CP-02.",
    ),
    "gateway_sync": (
        "checkpoint_get_sync",
        Samples,
        "Check cluster synchronization and pending updates for failover risk. Components include CP-01 and CP-02.",
    ),
    "gateway_policy": (
        "checkpoint_get_policy",
        SimulatorInput,
        "Read installed policy and revision to verify cluster policy deployment. Components include CP-01 and CP-02.",
    ),
    "gateway_vpn": (
        "checkpoint_get_vpn_status",
        Member,
        "Read VPN tunnel status for one gateway member to check connectivity. Components include CP-01 and CP-02.",
    ),
}

for name, (mcp_tool, model, description) in TOOLS.items():
    gateway.function(name=name, mcp_tool=mcp_tool, input=model, description=description)
