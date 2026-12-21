"""What the iDRAC of one server answers, in the shape and names of its Redfish API.

Each function reads the state at one moment. A value that was not measured is None, never 0.
"""

from typing import Any

from .lab import CPUS, DIMM_GIB, DIMMS, DRIVE_GIB, DRIVES, FANS, PSUS
from .state import CPU_THRESHOLD_PCT, Machine

# A port that changed its link this many times within the window is flapping. The alert rule
# in grafana/server-alerts.yaml uses the same numbers.
FLAP_WINDOW_S = 300
FLAP_CHANGES = 4
# The step and number of the CPU samples that get_cpu_usage returns.
CPU_STEP_S = 15
CPU_SAMPLES = 8
SEVERITY = {"OK": 0, "Warning": 1, "Critical": 2}


def health(ok: bool) -> str:
    return "OK" if ok else "Critical"


def worst(*states: str) -> str:
    return max(states, key=SEVERITY.__getitem__, default="OK")


def steady(port: dict[str, Any]) -> bool:
    return port["LinkStatus"] == "Up" and port["LinkChangesLast5Minutes"] < FLAP_CHANGES


def stamp(machine: Machine, t_s: float) -> dict[str, Any]:
    return {"ObservedAt": machine.time_of(t_s), "HostName": machine.server.host_name}


def thermal(machine: Machine, t_s: float) -> dict[str, Any]:
    on = machine.powered(t_s)
    failed_fans = sum(not machine.unit_ok(f, t_s) for f in FANS)
    busy = (machine.cpu_usage(t_s) or 0) > CPU_THRESHOLD_PCT
    fans = [
        {
            "Id": fan,
            # A fan of a server that is off does not turn, and is not measured.
            "ReadingRPM": (7800 + i * 120 if machine.unit_ok(fan, t_s) else 0) if on else None,
            "Health": health(machine.unit_ok(fan, t_s)),
        }
        for i, fan in enumerate(FANS)
    ]
    exhaust = 35 + 6 * failed_fans + (8 if busy else 0)
    cpu_temp = 55 + 4 * failed_fans + (20 if busy else 0)
    temperatures = [
        {"Id": "SystemBoardInletTemp", "ReadingCelsius": 22, "UpperThresholdCritical": 42},
        {
            "Id": "SystemBoardExhaustTemp",
            "ReadingCelsius": exhaust if on else None,
            "UpperThresholdCritical": 70,
        },
        *(
            {
                "Id": f"{cpu}.Temp",
                "ReadingCelsius": cpu_temp if on else None,
                "UpperThresholdCritical": 95,
            }
            for cpu in CPUS
        ),
    ]
    for t in temperatures:
        reading = t["ReadingCelsius"]
        t["Health"] = (
            "Critical" if reading is not None and reading >= t["UpperThresholdCritical"] else "OK"
        )
    return {**stamp(machine, t_s), "Fans": fans, "Temperatures": temperatures}


def power(machine: Machine, t_s: float) -> dict[str, Any]:
    on = machine.powered(t_s)
    # Standby power only while the server is off.
    total = round(280 + 3 * (machine.cpu_usage(t_s) or 0)) if on else 15
    working = [p for p in PSUS if machine.unit_ok(p, t_s)]
    supplies = [
        {
            "Id": psu,
            "Health": health(psu in working),
            "LineInputVoltage": 230 if psu in working else 0,
            "PowerInputWatts": round(total / len(working)) if psu in working else 0,
        }
        for psu in PSUS
    ]
    redundancy = "Full" if len(working) == len(PSUS) else "Lost" if working else "None"
    return {
        **stamp(machine, t_s),
        "PowerConsumedWatts": total if working else None,
        "Redundancy": redundancy,
        "PowerSupplies": supplies,
    }


def memory(machine: Machine, t_s: float) -> dict[str, Any]:
    return {
        **stamp(machine, t_s),
        "TotalSystemMemoryGiB": DIMM_GIB * len(DIMMS),
        "Memory": [
            {"Id": d, "CapacityGiB": DIMM_GIB, "Health": health(machine.unit_ok(d, t_s))}
            for d in DIMMS
        ],
    }


def storage(machine: Machine, t_s: float) -> dict[str, Any]:
    working = sum(machine.unit_ok(d, t_s) for d in DRIVES)
    state = "Online" if working == len(DRIVES) else "Degraded" if working else "Offline"
    return {
        **stamp(machine, t_s),
        "Drives": [
            {
                "Id": d,
                "MediaType": "SSD",
                "CapacityGiB": DRIVE_GIB,
                "Health": health(machine.unit_ok(d, t_s)),
            }
            for d in DRIVES
        ],
        "Volumes": [
            {
                "Id": "Disk.Virtual.0",
                "Name": "ESXi boot",
                "RAIDType": "RAID1",
                "State": state,
                "Health": {"Online": "OK", "Degraded": "Warning", "Offline": "Critical"}[state],
            }
        ],
    }


def network_ports(machine: Machine, t_s: float) -> dict[str, Any]:
    ports = []
    for port in machine.server.ports:
        up = machine.link_up(port, t_s)
        ports.append(
            {
                "Id": port.fqdd,
                "Name": port.name,
                "Type": port.kind,
                "Path": port.path,
                "LinkStatus": "Up" if up else "Down",
                "CurrentSpeedGbps": port.speed_gbps if up else None,
                "LinkChangesLast5Minutes": machine.link_changes(port, t_s - FLAP_WINDOW_S, t_s),
                # From the cabling list, not discovered: the iDRAC does not see the far end.
                "CabledTo": {
                    "Switch": port.switch,
                    "Port": port.switch_port,
                    "Cable": port.cable,
                    "Source": "cabling plan",
                },
            }
        )
    return {
        **stamp(machine, t_s),
        "PowerState": "On" if machine.powered(t_s) else "Off",
        "Ports": ports,
        "ManagementPort": {
            "Id": "iDRAC.Embedded.1",
            "LinkStatus": "Up",
            "CabledTo": {"Switch": "sw-mgmt", "Port": machine.server.idrac_switch_port},
        },
    }


def cpu_usage(machine: Machine, t_s: float) -> dict[str, Any]:
    first = max(0.0, t_s - CPU_STEP_S * (CPU_SAMPLES - 1))
    moments = sorted(
        {first + i * CPU_STEP_S for i in range(CPU_SAMPLES) if first + i * CPU_STEP_S <= t_s}
        | {t_s}
    )
    return {
        **stamp(machine, t_s),
        "PowerState": "On" if machine.powered(t_s) else "Off",
        "CPUUsagePercent": machine.cpu_usage(t_s),
        "ThresholdPercent": CPU_THRESHOLD_PCT,
        "Samples": [
            {"ObservedAt": machine.time_of(m), "CPUUsagePercent": machine.cpu_usage(m)}
            for m in moments[-CPU_SAMPLES:]
        ],
    }


def lifecycle_log(machine: Machine, t_s: float, limit: int) -> dict[str, Any]:
    events = machine.events(-1, t_s)[::-1][:limit]
    return {
        **stamp(machine, t_s),
        "RecordsBegin": machine.time_of(0),
        "Members": [
            {
                "Created": machine.time_of(e.t_s),
                "MessageId": e.message_id,
                "Severity": e.severity,
                "Message": e.message,
            }
            for e in events
        ],
    }


def system(machine: Machine, t_s: float) -> dict[str, Any]:
    """The summary to read first: power state and the health of each part."""
    on = machine.powered(t_s)
    links = network_ports(machine, t_s)["Ports"]
    parts = {
        "Fans": worst(*(f["Health"] for f in thermal(machine, t_s)["Fans"])),
        "Temperatures": worst(*(t["Health"] for t in thermal(machine, t_s)["Temperatures"])),
        "PowerSupplies": worst(*(p["Health"] for p in power(machine, t_s)["PowerSupplies"])),
        "Memory": worst(*(d["Health"] for d in memory(machine, t_s)["Memory"])),
        "Storage": worst(*(v["Health"] for v in storage(machine, t_s)["Volumes"])),
        # A port down or flapping on one path leaves the other one: a warning.
        "Network": "OK" if not on or all(steady(p) for p in links) else "Warning",
    }
    usage = machine.cpu_usage(t_s)
    return {
        **stamp(machine, t_s),
        "Id": "System.Embedded.1",
        "Manufacturer": "Dell Inc.",
        "ServiceTag": machine.server.service_tag,
        "Location": {"Rack": machine.server.rack, "RackUnit": machine.server.rack_unit},
        "HostAddress": machine.server.address,
        "PowerState": "On" if on else "Off",
        "Status": {"Health": worst(*parts.values()) if on else "Critical", "Parts": parts},
        "CPUUsagePercent": usage,
        "ProcessorCount": len(CPUS),
        "TotalSystemMemoryGiB": DIMM_GIB * len(DIMMS),
    }
