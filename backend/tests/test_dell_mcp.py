"""The MCP server of a Dell server's iDRAC (mcp-servers/dell), and Relay reading it."""

import json
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from dell_mcp.api import cpu_usage, network_ports, system
from dell_mcp.console import apply
from dell_mcp.lab import SERVERS
from dell_mcp.server import asgi, build
from dell_mcp.signals import metrics, otlp_logs
from dell_mcp.state import Machine
from fakes import call_tool
from fastapi.testclient import TestClient

from app.contracts.connections import NewConnection
from app.core.devices import DeviceError, Devices
from app.main import create_app
from app.modules.agent.tools import ToolContext, registry
from app.modules.connections import service as connections
from app.modules.integrations.log_events import normalize

TOKEN = "fake-dell-token"
URL = "http://dellesx01.test/mcp"
START = datetime(2026, 12, 21, 8, 0, tzinfo=UTC)


class Clock:
    def __init__(self):
        self.now = START

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


def machine() -> tuple[Machine, Clock]:
    clock = Clock()
    return Machine(SERVERS["dellesx01"], component="SRV-01", clock=clock), clock


@asynccontextmanager
async def served(m: Machine):
    """The Dell MCP server inside the test, and Relay's only client of device servers."""
    server = build(m)
    app = asgi(server, m, TOKEN)
    async with server.session_manager.run():
        yield Devices(transport=httpx.ASGITransport(app)), app


@pytest.mark.anyio
async def test_every_tool_only_reads_and_needs_the_token():
    m, _ = machine()
    async with served(m) as (devices, _app):
        async with devices.connect(URL, TOKEN) as client:
            tools = (await client.list_tools()).tools
        with pytest.raises(DeviceError, match="refused the token"):
            await devices.call(URL, "fake-wrong-token", "get_system", {})
    assert {t.name for t in tools} == {
        "get_system",
        "get_thermal",
        "get_power",
        "get_memory",
        "get_storage",
        "get_network_ports",
        "get_cpu_usage",
        "get_lifecycle_log",
    }
    assert all(t.annotations.readOnlyHint is True for t in tools)
    assert all(t.annotations.destructiveHint is False for t in tools)


@pytest.mark.anyio
async def test_a_failed_power_supply_is_read_at_the_time_of_the_alert_after_it_was_fixed():
    m, clock = machine()
    clock.advance(60)
    apply(m, "fail psu1")
    alert_at = (clock.now + timedelta(seconds=5)).isoformat()
    clock.advance(120)
    apply(m, "clear psu1")
    clock.advance(30)
    async with served(m) as (devices, _app):
        then = (await devices.call(URL, TOKEN, "get_power", {"at": alert_at})).data
        now = (await devices.call(URL, TOKEN, "get_power", {})).data
        summary = (await devices.call(URL, TOKEN, "get_system", {"at": alert_at})).data
        log = (await devices.call(URL, TOKEN, "get_lifecycle_log", {"limit": 5})).data

    supplies = {p["Id"]: p for p in then["PowerSupplies"]}
    assert supplies["PSU.Slot.1"]["Health"] == "Critical"
    assert supplies["PSU.Slot.2"]["Health"] == "OK"
    assert then["Redundancy"] == "Lost"
    assert now["Redundancy"] == "Full"
    assert summary["Status"]["Parts"]["PowerSupplies"] == "Critical"
    assert summary["Status"]["Parts"]["Fans"] == "OK"
    assert [r["MessageId"] for r in log["Members"]] == ["PSU0001", "PSU0003"]
    assert log["Members"][1]["Created"] == "2026-12-21T08:01:00.000Z"


@pytest.mark.anyio
async def test_a_moment_outside_the_record_is_refused_with_a_reason():
    m, clock = machine()
    clock.advance(10)
    async with served(m) as (devices, _app):
        with pytest.raises(DeviceError, match="Nothing was recorded before"):
            await devices.call(URL, TOKEN, "get_system", {"at": "2026-12-21T07:00:00Z"})
        with pytest.raises(DeviceError, match="needs a time zone"):
            await devices.call(URL, TOKEN, "get_system", {"at": "2026-12-21T08:00:05"})


def test_a_flapping_port_counts_its_changes_and_a_steady_down_port_does_not():
    m, clock = machine()
    apply(m, "flap vmnic1")
    apply(m, "down vmhba2")
    clock.advance(45)

    ports = {p["Name"]: p for p in network_ports(m, m.now_s())["Ports"]}
    assert ports["vmnic1"]["LinkChangesLast5Minutes"] == 5
    assert ports["vmhba2"]["LinkStatus"] == "Down"
    assert ports["vmhba2"]["LinkChangesLast5Minutes"] == 1
    assert ports["vmhba2"]["CabledTo"] == {
        "Switch": "SW-01",
        "Port": "fc1/43",
        "Cable": "OM4 fiber",
        "Source": "cabling plan",
    }
    assert ports["vmnic0"]["LinkStatus"] == "Up"
    assert system(m, m.now_s())["Status"]["Parts"]["Network"] == "Warning"


def test_a_server_that_is_off_has_no_cpu_measurement_rather_than_zero():
    m, clock = machine()
    clock.advance(20)
    apply(m, "off")
    clock.advance(20)

    usage = cpu_usage(m, m.now_s())
    assert usage["PowerState"] == "Off"
    assert usage["CPUUsagePercent"] is None
    assert usage["Samples"][-1]["CPUUsagePercent"] is None
    assert usage["Samples"][0]["CPUUsagePercent"] is not None
    text = metrics(m)
    assert 'relay_server_up{component="SRV-01",host="dellesx01",vendor="dell"} 0' in text
    assert "relay_server_cpu_usage_percent{" not in text


def test_metrics_carry_what_the_alert_rules_need():
    m, clock = machine()
    apply(m, "fail fan3")
    apply(m, "cpu 97")
    apply(m, "down vmnic0")
    clock.advance(5)
    text = metrics(m)
    assert 'unit_type="fan",unit="Fan.Embedded.3"} 0' in text
    assert 'unit_type="psu",unit="PSU.Slot.1"} 1' in text
    assert (
        'relay_server_cpu_usage_percent{component="SRV-01",host="dellesx01",vendor="dell"} 97'
        in text
    )
    assert (
        'port="vmnic0",port_type="ethernet",path="a",switch="SW-01",switch_port="Eth1/21"} 0'
        in text
    )
    assert (
        'relay_server_port_link_changes_total{component="SRV-01",host="dellesx01",vendor="dell",port="vmnic0"} 1'
        in text
    )


@pytest.mark.anyio
async def test_metrics_are_open_to_prometheus_without_the_token():
    m, _ = machine()
    async with served(m) as (_devices, app):
        transport = httpx.ASGITransport(app)
        async with httpx.AsyncClient(transport=transport, base_url="http://dell.test") as http:
            response = await http.get("/metrics")
    assert response.status_code == 200
    assert "relay_server_up" in response.text


def test_every_log_record_is_accepted_by_relays_loki_reader():
    m, clock = machine()
    apply(m, "fail dimm-a1")
    apply(m, "cpu 97")
    apply(m, "flap vmnic0")
    clock.advance(25)
    apply(m, "off")
    events = m.events(-1, m.now_s())
    body = otlp_logs(m, events)
    logs = body["resourceLogs"][0]
    assert logs["resource"]["attributes"][0]["value"]["stringValue"] == "relay-simulations"
    stored = [
        normalize(int(r["timeUnixNano"]), r["body"]["stringValue"])
        for r in logs["scopeLogs"][0]["logRecords"]
    ]
    assert None not in stored
    assert {s["component"] for s in stored} == {"SRV-01"}
    assert {s["source"] for s in stored} == {"servers"}
    details = {(s["kind"], s["details"].get("event")): s["details"] for s in stored}
    assert details[("syslog", "MEM0001")]["member"] == "DIMM.Socket.A1"
    assert details[("pressure", "CPU9001")]["value"] == 97
    assert details[("syslog", "NIC100")]["port"] == "vmnic0"
    assert details[("syslog", "SYS1001")]["state"] == "off"
    assert json.loads(logs["scopeLogs"][0]["logRecords"][0]["body"]["stringValue"])["simulated"]


def test_the_console_names_units_as_people_type_them_and_refuses_unknown_ones():
    m, _ = machine()
    assert apply(m, "fail PSU2") == "PSU.Slot.2 failed."
    assert apply(m, "fail disk1") == "Disk.Bay.1 failed."
    assert apply(m, "fail fan.embedded.4") == "Fan.Embedded.4 failed."
    assert apply(m, "fail gpu1").startswith("Unknown unit")
    assert apply(m, "down eth9").startswith("Unknown port")
    assert apply(m, "cpu 140") == "cpu takes a percent from 0 to 100."
    assert apply(m, "clear") == "Ended 3 faults."
    assert apply(m, "status") == "No fault is active."


@pytest.mark.anyio
async def test_the_model_reads_a_connected_dell_server_at_the_time_of_the_fault(cfg):
    m, clock = machine()
    clock.advance(30)
    apply(m, "fail fan2")
    alert_at = clock.now.isoformat()
    clock.advance(60)
    apply(m, "clear")
    async with served(m) as (devices, _app):
        with TestClient(create_app(cfg)) as client:
            provider = connections.build(settings=cfg, db=client.app.state.db, devices=devices)
            provider.connect("SRV-01", NewConnection(kind="dell_server", url=URL, token=TOKEN))
            deps = client.app.state.services
            case = deps.incidents.get("INC-0043")
            snapshot = await deps.integrations.snapshot(case)
            context = ToolContext(
                case, snapshot, deps.knowledge, deps.incidents, deps.archive, connections=provider
            )
            then = await call_tool(context, "dell_read_thermal", component="SRV-01", at=alert_at)
            log = await call_tool(context, "dell_read_lifecycle_log", component="SRV-01", limit=1)
            missing = await call_tool(context, "dell_read_system", component="SRV-02")

    fans = {f["Id"]: f for f in then.data["Fans"]}
    assert then.connected and fans["Fan.Embedded.2"]["Health"] == "Critical"
    assert fans["Fan.Embedded.2"]["ReadingRPM"] == 0
    assert [r["MessageId"] for r in log.data["Members"]] == ["FAN0000"]
    assert not missing.connected and missing.data is None
    schema = registry.tools["dell_read_thermal"].input.model_json_schema()["properties"]
    # The model names a server and a moment, never where or how to connect.
    assert set(schema) == {"component", "at"}
