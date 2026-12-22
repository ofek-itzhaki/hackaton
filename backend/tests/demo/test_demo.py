"""The demo is one setting. Without it, Relay works only against live systems."""

from datetime import UTC, datetime, timedelta

import pytest
from cryptography.fernet import Fernet
from fakes import scripted_llm
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.contracts.incidents import Alert
from app.contracts.knowledge import Search
from app.core.config import Settings
from app.core.database import database
from app.main import create_app
from app.modules.incidents import models, service
from app.modules.topology import service as topology

EXAMPLES = ["INC-0043", "INC-0044", "INC-0045"]


@pytest.fixture
def live(tmp_path) -> Settings:
    """The settings of a person who did not turn the demo on."""
    return Settings(
        _env_file=None,
        database_url="sqlite:///" + str(tmp_path / "live.db"),
        connection_key=Fernet.generate_key().decode(),
        grafana_polling=False,
    )


def alert(name: str, component: str, seconds: int = 0, **labels: str) -> Alert:
    start = datetime.now(UTC) - timedelta(minutes=1)
    return Alert(
        fingerprint=name,
        startsAt=(start + timedelta(seconds=seconds)).isoformat(),
        labels={"component": component, "severity": "critical", "alertname": name, **labels},
    )


def test_without_the_demo_the_server_is_live_and_empty(live: Settings) -> None:
    assert (live.measurements, live.agent_engine) == ("live", "llm")
    with TestClient(create_app(live)) as client:
        health = client.get("/api/health").json()
        assert (health["measurements"], health["agent_engine"]) == ("live", "llm")
        assert health["demo"] is False
        assert client.get("/api/incidents").json() == []
        assert client.get("/api/incidents/INC-0043").status_code == 404


@pytest.mark.parametrize(
    ("name", "value"), [("measurements", "recorded"), ("agent_engine", "rules")]
)
def test_offline_parts_need_the_demo(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    monkeypatch.setenv(name.upper(), value)
    with pytest.raises(ValidationError, match="DEMO=true"):
        Settings(_env_file=None)
    monkeypatch.setenv("DEMO", "true")
    assert getattr(Settings(_env_file=None), name) == value


def test_without_the_demo_an_alert_cannot_name_its_incident(live: Settings) -> None:
    llm, asked = scripted_llm(live, [])
    db = database(live)
    try:
        models.metadata.create_all(db)
        repo = service.build(settings=live, db=db, topology=topology.build(settings=live), llm=llm)
        ((first, _),) = repo.receive([alert("Slow write", "SRV-01")])
        target = first.incident_id
        # The label names an incident that does not exist. It is ignored, not refused.
        assert not repo.receive([alert("Unknown", "XYZ-01", incident_id="INC-0999")])
        # The label names the open incident, but the alert is about an unrelated fault.
        ((other, _),) = repo.receive([alert("CPU", "SRV-02", 10, incident_id=target)])
        assert other.incident_id != target
        # A resolved alert that names the incident does not resolve it.
        closing = alert("CPU", "SRV-02", 10, incident_id=target).model_copy(
            update={"status": "resolved"}
        )
        repo.receive([closing])
        assert repo.get(target).status == "open"
        assert [a.fingerprint for a in repo.alerts(target)] == ["Slow write"]
        assert not asked
    finally:
        db.dispose()


@pytest.mark.demo
def test_the_example_documents_exist_only_in_the_demo(cfg: Settings, live: Settings) -> None:
    def names(client: TestClient) -> set[str]:
        return {d["name"] for d in client.get("/api/knowledge/documents").json()}

    with TestClient(create_app(cfg)) as client:
        assert names(client) == {"mapping.csv", "runbook.md", "history.json"}
        upload = {"file": ("runbook.md", b"# Fans\n\nReplace the zebra fan.", "text/markdown")}
        client.post("/api/knowledge/documents", files=upload).raise_for_status()
    # The same database without the demo, as after an update of an existing installation.
    same = live.model_copy(update={"database_url": cfg.database_url})
    with TestClient(create_app(same)) as client:
        assert names(client) == {"mapping.csv", "runbook.md"}
        known = client.app.state.services.knowledge
        assert not known.search(Search(query="INC-0042"))
        assert [m.heading for m in known.search(Search(query="zebra"))] == ["Fans"]
    with TestClient(create_app(live)) as client:
        assert names(client) == {"mapping.csv"}


def test_without_the_demo_polling_refuses_every_manual_alert(live: Settings) -> None:
    with TestClient(create_app(live)) as client:
        client.put("/api/monitoring/DC-01", json={"url": "http://grafana"}).raise_for_status()
        client.app.state.settings.grafana_polling = True
        body = {"alerts": [alert("Slow write", "SRV-01", incident_id="INC-0001").model_dump()]}
        response = client.post("/api/webhooks/grafana", json=body)
        assert response.status_code == 409
        assert "demo" not in response.json()["detail"]


@pytest.mark.demo
def test_the_demo_has_its_examples_and_explicit_alerts(cfg: Settings) -> None:
    assert cfg.demo and (cfg.measurements, cfg.agent_engine) == ("recorded", "rules")
    with TestClient(create_app(cfg)) as client:
        assert client.get("/api/health").json()["demo"] is True
        ids = {case["id"] for case in client.get("/api/incidents").json()}
        assert set(EXAMPLES) <= ids
        named = alert("Gateway down", "CP-02", incident_id="INC-0045")
        response = client.post("/api/webhooks/grafana", json={"alerts": [named.model_dump()]})
        assert response.status_code == 202
        (run,) = response.json()
        assert run["incident_id"] == "INC-0045"
        assert client.get("/api/incidents/INC-0045").json()["status"] == "open"
