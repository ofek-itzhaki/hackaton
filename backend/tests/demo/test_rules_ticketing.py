import json

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.contracts.agent import ConclusiveReport
from app.contracts.integrations import Snapshot
from app.core.samples import incident_sample
from app.main import create_app

pytestmark = pytest.mark.demo


@pytest.fixture
def rules(cfg, monkeypatch):
    cfg.snow_enabled = True
    cfg.snow_instance = "example"
    cfg.snow_token = SecretStr("test")
    cfg.snow_groups = {"network": "a" * 32, "ha": "b" * 32, "server": "c" * 32, "storage": "d" * 32}
    tickets = []

    async def send(self, request: httpx.Request, **kwargs) -> httpx.Response:
        assert request.url.host == "example.service-now.com"
        assert request.url.path == "/api/now/table/incident"
        if request.method == "GET":
            return httpx.Response(200, json={"result": tickets}, request=request)
        assert request.method == "POST"
        tickets.append(json.loads(request.content))
        return httpx.Response(201, json={"result": {"sys_id": "test"}}, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    with TestClient(create_app(cfg)) as client:
        yield client, tickets


@pytest.mark.parametrize(
    "case,group,signal",
    [
        ("INC-0043", "a", "CRC errors"),
        ("INC-0044", "a", "CP-02 is down"),
        ("INC-0045", "c", "235 ms"),
    ],
)
def test_measured_rules_ticket_without_a_model(rules, case: str, group: str, signal: str) -> None:
    client, tickets = rules
    deps = client.app.state.services
    incident = deps.incidents.get(case)
    assert not client.app.state.settings.llm_api_key
    if incident.status == "resolved":
        client.post("/api/investigations", json={"incident_id": case})
        assert not tickets
        deps.incidents.reopen(case, incident.opened_at)
    client.get(f"/api/incidents/{case}/report")
    assert not tickets
    for _ in range(2):
        response = client.post("/api/investigations", json={"incident_id": case})
        assert response.status_code == 202
    (ticket,) = tickets
    assert ticket["assignment_group"] == group * 32
    body = ticket["description"]
    assert "Conclusion:" in body and signal in body
    report = client.get(f"/api/incidents/{case}/report").json()
    assert all(f["text"] in body for f in report["findings"])
    assert report["recovery"] in body


@pytest.mark.parametrize("volume,status", [(120, "up"), (None, "down")])
def test_netapp_routes_to_storage_only_with_direct_evidence(
    rules, monkeypatch, volume: int | None, status: str
) -> None:
    client, tickets = rules
    deps = client.app.state.services
    case = deps.incidents.get("INC-0043")
    snapshot = deps.integrations.preview(case)
    point = incident_sample(snapshot)
    point.volume_ms = volume
    snapshot.interfaces = [{"lif": "lif-a", "status": status}]

    async def measured(incident) -> Snapshot:
        return snapshot

    monkeypatch.setattr(deps.integrations, "snapshot", measured)
    # CRC and storage faults compete, so no automatic assignment yet.
    client.post("/api/investigations", json={"incident_id": case.id})
    assert not tickets
    point.sw01_crc = snapshot.samples[0].sw01_crc
    client.post("/api/investigations", json={"incident_id": case.id})
    (ticket,) = tickets
    assert ticket["assignment_group"] == "d" * 32
    assert "Assessment: storage" in ticket["description"]
    assert "storage team" in ticket["description"]
    assert ("120 ms" if volume else "lif-a down") in ticket["description"]


def test_rules_use_only_direct_unambiguous_measurements(rules) -> None:
    client, _ = rules
    deps = client.app.state.services
    case = deps.incidents.get("INC-0043")
    snapshot = deps.integrations.preview(case)
    point = incident_sample(snapshot)
    case.scenario = "server"
    assert deps.agent.report(case, snapshot).scenario == "network"
    point.local_wait_ms = 200
    assert not isinstance(deps.agent.report(case, snapshot), ConclusiveReport)
    point.local_wait_ms = None
    point.sw01_crc = 0  # Counter reset, not new CRC errors.
    assert not isinstance(deps.agent.report(case, snapshot), ConclusiveReport)
    snapshot.calls = [
        {
            "tool": "get_nd_fabric_network_analytics",
            "result": {
                "items": [
                    {
                        "kind": "port",
                        "quality": "ok",
                        "component": "SW-01",
                        "data": {"oper": "down"},
                    }
                ]
            },
        }
    ]
    assert isinstance(deps.agent.report(case, snapshot), ConclusiveReport)
    assert not isinstance(deps.agent.report(case, Snapshot.empty("live")), ConclusiveReport)


def test_unconnected_storage_does_not_hide_a_live_switch_fault(rules, monkeypatch) -> None:
    client, tickets = rules
    deps = client.app.state.services
    case = deps.incidents.get("INC-0043")
    snapshot = deps.integrations.preview(case)
    snapshot.mode = "live"
    client.app.state.settings.measurements = "live"

    async def measured(incident) -> Snapshot:
        return snapshot

    monkeypatch.setattr(deps.integrations, "snapshot", measured)
    snapshot.missing = ["SW-01"]
    client.post("/api/investigations", json={"incident_id": case.id})
    assert not tickets
    snapshot.missing = ["NA-01", "CP-02"]
    client.post("/api/investigations", json={"incident_id": case.id})
    (ticket,) = tickets
    assert ticket["assignment_group"] == "a" * 32
    assert "NA-01 was not measured" in ticket["description"]


def test_a_rejected_token_is_renewed_for_the_next_report(cfg, monkeypatch) -> None:
    cfg.snow_enabled = True
    cfg.snow_instance = "example"
    cfg.snow_client_id = "lab"
    cfg.snow_client_secret = SecretStr("test")
    cfg.snow_groups = {"network": "a" * 32}
    issued, tickets = [], []

    async def send(self, request: httpx.Request, **kwargs) -> httpx.Response:
        if request.url.path == "/oauth_token.do":
            issued.append(f"token-{len(issued) + 1}")
            return httpx.Response(
                200, json={"access_token": issued[-1], "expires_in": 1800}, request=request
            )
        # ServiceNow revoked the first token long before it expires.
        if request.headers["Authorization"] == "Bearer token-1":
            return httpx.Response(401, request=request)
        if request.method == "GET":
            return httpx.Response(200, json={"result": tickets}, request=request)
        tickets.append(json.loads(request.content))
        return httpx.Response(201, json={"result": {"sys_id": "test"}}, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    with TestClient(create_app(cfg)) as client:
        client.post("/api/investigations", json={"incident_id": "INC-0043"})
        assert not tickets
        client.post("/api/investigations", json={"incident_id": "INC-0043"})
        assert len(tickets) == 1
        assert issued == ["token-1", "token-2"]
