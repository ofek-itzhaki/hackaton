"""What each tool returns, in the terms of the server's CIMC, built from one API response.

The lab reports observations: `lab` rows for the physical server (power, ports, parts, CPU and
write time) and `servers` rows from its operating system. A value the lab did not report is
None, never 0. README.md maps every field to the observation it comes from.
"""

from typing import Any

OFF = "The server is off or unreachable, so it was not measured."


def _rows(item: dict[str, Any], source: str, kind: str) -> list[dict[str, Any]]:
    return [
        o
        for o in item.get("observations", [])
        if o.get("source") == source and o.get("kind") == kind
    ]


def _value(item: dict[str, Any], kind: str) -> Any:
    found = _rows(item, "lab", kind)
    return found[0]["data"].get("value") if found else None


def _os(item: dict[str, Any], kind: str) -> tuple[dict[str, Any], str | None]:
    """The data of an operating system row and its quality. Empty when there is none."""
    found = _rows(item, "servers", kind)
    return (found[0].get("data", {}), found[0].get("quality")) if found else ({}, None)


def _power_state(item: dict[str, Any]) -> str | None:
    return {True: "On", False: "Off"}.get(item.get("online"))


def _health(up: Any) -> str | None:
    return {1: "OK", 0: "Critical"}.get(up)


def _header(body: dict[str, Any]) -> dict[str, Any]:
    item = body["item"]
    stamps = [o.get("observed_at") for o in _rows(item, "lab", "device_up")]
    return {
        "Component": item.get("id"),
        "Alias": item.get("alias"),
        "RunId": body.get("run_id"),
        # The lab's simulated second, and the wall clock time of the same sample.
        "AsOfSeconds": body.get("as_of_s"),
        "ObservedAt": stamps[0] if stamps else None,
    }


def system(body: dict[str, Any]) -> dict[str, Any]:
    item = body["item"]
    parts = _rows(item, "lab", "component_up")
    health = [_health(p["data"].get("value")) for p in parts]
    os, quality = _os(item, "system")
    return {
        **_header(body),
        "PowerState": _power_state(item),
        # None when no part was measured, such as when the server is off.
        "Health": ("Critical" if "Critical" in health else "OK") if health else None,
        "FailedParts": [p["data"].get("slot") for p in parts if p["data"].get("value") == 0],
        "Model": item.get("model"),
        "Rack": item.get("rack"),
        "RackUnit": item.get("rack_unit"),
        "ManagementIp": item.get("mgmt_ip"),
        "ManagementPort": item.get("management_port"),
        "OperatingSystem": {
            "Name": os.get("os"),
            "Kernel": os.get("kernel"),
            "Vcpus": os.get("vcpus"),
            "UptimeSeconds": os.get("uptime_s"),
            "Quality": quality,
        },
    }


def hardware(body: dict[str, Any]) -> dict[str, Any]:
    item = body["item"]
    members = [
        {
            "Part": p["data"].get("part"),
            "Slot": p["data"].get("slot"),
            "Health": _health(p["data"].get("value")),
        }
        for p in _rows(item, "lab", "component_up")
    ]
    answer = {**_header(body), "PowerState": _power_state(item), "Members": members}
    if not members:
        answer["Note"] = OFF if item.get("online") is False else "The lab reported no parts."
    return answer


def network_ports(body: dict[str, Any]) -> dict[str, Any]:
    item = body["item"]
    counters = {
        o["data"].get("name"): o for o in _rows(item, "servers", "nic") if o["data"].get("name")
    }
    ports = []
    for row in _rows(item, "lab", "port_up"):
        data = row["data"]
        nic = counters.get(data.get("port"))
        ports.append(
            {
                "Port": data.get("port"),
                "LinkStatus": {1: "Up", 0: "Down"}.get(data.get("value")),
                "Purpose": data.get("purpose"),
                "Speed": data.get("speed"),
                "Peer": data.get("peer"),
                "PeerPort": data.get("peer_port"),
                "Segment": data.get("segment"),
                "LinkId": data.get("link_id"),
                # What the operating system counts on the port, where it reports one.
                "OsCounters": {
                    "RxBps": nic["data"].get("rx_bps"),
                    "TxBps": nic["data"].get("tx_bps"),
                    "RxErrorsTotal": nic["data"].get("rx_errors_total"),
                    "DropsTotal": nic["data"].get("drops_total"),
                    "Quality": nic.get("quality"),
                }
                if nic
                else None,
            }
        )
    return {**_header(body), "PowerState": _power_state(item), "Ports": ports}


def performance(body: dict[str, Any]) -> dict[str, Any]:
    item = body["item"]
    host, quality = _os(item, "host")
    writes = _rows(item, "lab", "write_ms")
    answer = {
        **_header(body),
        "PowerState": _power_state(item),
        "CpuPercent": _value(item, "cpu_percent"),
        # The time one write of the service takes, end to end, and which path it uses.
        "WriteMs": _value(item, "write_ms"),
        "ServicePath": writes[0]["data"].get("service_path") if writes else None,
        "OperatingSystem": {
            "LocalWaitMs": host.get("local_wait_ms"),
            "RunnableTasks": host.get("runnable"),
            "MemoryPercent": host.get("memory_pct"),
            "Quality": quality,
        },
    }
    if item.get("online") is False:
        answer["Note"] = OFF
    return answer
