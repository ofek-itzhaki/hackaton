"""The MCP server of a Dell server (mcp-servers/dell) reading the lab simulator, and Relay reading it.

fixtures/simulator_components.json holds real answers of the simulator's component API
(GET /api/v1/components/{id}, branch sim/components-api), one per 10 simulated seconds.
"""

import copy
import json
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest
from dell_mcp.components import Components
from dell_mcp.history import History
from dell_mcp.server import asgi, build, poll
from fakes import call_tool
from fastapi.testclient import TestClient

from app.contracts.connections import NewConnection
from app.core.devices import DeviceError, Devices
from app.main import create_app
from app.modules.agent.tools import ToolContext, registry
from app.modules.connections import service as connections

TOKEN = "fake-dell-token"
URL = "http://dellesx01.test/mcp"
SIMULATOR = "http://127.0.0.1:8100"
RECORDED = json.loads((Path(__file__).parent / "fixtures/simulator_components.json").read_text())


class Simulator:
    """Serves one recorded answer at a time. `tick()` moves to the next sample."""

    def __init__(self, answers: list[dict], status: int = 200):
        self.answers = copy.deepcopy(answers)
        self.index = 0
        self.status = status

    def tick(self) -> None:
        self.index += 1

    async def __call__(self, scope, receive, send):
        if self.status != 200:
            body = {"error": "x"}
        else:
            body = self.answers[self.index]
        await send(
            {
                "type": "http.response.start",
                "status": self.status,
                "headers": [(b"content-type", b"application/json")],
            }
        )
        await send({"type": "http.response.body", "body": json.dumps(body).encode()})


def changed(answer: dict, kind: str, value, key: str | None = None, match: str | None = None):
    for row in answer["item"]["observations"]:
        if row["kind"] == kind and (key is None or row["data"].get(key) == match):
            row["data"]["value"] = value
    return answer


def switched_off(answer: dict) -> dict:
    """What the simulator sends for a server that is down: no CPU or parts, every link down."""
    answer["item"]["online"] = False
    rows = [r for r in answer["item"]["observations"] if r["kind"] in ("device_up", "port_up")]
    for row in rows:
        row["data"]["value"] = 0
    answer["item"]["observations"] = rows
    return answer


@asynccontextmanager
async def served(simulator, component: str = "dellesx01"):
    components = Components(SIMULATOR, component, transport=httpx.ASGITransport(simulator))
    history = History()
    server = build(components, history)
    app = asgi(server, TOKEN)
    async with server.session_manager.run():
        yield Devices(transport=httpx.ASGITransport(app)), components, history


async def read(devices: Devices, tool: str, **arguments) -> dict:
    return (await devices.call(URL, TOKEN, tool, arguments)).data


async def play(simulator: Simulator, components: Components, history: History) -> None:
    """Reads every recorded sample, as the server's own polling does."""
    for i in range(len(simulator.answers)):
        simulator.index = i
        await poll(components, history)


@pytest.mark.anyio
async def test_every_tool_only_reads_and_needs_the_token():
    async with served(Simulator(RECORDED["healthy"])) as (devices, _, _):
        async with devices.connect(URL, TOKEN) as client:
            tools = (await client.list_tools()).tools
        with pytest.raises(DeviceError, match="refused the token"):
            await devices.call(URL, "fake-wrong-token", "get_system", {})
    assert {t.name for t in tools} == {
        "get_system",
        "get_hardware",
        "get_network_ports",
        "get_cpu_usage",
        "get_changes",
    }
    assert all(t.annotations.readOnlyHint is True for t in tools)
    assert all(t.annotations.destructiveHint is False for t in tools)


@pytest.mark.anyio
async def test_a_healthy_server_reads_as_the_simulator_reports_it():
    async with served(Simulator(RECORDED["healthy"])) as (devices, _, _):
        system = await read(devices, "get_system")
        hardware = await read(devices, "get_hardware")
        ports = await read(devices, "get_network_ports")
    assert system["Id"] == "dellesx01" and system["Model"] == "Dell R760"
    assert system["Location"] == {"Rack": "C01", "RackUnit": "28"}
    assert system["ManagementPort"] == "iDRAC to sw-mgmt Eth1/8"
    assert system["PowerState"] == "On"
    assert system["Status"] == {"Hardware": "OK", "Network": "OK"}
    assert system["AsOfS"] == 0
    assert {(p["Part"], p["Slot"], p["Health"]) for p in hardware["Parts"]} == {
        ("fan", "fan1", "OK"),
        ("psu", "psu1", "OK"),
        ("disk", "disk1", "OK"),
        ("dimm", "DIMM-A1", "OK"),
    }
    by_name = {p["Name"]: p for p in ports["Ports"]}
    assert set(by_name) == {"vmnic0", "vmnic1", "vmhba2", "vmhba3", "iDRAC"}
    assert by_name["vmnic0"]["ConnectedTo"] == {"Device": "SW-01", "Port": "Eth1/21", "Rack": "C01"}
    # One sample is not a minute of history.
    assert by_name["vmnic0"]["LinkChangesLastMinute"] is None


@pytest.mark.anyio
async def test_switch_down_is_read_at_the_time_of_the_fault_and_listed_as_changes():
    simulator = Simulator(RECORDED["switch-down"])
    async with served(simulator) as (devices, components, history):
        await play(simulator, components, history)
        before = await read(devices, "get_network_ports", at_s=20)
        during = await read(devices, "get_network_ports", at_s=40)
        system = await read(devices, "get_system", at_s=40)
        log = await read(devices, "get_changes", at_s=70)
    links = {p["Name"]: p["LinkStatus"] for p in during["Ports"]}
    assert links == {
        "vmnic0": "Down",
        "vmhba2": "Down",
        "vmnic1": "Up",
        "vmhba3": "Up",
        "iDRAC": "Up",
    }
    assert {p["LinkStatus"] for p in before["Ports"]} == {"Up"}
    assert system["Status"]["Network"] == "Warning"
    assert system["Status"]["Hardware"] == "OK"
    down = {(c["Which"], c["AsOfS"], c["From"], c["To"]) for c in log["Changes"]}
    assert ("OCP p1 (vmnic0)", 30, "Up", "Down") in down
    assert ("HBA p1 (vmhba2)", 30, "Up", "Down") in down
    assert all(c["What"] != "power" for c in log["Changes"])


@pytest.mark.anyio
async def test_a_flapping_port_counts_its_link_changes_in_the_last_minute():
    answers = copy.deepcopy(RECORDED["healthy"])
    for i, answer in enumerate(answers):
        changed(answer, "port_up", i % 2, "port", "OCP p2 (vmnic1)")
    simulator = Simulator(answers)
    async with served(simulator) as (devices, components, history):
        await play(simulator, components, history)
        ports = await read(devices, "get_network_ports", at_s=70)
    vmnic1 = next(p for p in ports["Ports"] if p["Name"] == "vmnic1")
    vmnic0 = next(p for p in ports["Ports"] if p["Name"] == "vmnic0")
    assert vmnic1["LinkChangesLastMinute"] == 6
    assert vmnic0["LinkChangesLastMinute"] == 0


@pytest.mark.anyio
async def test_a_failed_part_and_high_cpu_show_in_the_answers():
    answers = copy.deepcopy(RECORDED["healthy"][:3])
    changed(answers[2], "component_up", 0, "slot", "psu1")
    changed(answers[2], "cpu_percent", 97)
    simulator = Simulator(answers)
    async with served(simulator) as (devices, components, history):
        await play(simulator, components, history)
        hardware = await read(devices, "get_hardware")
        cpu = await read(devices, "get_cpu_usage")
        log = await read(devices, "get_changes")
    psu = next(p for p in hardware["Parts"] if p["Slot"] == "psu1")
    assert psu["Health"] == "Critical"
    assert cpu["CPUUsagePercent"] == 97
    assert [s["AsOfS"] for s in cpu["Samples"]] == [0, 10, 20]
    found = {(c["What"], c["Which"], c["To"], c["Severity"]) for c in log["Changes"]}
    assert found == {("psu", "psu1", "Critical", "Critical"), ("cpu", "usage", "High", "Warning")}


@pytest.mark.anyio
async def test_a_server_that_is_off_has_no_cpu_or_parts_rather_than_zero():
    answers = copy.deepcopy(RECORDED["healthy"][:2])
    switched_off(answers[1])
    simulator = Simulator(answers)
    async with served(simulator) as (devices, components, history):
        await play(simulator, components, history)
        system = await read(devices, "get_system")
        hardware = await read(devices, "get_hardware")
        cpu = await read(devices, "get_cpu_usage")
        log = await read(devices, "get_changes")
    assert system["PowerState"] == "Off"
    assert system["CPUUsagePercent"] is None
    assert system["Status"] == {"Hardware": None, "Network": None}
    assert hardware["Parts"] == []
    assert "No part was measured" in hardware["Note"]
    assert cpu["CPUUsagePercent"] is None
    whats = {(c["What"], c["To"]) for c in log["Changes"]}
    assert ("power", "Off") in whats
    # Parts that stopped being measured did not fail.
    assert not any(c["To"] == "Critical" for c in log["Changes"] if c["What"] != "power")


@pytest.mark.anyio
async def test_a_new_run_starts_an_empty_history():
    first = copy.deepcopy(RECORDED["switch-down"])
    second = copy.deepcopy(RECORDED["healthy"][:1])
    simulator = Simulator(first + second)
    async with served(simulator) as (devices, components, history):
        await play(simulator, components, history)
        with pytest.raises(DeviceError, match="Only seconds 0 to 0"):
            await read(devices, "get_system", at_s=40)
    assert history.run_id() == "run-healthy"


@pytest.mark.anyio
async def test_the_simulator_failing_or_another_vendor_is_reported_without_the_address():
    async with served(Simulator([], status=404), component="dellesx09") as (devices, _, _):
        with pytest.raises(DeviceError, match="has no component dellesx09"):
            await read(devices, "get_system")
    async with served(Simulator([], status=503)) as (devices, _, _):
        with pytest.raises(DeviceError, match="no sample yet"):
            await read(devices, "get_system")
    async with served(Simulator(RECORDED["not-dell"]), component="ciscowin01") as (devices, _, _):
        with pytest.raises(DeviceError, match="ciscowin01 is not a Dell server"):
            await read(devices, "get_system")

    async def silent(scope, receive, send):
        raise httpx.ConnectError("unreachable")

    async with served(silent) as (devices, _, _):
        with pytest.raises(DeviceError) as unreachable:
            await read(devices, "get_cpu_usage")
    assert "did not answer" in str(unreachable.value)
    assert "8100" not in str(unreachable.value)


@pytest.mark.anyio
async def test_the_model_reads_a_connected_dell_server_at_the_time_of_the_fault(cfg):
    simulator = Simulator(RECORDED["switch-down"])
    async with served(simulator) as (devices, components, history):
        await play(simulator, components, history)
        with TestClient(create_app(cfg)) as client:
            provider = connections.build(settings=cfg, db=client.app.state.db, devices=devices)
            # Relay still lists the Dell servers as SRV-01 and SRV-02 (app/data/discovered.json).
            provider.connect("SRV-01", NewConnection(kind="dell_server", url=URL, token=TOKEN))
            deps = client.app.state.services
            case = deps.incidents.get("INC-0043")
            snapshot = await deps.integrations.snapshot(case)
            context = ToolContext(
                case, snapshot, deps.knowledge, deps.incidents, deps.archive, connections=provider
            )
            ports = await call_tool(context, "dell_read_network_ports", component="SRV-01", at_s=40)
            missing = await call_tool(context, "dell_read_system", component="SRV-02")

    links = {p["Name"]: p["LinkStatus"] for p in ports.data["Ports"]}
    assert ports.connected and links["vmnic0"] == "Down" and links["vmnic1"] == "Up"
    assert not missing.connected and missing.data is None
    schema = registry.tools["dell_read_network_ports"].input.model_json_schema()["properties"]
    # The model names a server and a moment, never where or how to connect.
    assert set(schema) == {"component", "at_s"}
