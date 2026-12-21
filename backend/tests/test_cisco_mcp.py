"""The MCP server of a Cisco server (mcp-servers/cisco), reading the lab's components API, and
Relay reading it.

fixtures/cisco_components_api.json holds the simulator's own answers to
GET /api/v1/components/SRV-01 in four cases: healthy, dimm, server-down and server (CPU 99%).
"""

import json
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest
from cisco_mcp.components import Components
from cisco_mcp.server import asgi, build
from fakes import answer, scripted_llm, use_tool
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.contracts.connections import NewConnection
from app.core.devices import DeviceError, Devices
from app.main import create_app
from app.modules.agent.tools import ToolContext, registry
from app.modules.connections import service as connections

TOKEN = "fake-cisco-token"
URL = "http://ciscowin01.test/mcp"
LAB = "http://lab.test:8100"
CASES = json.loads((Path(__file__).parent / "fixtures/cisco_components_api.json").read_text())
TOOLS = {"get_system", "get_hardware", "get_network_ports", "get_performance"}


class FakeLab:
    """The simulator's components API, answering one case. Records each request it gets."""

    def __init__(self, case: str | None):
        self.body = CASES[case] if case else None
        self.requests: list[tuple[str, str]] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append((request.method, request.url.path))
        if self.body is None:
            return httpx.Response(503, json={"error": "No samples available"})
        item = self.body["item"]
        wanted = request.url.path.removeprefix("/api/v1/components/")
        if wanted not in (item["id"], item["alias"]):
            return httpx.Response(404, json={"error": "Unknown component"})
        return httpx.Response(200, json=self.body)


@asynccontextmanager
async def served(lab: FakeLab, component: str = "SRV-01"):
    """The Cisco MCP server inside the test, reading the fake API, and Relay's device client."""
    server = build(Components(LAB, component, transport=httpx.MockTransport(lab.handle)))
    app = asgi(server, TOKEN)
    async with server.session_manager.run():
        yield Devices(transport=httpx.ASGITransport(app))


async def read(devices: Devices, tool: str) -> dict:
    data = (await devices.call(URL, TOKEN, tool, {})).data
    assert isinstance(data, dict)
    return data


@pytest.mark.anyio
async def test_every_tool_only_reads_needs_the_token_and_sends_only_get():
    lab = FakeLab("healthy")
    async with served(lab) as devices:
        async with devices.connect(URL, TOKEN) as client:
            tools = (await client.list_tools()).tools
        with pytest.raises(DeviceError, match="refused the token"):
            await devices.call(URL, "fake-wrong-token", "get_system", {})
        for name in TOOLS:
            await read(devices, name)
    assert {t.name for t in tools} == TOOLS
    assert all(t.annotations.readOnlyHint is True for t in tools)
    assert all(t.annotations.destructiveHint is False for t in tools)
    assert set(lab.requests) == {("GET", "/api/v1/components/SRV-01")}


@pytest.mark.anyio
async def test_a_healthy_server_is_on_with_every_part_ok_and_every_port_up():
    async with served(FakeLab("healthy")) as devices:
        system = await read(devices, "get_system")
        ports = await read(devices, "get_network_ports")
        load = await read(devices, "get_performance")

    assert system["Component"] == "ciscowin01" and system["Alias"] == "SRV-01"
    assert system["PowerState"] == "On" and system["Health"] == "OK"
    assert system["FailedParts"] == [] and system["Model"] == "Cisco C240 M7"
    assert system["OperatingSystem"]["Name"] == "Windows"
    links = {p["Port"]: (p["LinkStatus"], p["Peer"], p["PeerPort"]) for p in ports["Ports"]}
    assert links == {
        "VIC port 1 (Ethernet 1)": ("Up", "SW-01", "Eth1/31"),
        "VIC port 2 (Ethernet 2)": ("Up", "SW-02", "Eth1/31"),
        "HBA p1 (Port 0)": ("Up", "SW-01", "fc1/45"),
        "HBA p2 (Port 1)": ("Up", "SW-02", "fc1/45"),
        "CIMC (M)": ("Up", "sw-mgmt", "Eth1/10"),
    }
    assert ports["Ports"][0]["OsCounters"]["RxErrorsTotal"] == 0
    assert load["CpuPercent"] == 32 and load["WriteMs"] == 5


@pytest.mark.anyio
async def test_a_failed_dimm_shows_in_the_health_and_in_its_part():
    async with served(FakeLab("dimm")) as devices:
        system = await read(devices, "get_system")
        hardware = await read(devices, "get_hardware")

    assert system["Health"] == "Critical" and system["FailedParts"] == ["DIMM-A1"]
    parts = {m["Slot"]: m["Health"] for m in hardware["Members"]}
    assert parts == {"fan1": "OK", "psu1": "OK", "disk1": "OK", "DIMM-A1": "Critical"}


@pytest.mark.anyio
async def test_a_server_that_is_off_has_no_cpu_usage_rather_than_zero():
    async with served(FakeLab("server-down")) as devices:
        system = await read(devices, "get_system")
        hardware = await read(devices, "get_hardware")
        load = await read(devices, "get_performance")
        ports = await read(devices, "get_network_ports")

    assert system["PowerState"] == "Off" and system["Health"] is None
    assert hardware["Members"] == [] and "not measured" in hardware["Note"]
    assert load["CpuPercent"] is None and load["WriteMs"] is None
    assert load["OperatingSystem"]["LocalWaitMs"] is None
    assert load["OperatingSystem"]["Quality"] == "unknown"
    assert {p["LinkStatus"] for p in ports["Ports"]} == {"Down"}


@pytest.mark.anyio
async def test_a_loaded_server_shows_its_cpu_and_local_wait():
    async with served(FakeLab("server")) as devices:
        load = await read(devices, "get_performance")
    assert load["CpuPercent"] == 99 and load["WriteMs"] == 240
    assert load["OperatingSystem"]["LocalWaitMs"] == 235
    assert load["AsOfSeconds"] == 130


@pytest.mark.anyio
async def test_unknown_components_an_empty_lab_and_other_devices_are_refused_with_a_reason():
    async with served(FakeLab("healthy"), component="SRV-09") as devices:
        with pytest.raises(DeviceError, match="knows no component SRV-09") as unknown:
            await read(devices, "get_system")
    async with served(FakeLab(None)) as devices:
        with pytest.raises(DeviceError, match="no samples yet"):
            await read(devices, "get_system")
    dell = FakeLab("healthy")
    assert dell.body is not None
    dell.body = {**dell.body, "item": {**dell.body["item"], "model": "Dell R760"}}
    async with served(dell) as devices:
        with pytest.raises(DeviceError, match="is not a Cisco server"):
            await read(devices, "get_system")
    assert "lab.test" not in str(unknown.value)


class Conclusion(BaseModel):
    summary: str


@pytest.mark.anyio
async def test_the_model_reads_a_connected_cisco_server_through_relay(cfg):
    turns = [
        use_tool("cisco_server_read_hardware", component="SRV-01"),
        use_tool("cisco_server_read_system", component="SRV-02"),
        answer({"summary": "DIMM-A1 of SRV-01 failed"}),
    ]
    llm, requests = scripted_llm(cfg, turns)
    async with served(FakeLab("dimm")) as devices:
        with TestClient(create_app(cfg)) as client:
            provider = connections.build(settings=cfg, db=client.app.state.db, devices=devices)
            provider.connect("SRV-01", NewConnection(kind="cisco_server", url=URL, token=TOKEN))
            deps = client.app.state.services
            case = deps.incidents.get("INC-0043")
            snapshot = await deps.integrations.snapshot(case)
            context = ToolContext(
                case, snapshot, deps.knowledge, deps.incidents, deps.archive, connections=provider
            )
            async for _message in llm.run(
                "system", "question", registry.build(context), Conclusion
            ):
                pass
    await llm.close()

    hardware, missing = [
        json.loads(r["messages"][-1]["content"][0]["content"]) for r in requests[1:]
    ]
    assert hardware["connected"] is True
    parts = {m["Slot"]: m["Health"] for m in hardware["data"]["Members"]}
    assert parts["DIMM-A1"] == "Critical"
    assert missing["connected"] is False and missing["data"] is None
    schema = registry.tools["cisco_server_read_hardware"].input.model_json_schema()["properties"]
    # The model names a server, never where or how to connect.
    assert set(schema) == {"component"}
