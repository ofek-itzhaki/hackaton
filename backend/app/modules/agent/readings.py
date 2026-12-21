"""Puts measurements into words. Every number here was measured, and a gap is named.

Each function returns (title, text) for one finding.
"""

from app.contracts.integrations import Sample, Snapshot
from app.core.samples import GATEWAYS, SWITCHES, before, new_errors, slow

NOT_MEASURED = "not measured"


def milliseconds(value):
    return NOT_MEASURED if value is None else f"{value} ms"


def cited(snapshot, tool):
    """The stored result of a tool. Two calls of one tool, one per switch, become one result."""
    results = [c["result"] for c in snapshot.calls if c["tool"] == tool]
    if len(results) < 2:
        return results[0] if results else None
    return {
        **results[0],
        "items": [item for r in results for item in r.get("items", [])],
        "missing": sorted({m for r in results for m in r.get("missing", [])}),
    }


def port_rows(snapshot):
    """The port that leads to the storage, by switch."""
    result = cited(snapshot, "get_nd_fabric_network_analytics") or {}
    return {
        i["component"]: i["data"]
        for i in result.get("items", [])
        if i.get("kind") == "port" and i.get("quality") == "ok"
    }


def impact(snapshot, point, ha, fault):
    a, b = point.probe_a_ms, point.probe_b_ms
    if a is None and b is None:
        return "Write latency was not measured", "Neither server returned a measurement."
    if a == b:
        both = f"Both servers write in {a} ms."
    else:
        both = f"SRV-01 writes in {milliseconds(a)}, SRV-02 in {milliseconds(b)}."
    count = slow(a) + slow(b)
    if count:
        title = "Writes slowed on both paths" if count == 2 else "Writes slowed on one path"
        return title, both + " Same volume."
    if ha:
        left = [g for g in GATEWAYS if snapshot.gateway.get(g) == "active"]
        alone = f" {left[0]} is the only gateway left." if left else " No gateway is active."
        return "Redundancy lost", both + alone
    if fault[0] == "port":
        return "A storage link is down", both + f" The fault on {fault[1]} has not slowed them."
    if a is None or b is None:
        return "One path was not measured", both
    return "Writes are normal", both


def gateways(snapshot):
    states = {g: snapshot.gateway.get(g) for g in GATEWAYS}
    down = [g for g, state in states.items() if state == "down"]
    active = [g for g, state in states.items() if state == "active"]
    standby = [g for g, state in states.items() if state == "standby"]
    if len(down) == 2:
        return "Both gateways are down", "Neither CP-01 nor CP-02 is available."
    if down:
        title = "The standby is unavailable" if down == ["CP-02"] else f"{down[0]} is down"
        carries = f" {active[0]} carries the traffic." if active else ""
        return title, f"{down[0]} is down.{carries}"
    if not all(states.values()):
        return "Gateways were not checked", "There is no Check Point measurement for this incident."
    if active and standby and snapshot.gateway.get("sync") == "in_sync":
        text = f"{active[0]} is active. {standby[0]} is in sync."
        return "Both gateways are healthy", text
    words = ". ".join(f"{g} is {state}" for g, state in states.items())
    return "The gateways are not in sync", words + "."


def standby_answer(snapshot):
    states = [snapshot.gateway.get(g) for g in GATEWAYS]
    if "down" in states:
        name = GATEWAYS[states.index("down")]
        return f"Standby is normal. {name} is down, so it cannot take over."
    return "No. One active and one standby member is normal."


def network_fault(snapshot, point):
    """The switch that stands out: ("port" | "errors" | "clean" | "unknown", switch)."""
    ports = port_rows(snapshot)
    for switch in SWITCHES:
        if ports.get(switch, {}).get("oper") == "down":
            return "port", switch
    errors = {s: new_errors(snapshot.samples, point, s) for s in SWITCHES}
    known = {s: n for s, n in errors.items() if n is not None}
    if not known:
        return "unknown", None
    worst = max(known, key=known.get)
    return ("errors", worst) if known[worst] else ("clean", None)


def network(snapshot, point, fault, local):
    kind, switch = fault
    errors = {s: new_errors(snapshot.samples, point, s) for s in SWITCHES}
    clean = {
        "unknown": "Switch errors were not measured.",
        "clean": "No new CRC errors.",
    }
    if local:
        seen = clean.get(kind) or f"{switch} also needs a check."
        waited = f"SRV-01 waited {point.local_wait_ms} ms before sending the write."
        return "The delay starts on SRV-01", f"{waited} {seen}"
    if kind == "unknown":
        return "Switches were not checked", "There is no valid switch measurement for this moment."
    if kind == "clean":
        unread = [s for s, n in errors.items() if n is None]
        if unread:
            return "No new errors found", f"No new CRC errors. {unread[0]} was not measured."
        return "Both switch paths are clean", "No new CRC errors on either switch."
    port = port_rows(snapshot).get(switch, {}).get("port") or "the storage port"
    peer = next((x["neighbor"] for x in snapshot.lldp if x.get("local") == switch), None)
    link = f" on the link to {peer}" if peer else ""
    if kind == "port":
        return f"{port} is down", f"{switch} reports {port} down{link}."
    previous = before(snapshot.samples, point)
    other = next(s for s in SWITCHES if s != switch)
    count = errors[other]
    logged = "was not measured" if count is None else f"logged {count or 'none'}"
    return (
        f"Errors concentrate on {port}",
        f"{switch} logged {errors[switch]} CRC errors in {point.t_s - previous.t_s} seconds{link}."
        f" {other} {logged}.",
    )


def cable_answer(fault):
    return {
        "unknown": "The ports were not measured, so the cable is not ruled out.",
        "clean": "No new port errors support a cable fault.",
        "port": "The port is down. That cannot distinguish the cable, optics and ports.",
        "errors": "CRC errors implicate the link but cannot distinguish the cable, optics and ports.",
    }[fault[0]]


def storage_fault(snapshot: Snapshot, point: Sample) -> bool:
    return slow(point.volume_ms) or any(x.get("status") == "down" for x in snapshot.interfaces)


def storage(snapshot, point):
    broken = [
        x.get("lif") or "NetApp interface" for x in snapshot.interfaces if x.get("status") == "down"
    ]
    if broken:
        return (
            "Storage interface down",
            f"{', '.join(broken)} down. NetApp latency: {milliseconds(point.volume_ms)}.",
        )
    if point.volume_ms is None:
        return "Storage was not checked", "There is no NetApp measurement for this incident."
    if len(snapshot.interfaces) == 2 and all(x.get("status") == "up" for x in snapshot.interfaces):
        interfaces = "Both interfaces are up."
    else:
        interfaces = "The interfaces were not all measured."
    title = "Storage is slow" if slow(point.volume_ms) else "Storage latency is steady"
    return title, f"NetApp takes {point.volume_ms} ms. {interfaces}"


def decision(snapshot, ha, local, fault, netapp):
    if netapp:
        return "Check NetApp", "Ask the storage team to check volume latency and interface status."
    if ha:
        down = next(g for g in GATEWAYS if snapshot.gateway.get(g) == "down")
        title = "Restore the standby path" if down == "CP-02" else "Restore the gateway"
        return title, f"Ask the network team to check {down} and its sync."
    if local:
        return "Check the server first", "Ask the DC team to check CPU pressure on SRV-01."
    kind, switch = fault
    if kind == "errors":
        return (
            "Inspect the link remotely first",
            "Compare optical readings at both ends. The physical cause is unconfirmed.",
        )
    if kind == "port":
        return (
            "Check the port remotely first",
            f"Ask the network team why the port on {switch} is down. The cause is unconfirmed.",
        )
    if snapshot.missing:
        return (
            "Complete the missing checks",
            f"Nothing measured explains this alert. Not measured: {', '.join(snapshot.missing)}.",
        )
    return "Keep watching", "Nothing measured explains this alert."


def recovery(snapshot):
    at_s = snapshot.marks.recovery_s
    if snapshot.marks.impact_s is None:
        return "No fault was found in the measured period."
    if at_s is None:
        return "Recovery was not observed yet."
    if snapshot.gateway.get("CP-02") == "down":
        return f"At +{at_s} s, CP-02 returned to standby and synchronized."
    return f"At +{at_s} s, three consecutive probes were healthy with no new CRC errors."
