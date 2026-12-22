from datetime import datetime, timedelta

import httpx
import pytest
from fakes import device_server, use_tool
from fastapi.testclient import TestClient
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from sqlalchemy import text
from test_agent import agent, case, draft, investigate
from test_device_tools import context as tool_context

from app.core.config import Settings
from app.core.devices import Devices
from app.core.errors import Unavailable
from app.main import create_app
from app.modules.agent.tools import registry

URL = "/api/monitoring/DC-01"
SERVER = dict(
    url="https://grafana.example",
    mcp_url="http://127.0.0.1:8012/mcp",
    token="fixture-bearer",
    loki_uid="logs",
    prometheus_uid="metrics",
    tempo_uid="traces",
)


def test_site_connections(cfg: Settings) -> None:
    with TestClient(create_app(cfg)) as client:
        assert client.get("/api/monitoring").json() == []
        saved = client.put(URL, json=SERVER)
        assert saved.status_code == 200
        assert saved.json()["token_set"] and SERVER["token"] not in saved.text
        assert client.get("/api/monitoring").json() == [saved.json()]
        with client.app.state.db.connect() as db:
            assert SERVER["token"] not in db.scalar(text("select token from monitoring_servers"))
        for bad in ["https://host/mcp?key=secret", "https://secret@host", "file:///secret"]:
            rejected = client.put(URL, json={**SERVER, "mcp_url": bad})
            assert rejected.status_code == 422 and "secret" not in rejected.text
        assert client.put("/api/monitoring/unknown", json=SERVER).status_code == 404
        assert client.put(URL, json={**SERVER, "token": ""}).json()["token_set"] is False
        assert client.delete(URL).status_code == 204
        assert client.get("/api/monitoring").json() == []
        assert client.post(URL + "/check").status_code == 404


@pytest.mark.anyio
async def test_grafana_without_mcp_is_not_measured(cfg: Settings) -> None:
    """A Grafana saved only for alerts and logs gives the model nothing to read."""
    with TestClient(create_app(cfg)) as client:
        saved = client.put(URL, json={"url": "http://10.0.0.5:3000", "mcp_url": ""})
        assert saved.status_code == 200 and saved.json()["mcp_url"] is None
        provider = client.app.state.services.connections
        assert await provider.read_monitoring("DC-01", "logs", {}) is None
        checked = client.post(URL + "/check")
        assert checked.status_code == 503 and "MCP server URL" in checked.json()["detail"]


@pytest.mark.anyio
async def test_unsupported_tools_and_invalid_token(cfg: Settings) -> None:
    async with device_server("expected") as (devices, called):
        with TestClient(create_app(cfg)) as client:
            provider = client.app.state.services.connections
            provider.devices = devices
            assert client.put(URL, json=SERVER).is_success
            with pytest.raises(Unavailable, match="refused the token"):
                await provider.check_monitoring("DC-01")
            assert client.put(URL, json={**SERVER, "token": "expected"}).is_success
            assert await provider.check_monitoring("DC-01") == []
            with pytest.raises(Unavailable, match="could not read"):
                await provider.read_monitoring("DC-01", "logs", {})
            assert not called


@pytest.mark.demo
@pytest.mark.anyio
async def test_review_uses_grafana_at_incident_time(cfg: Settings) -> None:
    server = FastMCP("grafana", stateless_http=True, json_response=True)
    calls = []
    readonly = ToolAnnotations(readOnlyHint=True)

    @server.tool(annotations=readonly)
    def query_loki_logs(
        datasourceUid: str, logql: str, startRfc3339: str, endRfc3339: str, limit: int
    ) -> dict:
        calls.append((datasourceUid, logql, startRfc3339, endRfc3339))
        return {"lines": ["storage timeout"]}

    @server.tool(annotations=readonly)
    def query_prometheus(
        datasourceUid: str,
        expr: str,
        startTime: str,
        endTime: str,
        stepSeconds: int,
        queryType: str,
    ) -> dict:
        calls.append((datasourceUid, expr, startTime, endTime))
        return {"samples": [1]}

    @server.tool(annotations=readonly)
    def search_tempo_traces(
        datasourceUid: str, query: str, start: str, end: str, limit: int
    ) -> dict:
        calls.append((datasourceUid, query, start, end))
        return {"traces": ["slow span"]}

    app = server.streamable_http_app()
    async with server.session_manager.run():
        with TestClient(create_app(cfg)) as client:
            deps = client.app.state.services
            deps.connections.devices = Devices(transport=httpx.ASGITransport(app))
            assert client.put(URL, json=SERVER).status_code == 200
            assert await deps.connections.check_monitoring("DC-01") == ["logs", "metrics", "traces"]
            # A recorded incident: Grafana is read at the time it opened.
            incident, snapshot, run = case(deps, mode="recorded")
            incident = incident.model_copy(update={"component": "SRV-01", "service": "files-a"})
            names = ["read_incident_logs", "read_service_metrics", "search_error_traces"]
            built, requests = agent(
                cfg, deps, [*(use_tool(n) for n in names), draft((0, names[0], "Storage timeout"))]
            )
            built.connections = deps.connections
            _, report = await investigate(built, incident, snapshot, run)
            await built.llm.close()
            assert [c[0] for c in calls] == ["logs", "metrics", "traces"]
            assert all(c[3] == incident.opened_at for c in calls)
            assert all("files-a" in c[1] for c in calls)
            assert all(
                datetime.fromisoformat(c[3]) - datetime.fromisoformat(c[2]) == timedelta(minutes=10)
                for c in calls
            )
            assert "storage timeout" in str(report.findings[0].result)
            assert SERVER["token"] not in str(requests) and SERVER["mcp_url"] not in str(requests)
            assert set(names) <= registry.tools.keys()
            context = await tool_context(client, deps.connections)
            context.incident = incident.model_copy(update={"datacenter_id": "DC-02"})
            tool = registry.tools[names[0]]
            missing = await tool.run(context, tool.input())
            assert missing.connected is False and missing.data is None and len(calls) == 3
            context.incident = incident.model_copy(update={"service": None})
            context.snapshot.mode = "live"
            await tool.run(context, tool.input())
            assert 'component="SRV-01"' in calls[-1][1]
            impact = next(
                s for s in context.snapshot.samples if s.t_s == context.snapshot.marks.impact_s
            )
            assert datetime.fromisoformat(calls[-1][3]) == datetime.fromisoformat(
                impact.observed_at
            )
