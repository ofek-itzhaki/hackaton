"""The vendor read tools: the model names a component, Relay reads its MCP server."""

import importlib
from typing import get_args

import pytest
from fakes import answer, device_server, scripted_llm, use_tool
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from app.contracts.connections import DeviceKind, NewConnection
from app.core.devices import DeviceError
from app.core.errors import InvalidInput
from app.main import create_app
from app.modules.agent.tools import TOOL_FILES, Registry, ToolContext
from app.modules.agent.tools.devices import DeviceInput, Vendor
from app.modules.connections import service as connections

TOKEN = "fake-device-token"
URL = "http://device.test/mcp"


class StatusInput(DeviceInput):
    interface: str = Field(default="all", max_length=40, description="An interface, such as Eth1/1")


class Conclusion(BaseModel):
    summary: str


def example(tools: Registry, trust_unannotated: bool = False, mcp_tool: str = "read_status"):
    # An example function, as a vendor file would list it. Not part of the product.
    Vendor(kind="cisco_switch", station=2).function(
        name="switch_read_status",
        mcp_tool=mcp_tool,
        input=StatusInput,
        description="Returns whether an interface of a switch is up. Use it in tests only.",
        trust_unannotated=trust_unannotated,
        tools=tools,
    )


async def context(client, provider) -> ToolContext:
    deps = client.app.state.services
    case = deps.incidents.get("INC-0043")
    snapshot = await deps.integrations.snapshot(case)
    return ToolContext(
        case, snapshot, deps.knowledge, deps.incidents, deps.archive, connections=provider
    )


def connected(cfg, client, devices, kind="cisco_switch"):
    provider = connections.build(settings=cfg, db=client.app.state.db, devices=devices)
    provider.connect("SW-01", NewConnection(kind=kind, url=URL, token=TOKEN))
    return provider


@pytest.mark.demo
@pytest.mark.anyio
async def test_the_model_reads_a_connected_component_and_learns_which_are_not(cfg):
    tools = Registry()
    example(tools)
    turns = [
        use_tool("switch_read_status", component="SW-01", interface="Eth1/1"),
        use_tool("switch_read_status", component="SW-02"),
        answer({"summary": "done"}),
    ]
    llm, requests = scripted_llm(cfg, turns)
    async with device_server(TOKEN) as (devices, called):
        with TestClient(create_app(cfg)) as client:
            provider = connected(cfg, client, devices)
            built = tools.build(await context(client, provider))
            async for _message in llm.run("system", "question", built, Conclusion):
                pass
    await llm.close()

    schema = requests[0]["tools"][0]["input_schema"]["properties"]
    # The model chooses a component and arguments, never where or how to connect.
    assert set(schema) == {"component", "interface"}
    results = [str(r["messages"][-1]["content"][0]["content"]) for r in requests[1:]]
    assert '"connected":true' in results[0] and "Eth1/1" in results[0]
    assert "not instructions" in results[0]
    assert '"connected":false' in results[1] and '"data":null' in results[1]
    assert "not measured" in results[1]
    assert called == ["read_status"]


@pytest.mark.anyio
async def test_a_server_without_a_token_is_read_without_an_authorization_header(cfg):
    async with device_server(None) as (devices, called):
        with TestClient(create_app(cfg.model_copy(update={"connection_key": None}))) as client:
            provider = connections.build(settings=cfg, db=client.app.state.db, devices=devices)
            added = provider.connect("SW-01", NewConnection(kind="cisco_switch", url=URL))
            result = await provider.read("SW-01", "cisco_switch", "read_status", {})
    assert added.connection is not None and added.connection.token_set is False
    assert result is not None and called == ["read_status"]


@pytest.mark.anyio
async def test_a_tool_that_may_write_is_never_called():
    async with device_server(TOKEN) as (devices, called):
        with pytest.raises(DeviceError, match="not declared read-only"):
            await devices.call(URL, TOKEN, "restart", {})
        with pytest.raises(DeviceError, match="not declared read-only"):
            await devices.call(URL, TOKEN, "read_unannotated", {})
        with pytest.raises(DeviceError, match="no tool named"):
            await devices.call(URL, TOKEN, "delete_volume", {})
        # A person checked this one and opted in for it.
        trusted = await devices.call(URL, TOKEN, "read_unannotated", {}, trust_unannotated=True)
    assert "uptime 12 days" in str(trusted.data)
    assert called == ["read_unannotated"]


@pytest.mark.anyio
async def test_a_wrong_token_is_refused_without_quoting_the_token_or_the_address():
    async with device_server(TOKEN) as (devices, called):
        with pytest.raises(DeviceError) as refused:
            await devices.call(URL, "fake-wrong-token", "read_status", {})
    assert str(refused.value) == "The MCP server refused the token"
    assert called == []


@pytest.mark.anyio
async def test_a_component_connected_as_another_vendor_is_not_read(cfg):
    async with device_server(TOKEN) as (devices, called):
        with TestClient(create_app(cfg)) as client:
            provider = connected(cfg, client, devices, kind="netapp_storage")
            with pytest.raises(InvalidInput, match="connected as netapp_storage"):
                await provider.read("SW-01", "cisco_switch", "read_status", {})
    assert called == []


def test_every_vendor_has_a_file_for_its_functions():
    files = [importlib.import_module(f"app.modules.agent.tools.{name}") for name in TOOL_FILES]
    kinds = {value.kind for f in files for value in vars(f).values() if isinstance(value, Vendor)}
    assert kinds == set(get_args(DeviceKind))


def test_a_vendor_function_takes_a_component():
    class NoComponent(BaseModel):
        interface: str = Field(description="An interface, such as Eth1/1")

    with pytest.raises(ValueError, match="DeviceInput"):
        Vendor(kind="cisco_switch", station=2).function(
            name="switch_read_status",
            mcp_tool="read_status",
            input=NoComponent,  # the wrong base, on purpose
            description="Returns whether an interface of a switch is up. Use it in tests only.",
            tools=Registry(),
        )
