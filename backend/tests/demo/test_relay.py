import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

pytestmark = pytest.mark.demo


@pytest.fixture
def client(cfg):
    with TestClient(create_app(cfg)) as api:
        yield api


def test_schema(client):
    path = Path(__file__).parents[3] / "docs/openapi.json"
    assert json.loads(path.read_text()) == client.app.openapi(), "Run make types"
    assert client.get("/api/health").json()["status"] == "ok"
    assert len(client.get("/api/incidents").json()) == 3
    assert len(client.get("/api/integrations").json()) == 5


@pytest.mark.parametrize(
    ("case", "result", "status"),
    [
        ("INC-0043", "Inspect the link remotely first", "errors"),
        ("INC-0044", "Restore the standby path", "healthy"),
        ("INC-0045", "Check the server first", "healthy"),
    ],
)
def test_diagnosis(client, case, result, status):
    root = "/api/incidents/" + case
    snapshot = client.get(root + "/snapshot").json()
    assert snapshot["telemetry_run_id"] == client.get(root).json()["telemetry_run_id"]
    topo = client.get("/api/topology", params={"incident_id": case}).json()
    assert len(topo["devices"]) == 18
    unmeasured = next(d for d in topo["devices"] if d["id"] == "PDU-01")
    assert unmeasured["status"] == "unknown"
    assert any(x["origin"] == "lab design" for x in topo["links"])
    device = client.get("/api/devices/SW-01", params={"incident_id": case}).json()
    assert device["status"] == status
    report = client.get(root + "/report").json()
    assert len(report["findings"]) == 5
    assert report["findings"][-1]["title"] == result
    assert report["confirmed_cause"] is None
    chat = client.post(
        "/api/chat", json={"incident_id": case, "question": "למה יש תקלה?", "at_s": 0}
    ).json()
    assert chat["sources"][0]["result"]["t_s"] == 0
    assert report["findings"][-1]["text"] in chat["ans"]


def test_knowledge_isolation(client):
    docs = "/api/knowledge/documents"
    assert {d["name"] for d in client.get(docs).json()} == {
        "runbook.md",
        "history.json",
        "mapping.csv",
    }
    d = client.post(
        docs, files={"file": ("handoff.md", "zebraprobe מוקד 17")}, data={"scope": "INC-0045"}
    )
    assert d.status_code == 201

    def ask(case):
        return client.post("/api/chat", json={"incident_id": case, "question": "zebraprobe"}).json()

    assert ask("INC-0043")["sources"] == []
    assert "מוקד 17" in ask("INC-0045")["ans"]
    assert client.delete(docs + "/" + d.json()["id"]).status_code == 204
    assert ask("INC-0045")["sources"] == []


@pytest.mark.parametrize(
    ("name", "content", "code"),
    [
        ("a.pdf", b"abc", 415),
        ("a.md", b"\xff", 422),
        ("x.csv", b" ", 422),
        ("x.txt", b"a" * 1048577, 413),
    ],
)
def test_invalid_upload(client, name, content, code):
    assert (
        client.post("/api/knowledge/documents", files={"file": (name, content)}).status_code == code
    )


def test_webhook_resume(client):
    url = "/api/webhooks/grafana"
    a = {
        "fingerprint": "linux",
        "startsAt": "2026-12-21T08:01:00Z",
        "labels": {"incident_id": "INC-0045"},
    }
    data = {"alerts": [a, a, {**a, "status": "resolved"}]}
    runs = client.post(url, json=data).json()
    assert len(runs) == 1
    run_id = runs[0]["id"]
    assert client.post(url, json=data).json()[0]["id"] == run_id
    assert len(client.get("/api/incidents/INC-0045/runs").json()) == 1
    base = "/api/investigations/" + run_id
    events = client.get(base + "/events").json()
    assert len(events) == 17 and events[-1]["type"] == "investigation.completed"
    s = client.get(base + "/stream?after=3", headers={"Last-Event-ID": "9"})
    assert [
        json.loads(line[6:]) for line in s.text.splitlines() if line.startswith("data: ")
    ] == events[9:]
    assert client.get(base + "/stream?after=17").text == ""
    assert client.post(url, json={"alerts": [{**a, "status": "resolved"}]}).json() == []


def test_missing_and_failure(client, monkeypatch):
    assert client.get("/api/incidents/missing/report").status_code == 404

    async def fail(_case):
        raise RuntimeError("private details")

    monkeypatch.setattr(client.app.state.services.integrations, "snapshot", fail)
    run = client.post("/api/investigations", json={"incident_id": "INC-0044"}).json()
    events = client.get("/api/investigations/" + run["id"] + "/events").json()
    assert events[-1]["type"] == "investigation.failed"
    assert "private details" not in str(events)


def test_one_provider_can_be_replaced(client, monkeypatch):
    from app.modules.topology import service

    class Fake:
        def build(self, snapshot):
            from app.contracts.topology import Topology

            return Topology(devices=[], links=[])

    monkeypatch.setattr(service, "build", lambda *, settings: Fake())
    with TestClient(create_app(client.app.state.settings)) as mixed:
        assert mixed.get("/api/topology", params={"incident_id": "INC-0043"}).json() == {
            "devices": [],
            "links": [],
        }
        assert mixed.get("/api/incidents/INC-0043/report").status_code == 200


def test_the_lab_design_draws_every_device_on_three_planes(client):
    design = client.get("/api/topology/architecture").json()
    ids = {d["id"] for d in design["devices"]}
    assert {"UPSTREAM", "CP-MGMT-01", "SW-MGMT", "MGMT-CORE", "dellesx02", "PDU-04"} <= ids
    assert {"CP-01", "SW-01", "NA-01", "SRV-01"} <= ids
    assert {x["plane"] for x in design["links"]} == {"data", "san", "management"}
    managed = {x["target"] for x in design["links"] if x["source"] == "SW-MGMT"}
    assert len(managed) == 11
    assert all({x["source"], x["target"]} <= ids for x in design["links"])
