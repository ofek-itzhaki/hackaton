import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import Settings
from app.core.llm import Choice
from app.main import create_app

URL = "/api/webhooks/grafana"
START = datetime(2026, 12, 21, 12, tzinfo=UTC)


def seed(name: str, component: str, seconds: int = 0, severity: str = "critical") -> dict:
    return {
        "fingerprint": name,
        "startsAt": (START + timedelta(seconds=seconds)).isoformat(),
        "labels": {"component": component, "severity": severity, "alertname": name},
    }


def send(client: TestClient, *events: dict) -> list[dict]:
    response = client.post(URL, json={"alerts": events})
    assert response.status_code == 202
    return response.json()


@pytest.mark.demo
def test_seeded_faults(cfg: Settings) -> None:
    with TestClient(create_app(cfg)) as client:
        warning = seed("CRC", "SW-01", -15, "warning")
        write = seed("Slow write", "SRV-01")
        write["labels"]["svc"] = "files-a"
        assert not send(client, warning, seed("unknown", "XYZ-01"))
        (run,) = send(client, write, seed("port", "SW-01", 5))
        assert run["incident_id"] != "INC-0043"
        root = "/api/incidents/" + run["incident_id"]
        case = client.get(root).json()
        assert (case["component"], case["path"], case["service"]) == ("SRV-01", "a", "files-a")
        assert case["latest_run"]["status"] == "completed"
        rows = client.get(root + "/alerts").json()
        assert [a["fingerprint"] for a in rows] == ["CRC", "Slow write", "port"]
        assert rows[0]["confidence"] and rows[0]["reason"]
        assert rows[1]["confidence"] is None
        assert len(client.get(root + "/runs").json()) == 1
        assert send(client, seed("CPU", "SRV-02", 10))[0]["incident_id"] != case["id"]
        assert not send(client, {**write, "status": "resolved"})
        assert client.get(root).json()["status"] == "open"


def test_concurrent_repeat(cfg: Settings) -> None:
    with TestClient(create_app(cfg)) as client, ThreadPoolExecutor(2) as pool:
        event = seed("CPU", "SRV-01")
        list(pool.map(lambda _: send(client, event), range(2)))
        cases = [c for c in client.get("/api/incidents").json() if c["component"]]
        assert len(cases) == 1
        root = "/api/incidents/" + cases[0]["id"]
        assert (
            len(client.get(root + "/alerts").json()) == len(client.get(root + "/runs").json()) == 1
        )


@pytest.mark.parametrize(
    ("first_labels", "second_labels"),
    [
        ({"svc": "build"}, {"svc": "media"}),
        ({"port": "eth1"}, {"port": "eth2"}),
        (
            {"svc": "files", "alertname": "CPU saturation"},
            {"svc": "files", "alertname": "Disk disconnected"},
        ),
        ({"alertname": "Memory exhausted"}, {"alertname": "Network packet loss"}),
    ],
)
def test_distinct_faults_on_one_device(
    cfg: Settings, first_labels: dict, second_labels: dict
) -> None:
    with TestClient(create_app(cfg)) as client:
        a, b = seed("one", "SRV-01"), seed("two", "SRV-01", 2)
        a["labels"].update(first_labels)
        b["labels"].update(second_labels)
        first, second = send(client, a, b)
        assert first["incident_id"] != second["incident_id"]
        send(
            client,
            {**a, "fingerprint": "repeat", "startsAt": (START + timedelta(seconds=5)).isoformat()},
        )
        repo = client.app.state.services.incidents
        assert len(repo.alerts(first["incident_id"])) == 2
        assert len(repo.alerts(second["incident_id"])) == 1


@pytest.mark.parametrize(
    ("first_labels", "second_labels"),
    [
        (
            {"alertname": "Loki · storage · relay.disk.state", "category": "storage"},
            {"alertname": "Hardware component down", "part": "disk"},
        ),
        (
            {"alertname": "NetApp interface group member down", "port": "e2a"},
            {"alertname": "Port down", "port": "e2a"},
        ),
        (
            {"alertname": "Controller degraded", "telemetry_run_id": "run-1"},
            {"alertname": "Hardware component down", "telemetry_run_id": "run-1"},
        ),
    ],
)
def test_one_fault_reported_twice_on_one_device(
    cfg: Settings, first_labels: dict, second_labels: dict
) -> None:
    with TestClient(create_app(cfg)) as client:
        a, b = seed("log", "SRV-01"), seed("metric", "SRV-01", 8)
        a["labels"].update(first_labels)
        b["labels"].update(second_labels)
        (run,) = send(client, a, b)
        assert len(client.app.state.services.incidents.alerts(run["incident_id"])) == 2


def test_linked_service_does_not_need_jev(cfg: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg.jev_api_key = SecretStr("fixture")
    with TestClient(create_app(cfg)) as client:

        def unexpected(*args: object) -> None:
            pytest.fail("Strong structural evidence should be sufficient")

        monkeypatch.setattr(client.app.state.services.llm, "classify", unexpected)
        a, b, c = seed("route", "CP-01"), seed("link", "SW-02", 2), seed("timeout", "SRV-02", 3)
        for e in (a, b, c):
            e["labels"]["svc"] = "checkout"
        (run,) = send(client, a, b, c)
        assert len(client.app.state.services.incidents.alerts(run["incident_id"])) == 3


@pytest.mark.parametrize(
    ("delay", "choice", "confidence", "joins"),
    [
        (300, "first", 0.8, True),
        (1200, "first", 0.8, False),
        (1200, "first", 0.95, True),
        (3601, "first", 1.0, False),
        (1, "new", 0.99, False),
        (1, "invalid", 0.99, False),
    ],
)
def test_jev_decision(
    cfg: Settings,
    monkeypatch: pytest.MonkeyPatch,
    delay: int,
    choice: str,
    confidence: float,
    joins: bool,
) -> None:
    cfg.jev_api_key = SecretStr("fixture")
    calls = []

    def respond(
        self: httpx.HTTPTransport, request: httpx.Request, **kwargs: object
    ) -> httpx.Response:
        assert str(request.url) == "https://api.typesafe.ai/v1/systemone"
        assert request.headers["authorization"] == "Bearer fixture"
        payload = json.loads(request.content)
        calls.append(payload)
        assert payload["model"] == "jev-latest"
        assert "scenario" not in str(payload) and "private-label" not in str(payload)
        assert set(payload["questions"]["match"]["criteria"]) == {first, "new"}
        assert len(payload["state"]["incidents"][first]["alerts"]) == 2
        answer = {
            "type": "choice",
            "choice": first if choice == "first" else choice,
            "confidence": confidence,
        }
        return httpx.Response(200, json={"answers": {"match": answer}}, request=request)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", respond)
    with TestClient(create_app(cfg)) as client:
        initial = seed("write", "SRV-01")
        initial["labels"]["private-label"] = "omit"
        first = send(client, initial, seed("wait", "SRV-01"))[0]["incident_id"]
        incoming = seed("down", "SW-02", delay)
        (run,) = send(client, incoming)
        assert (run["incident_id"] == first) is joins
        assert len(calls) == int(delay <= cfg.match_far_s)
        if joins:
            rows = client.get(f"/api/incidents/{first}/alerts").json()
            assert rows[-1]["confidence"] == confidence
            assert "Jev" in rows[-1]["reason"]


def test_storm_uses_no_model(cfg: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg.jev_api_key = SecretStr("fixture")
    with TestClient(create_app(cfg)) as client:

        def unexpected(*args: object) -> None:
            pytest.fail("Repeated component reached classifier")

        monkeypatch.setattr(client.app.state.services.llm, "classify", unexpected)
        for start in range(0, 100, 25):
            send(client, *(seed(str(i), "SW-01", i) for i in range(start, start + 25)))
        (case,) = [c for c in client.get("/api/incidents").json() if c["component"]]
        root = "/api/incidents/" + case["id"]
        assert len(client.get(root + "/alerts").json()) == 100
        assert len(client.get(root + "/runs").json()) == 1


def test_jev_can_select_an_older_incident(cfg: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    with TestClient(create_app(cfg)) as client:
        first = send(client, seed("latency", "SRV-01"))[0]["incident_id"]
        second = send(client, seed("overload", "SRV-02", 2))[0]["incident_id"]
        cfg.jev_api_key = SecretStr("fixture")

        def choose(state: dict, instructions: str, criteria: dict) -> Choice:
            assert set(state["incidents"]) == {first, second}
            return Choice(type="choice", choice=first, confidence=0.98)

        repo = client.app.state.services.incidents
        monkeypatch.setattr(client.app.state.services.llm, "classify", choose)
        event = seed("storage", "NA-02", 3)
        (run,) = send(client, event)
        assert run["incident_id"] == first
        assert len(repo.alerts(first)) == 2
        assert len(repo.alerts(second)) == 1
        assert len(repo.take(first, run["id"])) == 2
        assert not repo.take(first, run["id"])


def test_live_starts_without_demo_incidents(cfg: Settings) -> None:
    cfg.measurements = "live"
    with TestClient(create_app(cfg)) as client:
        assert client.get("/api/incidents").json() == []


def test_unavailable_classifier_uses_topology(
    cfg: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg.jev_api_key = SecretStr("fixture")

    def timeout(*args: object, **kwargs: object) -> None:
        raise httpx.ReadTimeout("unreachable")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", timeout)
    with TestClient(create_app(cfg)) as client:
        (run,) = send(client, seed("write", "SRV-01"), seed("port", "SW-01", 15))
        rows = client.get(f"/api/incidents/{run['incident_id']}/alerts").json()
        assert len(rows) == 2
        assert "classifier unavailable" in rows[1]["reason"]
