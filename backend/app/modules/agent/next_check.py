"""The one check a person can run after the report. It only reads."""

from app.contracts.agent import Answer, Evidence, NextCheck
from app.contracts.integrations import Sample, Snapshot
from app.core.samples import SWITCHES, incident_sample, new_errors

OPTICS = NextCheck(id="optics", label="Compare optical readings")
STANDBY = NextCheck(id="standby", label="Check CP-02 again")
LOAD = NextCheck(id="load", label="Check the load on SRV-01")

# Mock: no connector reads the transceivers yet. Replace it with a real reading.
MOCK_OPTICS = {
    "simulated": True,
    "link": "SW-01 Eth1/7 to NA-01",
    "rx_dbm": {"SW-01": -9.8, "NA-01": -2.6},
}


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


def follow(snapshot):
    """The next check the measurements point at. Reads the snapshot, never the scenario."""
    point = incident_sample(snapshot)
    if point is None:
        return None
    return choose(
        standby_down=snapshot.gateway.get("CP-02") == "down",
        waits_locally=(point.local_wait_ms or 0) > 0,
        link_suspect=network_fault(snapshot, point)[0] in ("errors", "port"),
    )


def choose(*, standby_down: bool, waits_locally: bool, link_suspect: bool) -> NextCheck | None:
    """Follows the evidence. None when nothing measured points at a check."""
    if standby_down:
        return STANDBY
    if waits_locally:
        return LOAD
    return OPTICS if link_suspect else None


def run(check: NextCheck, snapshot: Snapshot) -> Answer:
    if check.id == "optics":
        return _no_optics() if snapshot.mode == "live" else _optics()
    last = snapshot.samples[-1]
    return _standby(last) if check.id == "standby" else _load(last)


def _optics() -> Answer:
    rx = MOCK_OPTICS["rx_dbm"]
    gap = round(rx["NA-01"] - rx["SW-01"], 1)
    return Answer(
        ans=f"Simulated reading: SW-01 receives {rx['SW-01']} dBm and NA-01 {rx['NA-01']} dBm. "
        f"The signal into SW-01 is {gap} dB weaker. Ask the site team to inspect that end. "
        "The cause is still unconfirmed.",
        sources=[Evidence(title="optical_readings", result=MOCK_OPTICS)],
    )


def _no_optics() -> Answer:
    """A live incident never shows the simulated reading."""
    result = {"measured": False, "link": MOCK_OPTICS["link"]}
    return Answer(
        ans="Optical readings are not connected, so nothing was measured. "
        "Ask the network team to compare both ends of the link. The cause is still unconfirmed.",
        sources=[Evidence(title="optical_readings", result=result)],
    )


def _standby(last: Sample) -> Answer:
    state, sync = (last.model_extra or {}).get("CP-02"), last.sync
    if state is None or sync is None:
        ans = "CP-02 was not measured. Ask the network team to check it."
    elif state == "standby" and sync == "in_sync":
        ans = (
            f"At +{last.t_s} s, CP-02 is in standby and in sync. Why it went down is still unknown."
        )
    else:
        ans = (
            f"At +{last.t_s} s, CP-02 is {state} and sync is {sync.replace('_', ' ')}. "
            "There is no working standby. Call the network team."
        )
    result = {"t_s": last.t_s, "observed_at": last.observed_at, "CP-02": state, "sync": sync}
    return Answer(ans=ans, sources=[Evidence(title="standby_state", result=result)])


def _load(last: Sample) -> Answer:
    cpu, wait = last.cpu_pct, last.local_wait_ms
    if cpu is None or wait is None:
        ans = "The load on SRV-01 was not measured. Ask the DC team to check it."
    else:
        ans = f"At +{last.t_s} s, SRV-01 is at {cpu}% CPU and writes wait {wait} ms locally. "
        ans += (
            "Writes still wait. Call the DC team."
            if wait
            else "Writes no longer wait. Ask the DC team what ran during the incident."
        )
    result = {
        "t_s": last.t_s,
        "observed_at": last.observed_at,
        "cpu_pct": cpu,
        "local_wait_ms": wait,
    }
    return Answer(ans=ans, sources=[Evidence(title="server_load", result=result)])
