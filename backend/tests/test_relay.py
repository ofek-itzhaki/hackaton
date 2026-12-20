import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    for k in ("AGENT", "INCIDENTS", "INTEGRATIONS", "KNOWLEDGE", "TOPOLOGY"):
        monkeypatch.setenv(k + "_MODE", "mock")
    cfg = Settings(
        _env_file=None, database_url="sqlite:///" + str(tmp_path / "test.db"), mock_step_seconds=0
    )
    with TestClient(create_app(cfg)) as api:
        yield api


def test_schema(client):
    path = Path(__file__).parents[2] / "docs/openapi.json"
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
    assert snapshot["run_id"] == client.get(root).json()["run_id"]
    topo = client.get("/api/topology", params={"incident_id": case}).json()
    assert len(topo["devices"]) == 8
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
    assert len(events) == 12 and events[-1]["type"] == "investigation.completed"
    s = client.get(base + "/stream?after=3", headers={"Last-Event-ID": "9"})
    assert [
        json.loads(line[6:]) for line in s.text.splitlines() if line.startswith("data: ")
    ] == events[9:]
    assert client.get(base + "/stream?after=12").text == ""
    assert client.post(url, json={"alerts": [{**a, "status": "resolved"}]}).json() == []


def test_missing_and_failure(client, monkeypatch):
    assert client.get("/api/incidents/missing/report").status_code == 404

    def fail(_case):
        raise RuntimeError("private details")

    monkeypatch.setattr(client.app.state.services.integrations, "snapshot", fail)
    run = client.post("/api/investigations", json={"incident_id": "INC-0044"}).json()
    events = client.get("/api/investigations/" + run["id"] + "/events").json()
    assert events[-1]["type"] == "investigation.failed"
    assert "private details" not in str(events)


def test_one_provider_can_be_replaced(client, monkeypatch):
    from app.modules.topology import service

    cfg = client.app.state.settings.model_copy(update={"topology_mode": "real"})

    class Fake:
        def build(self, snapshot):
            from app.contracts.topology import Topology

            return Topology(devices=[], links=[])

    monkeypatch.setattr(service, "build", lambda *, settings: Fake())
    with TestClient(create_app(cfg)) as mixed:
        assert mixed.get("/api/topology").json() == {"devices": [], "links": []}
        assert mixed.get("/api/health").json()["topology_mode"] == "real"
        assert mixed.get("/api/health").json()["agent_mode"] == "mock"
        assert mixed.get("/api/incidents/INC-0043/report").status_code == 200
