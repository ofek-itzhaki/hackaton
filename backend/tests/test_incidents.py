import pytest
from fastapi.testclient import TestClient

from app.contracts.incidents import Event
from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    for k in ("AGENT", "INCIDENTS", "INTEGRATIONS", "KNOWLEDGE", "TOPOLOGY"):
        monkeypatch.setenv(k + "_MODE", "mock")
    url = "sqlite:///" + str(tmp_path / "test.db")
    return Settings(_env_file=None, database_url=url, mock_step_seconds=0)


def alert(status, starts="2026-12-21T09:00:00Z"):
    labels = {"incident_id": "INC-0045"}
    return {"fingerprint": "srv", "startsAt": starts, "labels": labels, "status": status}


def test_datacenter_alert_follows_the_webhook(cfg):
    with TestClient(create_app(cfg)) as client:

        def dc(id="DC-01"):
            return next(d for d in client.get("/api/datacenters").json() if d["id"] == id)

        def send(*alerts):
            r = client.post("/api/webhooks/grafana", json={"alerts": list(alerts)})
            assert r.status_code == 202

        assert dc()["open_incidents"] == 1 and dc()["alert"]["id"] == "INC-0043"
        assert dc("DC-03")["alert"] is None
        send(alert("firing"))
        assert dc()["open_incidents"] == 2
        assert dc()["alert"]["id"] == "INC-0045"
        assert dc()["alert"]["latest_run"]["status"] == "completed"
        send(alert("resolved"))
        assert dc()["open_incidents"] == 1
        send(alert("firing"))  # The same alert again
        assert dc()["open_incidents"] == 1
        rows = client.get("/api/incidents", params={"datacenter_id": "DC-01"}).json()
        assert [r["id"] for r in rows] == ["INC-0045", "INC-0043"]


def test_events_carry_the_thinking(cfg):
    with TestClient(create_app(cfg)) as client:
        run = client.post("/api/investigations", json={"incident_id": "INC-0043"}).json()
        events = client.get(f"/api/investigations/{run['id']}/events").json()
        assert [e["seq"] for e in events] == list(range(1, 18))
        assert [e["type"] for e in events if e["step"] == 2] == [
            "agent.thinking",
            "tool.started",
            "tool.completed",
        ]
        assert "180 CRC" in next(
            e["detail"] for e in events if e["step"] == 2 and e["type"] == "tool.completed"
        )


def test_restart_closes_interrupted_runs(cfg):
    app = create_app(cfg)
    with TestClient(app) as client:
        repo = client.app.state.services.incidents
        run, _ = repo.start(repo.get("INC-0043"))
        repo.record(run.id, Event(seq=1, type="investigation.started", label="Review started"))
    with TestClient(create_app(cfg)) as client:
        latest = client.get("/api/incidents/INC-0043").json()["latest_run"]
        assert latest["id"] == run.id and latest["status"] == "failed"
        events = client.get(f"/api/investigations/{run.id}/events").json()
        assert [e["type"] for e in events] == ["investigation.started", "investigation.failed"]
