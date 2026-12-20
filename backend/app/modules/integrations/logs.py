"""Log entries derived from stored samples. Every line states a measured change."""

from app.contracts.incidents import Incident
from app.contracts.integrations import LogEntry, Snapshot
from app.core.samples import slow


def measured(*values) -> bool:
    """A missing value is not a change."""
    return all(v is not None for v in values)


def read_logs(incident: Incident, snapshot: Snapshot) -> list[LogEntry]:
    entries = []
    ports = {row["local"]: row["port"] for row in snapshot.lldp}

    def add(sample, device, level, message):
        entries.append(
            LogEntry(
                observed_at=sample.observed_at,
                datacenter_id=incident.datacenter_id,
                incident_id=incident.id,
                device=device,
                level=level,
                message=message,
            )
        )

    for before, now in zip(snapshot.samples, snapshot.samples[1:], strict=False):
        for device, field in (("SW-01", "sw01_crc"), ("SW-02", "sw02_crc")):
            old, new = getattr(before, field), getattr(now, field)
            if measured(old, new) and new > old:
                errors = new - old
                seconds = now.t_s - before.t_s
                port = ports.get(device, "port")
                add(now, device, "error", f"{port}: {errors} new CRC errors in {seconds} s")
        was, state = before.model_extra or {}, now.model_extra or {}
        for device, field in (("SW-01", "sw01_port"), ("SW-02", "sw02_port")):
            old, new = was.get(field), state.get(field)
            if measured(old, new) and old != new:
                port = ports.get(device, "port")
                level = "error" if new == "down" else "info"
                add(now, device, level, f"{port} changed from {old} to {new}")
        for device, field in (("SRV-01", "probe_a_ms"), ("SRV-02", "probe_b_ms")):
            old, new = getattr(before, field), getattr(now, field)
            if measured(old, new) and old != new:
                level = "error" if slow(new) else "info"
                add(now, device, level, f"Write latency changed from {old} to {new} ms")
        if measured(before.local_wait_ms, now.local_wait_ms) and (
            before.local_wait_ms != now.local_wait_ms
        ):
            level = "warning" if now.local_wait_ms > before.local_wait_ms else "info"
            change = f"from {before.local_wait_ms} to {now.local_wait_ms} ms"
            add(now, "SRV-01", level, f"Local wait changed {change}")
        if measured(before.volume_ms, now.volume_ms) and before.volume_ms != now.volume_ms:
            change = f"from {before.volume_ms} to {now.volume_ms} ms"
            add(now, "NetApp", "warning", f"Volume latency changed {change}")
        for device in ("CP-01", "CP-02"):
            if measured(was.get(device), state.get(device)) and (
                was.get(device) != state.get(device)
            ):
                level = "error" if state.get(device) == "down" else "info"
                change = f"from {was.get(device)} to {state.get(device)}"
                add(now, device, level, f"Cluster state changed {change}")
        if measured(before.sync, now.sync) and before.sync != now.sync:
            level = "info" if now.sync == "in_sync" else "warning"
            add(now, "CP-02", level, f"HA sync changed from {before.sync} to {now.sync}")
    return entries
