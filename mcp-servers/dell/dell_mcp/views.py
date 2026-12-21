"""What each tool returns, from the simulator's samples of one Dell server.

The simulator's rows (relay.lab.v1) are device_up, port_up per cabled port, cpu_percent and
component_up per hardware slot. The answers name them as an iDRAC would, and keep the
simulator's own values. A value the simulator did not report is None, never 0.
"""

import re
from typing import Any

from .components import Reading
from .history import History

# The simulator's alert rules: CPU above 90%, and a port that changed 3 times within a minute.
CPU_THRESHOLD_PCT = 90
FLAP_WINDOW_S = 60
FLAP_CHANGES = 3
CPU_SAMPLES = 8


def stamp(reading: Reading) -> dict[str, Any]:
    return {
        "RunId": reading.run_id,
        "AsOfS": reading.as_of_s,
        "ObservedAt": reading.observed_at(),
    }


def power_state(reading: Reading) -> str | None:
    up = reading.value("device_up")
    return None if up is None else "On" if up else "Off"


def health(up: Any) -> str | None:
    return None if up is None else "OK" if up else "Critical"


def system(reading: Reading) -> dict[str, Any]:
    item = reading.item
    parts = [health(r["data"].get("value")) for r in reading.rows("component_up")]
    data_ports = [r for r in reading.rows("port_up") if r["data"].get("port") != "iDRAC"]
    on = power_state(reading) == "On"
    return {
        **stamp(reading),
        "Id": item.get("id"),
        "Model": item.get("model"),
        "Location": {"Rack": item.get("rack"), "RackUnit": item.get("rack_unit")},
        "ManagementIP": item.get("mgmt_ip"),
        "ManagementPort": item.get("management_port"),
        "PowerState": power_state(reading),
        "CPUUsagePercent": reading.value("cpu_percent"),
        "Status": {
            # While the server is off, its parts are not measured.
            "Hardware": None if not parts else "Critical" if "Critical" in parts else "OK",
            "Network": None
            if not on or not data_ports
            else "OK"
            if all(r["data"].get("value") == 1 for r in data_ports)
            else "Warning",
        },
    }


def hardware(reading: Reading) -> dict[str, Any]:
    parts = [
        {
            "Part": r["data"].get("part"),
            "Slot": r["data"].get("slot"),
            "Health": health(r["data"].get("value")),
        }
        for r in reading.rows("component_up")
    ]
    answer: dict[str, Any] = {**stamp(reading), "PowerState": power_state(reading), "Parts": parts}
    if not parts:
        answer["Note"] = "No part was measured in this sample, as while the server is off."
    return answer


def port_name(port: str) -> str:
    """The ESXi name inside the simulator's port name, such as vmnic0 in OCP p1 (vmnic0)."""
    found = re.search(r"\(([^)]+)\)", port)
    return found.group(1) if found else port


def network_ports(reading: Reading, history: History) -> dict[str, Any]:
    kept = history.until(reading.as_of_s)
    covered = bool(kept) and kept[0].as_of_s <= reading.as_of_s - FLAP_WINDOW_S
    ports = []
    for r in reading.rows("port_up"):
        data = r["data"]
        ports.append(
            {
                "Port": data.get("port"),
                "Name": port_name(data.get("port", "")),
                "LinkStatus": "Up" if data.get("value") == 1 else "Down",
                "Speed": data.get("speed"),
                "Purpose": data.get("purpose"),
                "Segment": data.get("segment"),
                "Cable": data.get("cable"),
                "LinkId": data.get("link_id"),
                "ConnectedTo": {
                    "Device": data.get("peer"),
                    "Port": data.get("peer_port"),
                    "Rack": data.get("peer_rack"),
                },
                # None until this server has kept a minute of samples.
                "LinkChangesLastMinute": _changes(kept, data.get("port"), reading.as_of_s)
                if covered
                else None,
            }
        )
    return {
        **stamp(reading),
        "PowerState": power_state(reading),
        "FlappingAt": f"{FLAP_CHANGES} link changes within {FLAP_WINDOW_S} seconds",
        "Ports": ports,
    }


def _port_value(reading: Reading, port: str) -> Any:
    found = [r for r in reading.rows("port_up") if r["data"].get("port") == port]
    return found[0]["data"].get("value") if found else None


def _changes(kept: list[Reading], port: str | None, at_s: int) -> int:
    window = [s for s in kept if s.as_of_s >= at_s - FLAP_WINDOW_S]
    values = [_port_value(s, port) for s in window]
    return sum(1 for a, b in zip(values, values[1:], strict=False) if None not in (a, b) and a != b)


def cpu_usage(reading: Reading, history: History) -> dict[str, Any]:
    kept = history.until(reading.as_of_s)[-CPU_SAMPLES:] or [reading]
    return {
        **stamp(reading),
        "PowerState": power_state(reading),
        "CPUUsagePercent": reading.value("cpu_percent"),
        "ThresholdPercent": CPU_THRESHOLD_PCT,
        "Samples": [{"AsOfS": s.as_of_s, "CPUUsagePercent": s.value("cpu_percent")} for s in kept],
    }


def _states(reading: Reading) -> dict[tuple[str, str], Any]:
    """What can change between two samples, by what it is and which one."""
    found: dict[tuple[str, str], Any] = {("power", "server"): power_state(reading)}
    for r in reading.rows("port_up"):
        found[("link", r["data"].get("port"))] = "Up" if r["data"].get("value") == 1 else "Down"
    for r in reading.rows("component_up"):
        found[(r["data"].get("part"), r["data"].get("slot"))] = health(r["data"].get("value"))
    cpu = reading.value("cpu_percent")
    found[("cpu", "usage")] = (
        None if cpu is None else "High" if cpu > CPU_THRESHOLD_PCT else "Normal"
    )
    return found


SEVERITY = {"Down": "Warning", "Critical": "Critical", "Off": "Critical", "High": "Warning"}


def changes(history: History, at_s: int, limit: int) -> dict[str, Any]:
    kept = history.until(at_s)
    found = []
    for before, after in zip(kept, kept[1:], strict=False):
        old, new = _states(before), _states(after)
        for key, value in new.items():
            # A part that stops being measured, as when the server goes off, did not change.
            if key in old and None not in (old[key], value) and old[key] != value:
                found.append(
                    {
                        "AsOfS": after.as_of_s,
                        "ObservedAt": after.observed_at(),
                        "What": key[0],
                        "Which": key[1],
                        "From": old[key],
                        "To": value,
                        "Severity": SEVERITY.get(value, "OK"),
                    }
                )
    found.reverse()
    return {
        "RunId": history.run_id(),
        "KeptFromS": kept[0].as_of_s if kept else None,
        "Note": "Changes between the samples this server kept of the current run. "
        "Earlier changes are not known.",
        "Changes": found[:limit],
    }
