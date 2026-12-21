"""What the server sends to Grafana: metrics for Prometheus and log records for Loki.

The metric names are not Dell's. Every server vendor exposes the same names with its own
`vendor` label, so one set of alert rules covers all of them (grafana/server-alerts.yaml).
The log records follow the relay.v1 schema that Relay reads from Loki.
"""

import asyncio
import json
import logging
from typing import Any

import httpx

from .api import FLAP_WINDOW_S
from .lab import UNITS
from .state import CPU_THRESHOLD_PCT, Event, Machine

SERVICE_NAME = "relay-simulations"
LOG_KIND = {"hardware": "syslog", "link": "syslog", "power": "syslog", "cpu": "pressure"}
OTLP_SEVERITY = {"OK": (9, "INFO"), "Warning": (13, "WARN"), "Critical": (17, "ERROR")}


def _labels(**labels: str) -> str:
    inner = ",".join(f'{k}="{v}"' for k, v in labels.items())
    return "{" + inner + "}"


def metrics(machine: Machine) -> str:
    """The Prometheus text format of the present state."""
    t_s = machine.now_s()
    base = {"component": machine.component, "host": machine.server.host_name, "vendor": "dell"}
    lines = [
        "# HELP relay_server_up 1 while the server is powered on.",
        "# TYPE relay_server_up gauge",
        f"relay_server_up{_labels(**base)} {int(machine.powered(t_s))}",
        "# HELP relay_server_cpu_usage_percent CPU usage of the server. Absent while it is off.",
        "# TYPE relay_server_cpu_usage_percent gauge",
    ]
    usage = machine.cpu_usage(t_s)
    if usage is not None:
        lines.append(f"relay_server_cpu_usage_percent{_labels(**base)} {usage}")
    lines += [
        "# HELP relay_server_unit_healthy 1 while a fan, power supply, memory module or drive works.",
        "# TYPE relay_server_unit_healthy gauge",
    ]
    for unit, kind in UNITS.items():
        labels = _labels(**base, unit_type=kind, unit=unit)
        lines.append(f"relay_server_unit_healthy{labels} {int(machine.unit_ok(unit, t_s))}")
    lines += [
        "# HELP relay_server_port_up 1 while the link of a network or Fibre Channel port is up.",
        "# TYPE relay_server_port_up gauge",
    ]
    for port in machine.server.ports:
        labels = _labels(
            **base,
            port=port.name,
            port_type=port.kind,
            path=port.path,
            switch=port.switch,
            switch_port=port.switch_port,
        )
        lines.append(f"relay_server_port_up{labels} {int(machine.link_up(port, t_s))}")
    lines += [
        "# HELP relay_server_port_link_changes_total Link changes of a port since the start.",
        "# TYPE relay_server_port_link_changes_total counter",
    ]
    for port in machine.server.ports:
        labels = _labels(**base, port=port.name)
        lines.append(
            f"relay_server_port_link_changes_total{labels} {machine.link_changes(port, -1, t_s)}"
        )
    return "\n".join(lines) + "\n"


def record(machine: Machine, event: Event) -> dict[str, Any]:
    """One relay.v1 log record, as Relay's Loki reader expects it."""
    data: dict[str, Any] = {
        "event": event.message_id,
        "severity": event.severity.lower(),
        "state": event.state,
        "previous": event.previous,
        "message": event.message,
    }
    if event.category == "link":
        data["port"] = event.target
        data["window_s"] = FLAP_WINDOW_S
    elif event.category == "hardware":
        data["member"] = event.target
        data["unit_type"] = UNITS[event.target]
    elif event.category == "cpu":
        data["metric"] = "cpu_usage_pct"
        data["value"] = machine.cpu_usage(event.t_s)
        data["limit"] = CPU_THRESHOLD_PCT
    return {
        "schema": "relay.v1",
        "simulated": True,
        "run_id": machine.run_id,
        "observed_at": machine.time_of(event.t_s),
        "source": "servers",
        "component": machine.component,
        "kind": LOG_KIND[event.category],
        "data": data,
    }


def otlp_logs(machine: Machine, events: list[Event]) -> dict[str, Any]:
    """An OTLP/HTTP JSON request that carries the records as log lines."""

    def attribute(key: str, value: str) -> dict[str, Any]:
        return {"key": key, "value": {"stringValue": value}}

    records = []
    for event in events:
        number, text = OTLP_SEVERITY[event.severity]
        nanos = int((machine.started.timestamp() + event.t_s) * 1e9)
        records.append(
            {
                "timeUnixNano": str(nanos),
                "severityNumber": number,
                "severityText": text,
                "body": {"stringValue": json.dumps(record(machine, event))},
                "attributes": [attribute("component", machine.component)],
            }
        )
    resource = [
        attribute("service.name", SERVICE_NAME),
        attribute("host.name", machine.server.host_name),
    ]
    return {
        "resourceLogs": [
            {
                "resource": {"attributes": resource},
                "scopeLogs": [{"scope": {"name": "dell-mcp"}, "logRecords": records}],
            }
        ]
    }


async def ship_logs(machine: Machine, url: str, every_s: float = 1.0) -> None:
    """Sends each new event once. A failed send is logged and not repeated."""
    sent_until = machine.now_s()
    async with httpx.AsyncClient(timeout=5) as client:
        while True:
            await asyncio.sleep(every_s)
            now = machine.now_s()
            events = machine.events(sent_until, now)
            sent_until = now
            if not events:
                continue
            try:
                response = await client.post(url, json=otlp_logs(machine, events))
                response.raise_for_status()
            except httpx.HTTPError as exc:
                logging.warning("%d log records were not sent: %s", len(events), exc)
