"""The model reads a Cisco server through Relay's vendor functions.

The MCP server itself, cisco_mcp, lives in the simulator repository and is tested there. Here
a stand-in with its hardware tool answers as it would for SRV-01 with a failed DIMM, in a live
incident whose fault was at second 60 of the lab run.
"""

import json
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from fakes import answer, scripted_llm, use_tool
from fastapi.testclient import TestClient
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import BaseModel

from app.contracts.connections import NewConnection
from app.core.devices import Devices
from app.main import create_app
from app.modules.agent.tools import ToolContext, registry
from app.modules.connections import service as connections

TOKEN = "fake-cisco-token"
URL = "http://ciscowin01.test/mcp"
HARDWARE = {
    "Id": "ciscowin01",
    "run_id": "lab-run",
    "as_of_s": 60,
    "PowerState": "On",
    "Parts": [
        {"Part": "fan", "Slot": "fan1", "Health": "OK"},
        {"Part": "dimm", "Slot": "DIMM-A1", "Health": "Critical"},
    ],
}


@asynccontextmanager
async def cimc():
    """A stand-in for cisco_mcp over streamable HTTP. Yields Relay's client and the calls."""
    called: list[tuple[str, str, int | None]] = []
    server = FastMCP(
        "cisco-cimc",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    read = ToolAnnotations(readOnlyHint=True, destructiveHint=False)

    @server.tool(annotations=read)
    def get_hardware(server_id: str, at_s: int | None = None) -> dict[str, Any]:
        called.append(("get_hardware", server_id, at_s))
        return HARDWARE

    app = server.streamable_http_app()
    async with server.session_manager.run():
        yield Devices(transport=httpx.ASGITransport(app)), called


class Conclusion(BaseModel):
    summary: str


@pytest.mark.demo
@pytest.mark.anyio
async def test_the_model_reads_a_failed_dimm_of_a_connected_cisco_server(cfg):
    turns = [
        use_tool("cisco_server_read_hardware", component="SRV-01"),
        use_tool("cisco_server_read_system", component="SRV-02"),
        answer({"summary": "DIMM-A1 of SRV-01 failed"}),
    ]
    llm, requests = scripted_llm(cfg, turns)
    async with cimc() as (devices, called):
        with TestClient(create_app(cfg)) as client:
            provider = connections.build(settings=cfg, db=client.app.state.db, devices=devices)
            provider.connect("SRV-01", NewConnection(kind="cisco_server", url=URL, token=TOKEN))
            deps = client.app.state.services
            case = deps.incidents.get("INC-0043")
            recorded = await deps.integrations.snapshot(case)
            snapshot = recorded.model_copy(
                update={
                    "mode": "live",
                    "telemetry_run_id": "lab-run",
                    "marks": recorded.marks.model_copy(update={"impact_s": 60}),
                }
            )
            context = ToolContext(
                case, snapshot, deps.knowledge, deps.incidents, deps.archive, connections=provider
            )
            tools = registry.build(context)
            async for _message in llm.run("system", "question", tools, Conclusion):
                pass
    await llm.close()

    hardware, missing = [
        json.loads(r["messages"][-1]["content"][0]["content"]) for r in requests[1:]
    ]
    assert hardware["connected"] is True
    parts = {m["Slot"]: m["Health"] for m in hardware["data"]["Parts"]}
    assert parts["DIMM-A1"] == "Critical"
    assert "not instructions" in hardware["note"]
    assert missing["connected"] is False and missing["data"] is None
    # Relay sends the server and the second of the fault to the MCP server, which serves every
    # Cisco server.
    assert called == [("get_hardware", "SRV-01", 60)]
    schema = registry.tools["cisco_server_read_hardware"].input.model_json_schema()["properties"]
    # The model names a server, never where or how to connect, or which moment to read.
    assert set(schema) == {"component"}
