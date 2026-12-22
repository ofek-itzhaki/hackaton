from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.contracts.incidents import Alert, Event
from app.core.database import database
from app.main import create_app
from app.modules.incidents import models, router, service
from app.modules.topology import service as topology

# One start time for every send, and newer than the incidents the server opens at start.
STARTS = datetime.now(UTC).isoformat()


def alert(status, starts=STARTS):
    labels = {"incident_id": "INC-0045"}
    return {"fingerprint": "srv", "startsAt": starts, "labels": labels, "status": status}


def test_read_deliveries_by_receipt_time_and_assignment(cfg) -> None:
    old = "2020-01-01T10:00:00Z"
    warning = {
        "fingerprint": "low",
        "startsAt": old,
        "labels": {"component": "SW-01", "severity": "warning"},
    }
    critical = {
        "fingerprint": "high",
        "startsAt": old,
        "labels": {"component": "SRV-01", "severity": "critical"},
    }
    unknown = {
        "fingerprint": "other",
        "startsAt": old,
        "labels": {"component": "edge", "severity": "info"},
    }
    with TestClient(create_app(cfg)) as client:
        hook = "/api/webhooks/grafana"
        url = "/api/alerts"
        assert client.post(hook, json={"alerts": [warning, unknown]}).json() == []
        pending = client.get(url, params={"unassigned": True}).json()
        assert {r["fingerprint"] for r in pending} == {"low", "other"}
        start = pending[0]["received_at"]
        (run,) = client.post(hook, json={"alerts": [critical]}).json()
        batch = {"alerts": [{**critical, "status": "resolved"}]}
        for _ in range(2):
            assert client.post(hook, json=batch).json() == []
        rows = client.get(url, params={"since": start}).json()
        assert len(rows) == 4
        assert rows[0]["starts_at"] == old
        assert [r["status"] for r in rows if r["fingerprint"] == "high"] == ["firing", "resolved"]
        assert (
            next(r for r in rows if r["fingerprint"] == "low")["incident_id"] == run["incident_id"]
        )
        assert [r["fingerprint"] for r in client.get(url, params={"unassigned": True}).json()] == [
            "other"
        ]
        assert (
            client.get(url, params={"since": start, "until": rows[2]["received_at"]}).json()
            == rows[:2]
        )
        assert (
            client.get(url, params={"since": start, "limit": 1, "after": rows[0]["id"]}).json()
            == rows[1:2]
        )
        assert client.get(url, params={"since": start, "until": start}).status_code == 422
        assert client.get(url, params={"since": "2026-01-01T00:00:00"}).status_code == 422
        assert client.get(url, params={"after": "unknown"}).status_code == 422


@pytest.mark.demo
def test_server_alert_opens_a_new_incident(cfg):
    started = datetime.now(UTC).isoformat()
    labels = {
        "component": "SRV-01",
        "svc": "files-a",
        "alertname": "Slow storage write",
        "severity": "critical",
    }
    payload = {"alerts": [{"fingerprint": "srv", "startsAt": started, "labels": labels}]}
    with TestClient(create_app(cfg)) as client:
        url = "/api/webhooks/grafana"
        response = client.post(url, json=payload)
        assert response.status_code == 202
        (run,) = response.json()
        assert run["incident_id"] == "INC-0046"
        dc = client.get("/api/datacenters").json()[0]
        assert dc["open_incidents"] == 2
        case = dc["alert"]
        assert case["id"] == run["incident_id"]
        assert case["component"] == "SRV-01" and case["service"] == "files-a"
        assert case["path"] == "a" and case["scenario"] == "unknown"
        assert case["opened_at"] == started and case["severity"] == "critical"
        assert case["latest_run"]["status"] == "completed"
        assert client.post(url, json=payload).json()[0]["id"] == run["id"]
        assert len(client.get("/api/incidents").json()) == 4


@pytest.mark.demo
def test_network_alerts_share_one_run_and_recover_independently(cfg):
    crc = {
        "fingerprint": "crc",
        "startsAt": "2026-12-20T10:00:00Z",
        "labels": {"component": "SW-01", "severity": "warning", "alertname": "Rising CRC"},
    }
    write = {
        "fingerprint": "write",
        "startsAt": "2026-12-20T10:00:15Z",
        "labels": {"component": "SRV-01", "severity": "critical", "svc": "files-a"},
    }
    with TestClient(create_app(cfg)) as client:

        def send(items):
            response = client.post("/api/webhooks/grafana", json={"alerts": items})
            assert response.status_code == 202
            return response.json()

        assert send([crc]) == []
        with ThreadPoolExecutor(2) as pool:
            first, retry = pool.map(send, [[crc, write], [crc, write]])
        (run,) = first
        assert retry[0]["id"] == run["id"]
        base = "/api/incidents/" + run["incident_id"]
        assert len(client.get("/api/incidents").json()) == 4
        case = client.get(base).json()
        assert case["severity"] == "critical" and case["alert_count"] == 2
        assert send([{**crc, "status": "resolved"}]) == []
        assert send([crc])[0]["id"] == run["id"]
        rows = client.get(base + "/alerts").json()
        assert [(r["fingerprint"], r["status"]) for r in rows] == [
            ("crc", "resolved"),
            ("write", "firing"),
        ]
        assert client.get(base).json()["status"] == "open"
        assert len(client.get(base + "/runs").json()) == 1
        client.app.state.services.incidents.resolve(case["id"])
        assert send([write])[0]["id"] == run["id"]
        new = send([{**write, "startsAt": "2026-12-20T11:00:00Z"}])
        assert new[0]["incident_id"] != case["id"]


def test_stream_every_delivery_that_joins_an_incident(cfg, monkeypatch):
    monkeypatch.setattr(router, "ALERT_STREAM_S", 0)

    def item(fingerprint, component, severity):
        labels = {"component": component, "severity": severity, "alertname": fingerprint}
        return {"fingerprint": fingerprint, "startsAt": "2026-12-20T10:00:00Z", "labels": labels}

    with TestClient(create_app(cfg)) as client:
        hook = "/api/webhooks/grafana"
        (run,) = client.post(hook, json={"alerts": [item("write", "SRV-01", "critical")]}).json()
        other = item("elsewhere", "edge", "info")
        client.post(hook, json={"alerts": [item("crc", "SW-01", "warning"), other]})
        incident = run["incident_id"]
        params = {"incident_id": incident}
        rows = client.get("/api/alerts", params=params).json()
        assert [r["fingerprint"] for r in rows] == ["write", "crc"]
        assert {r["incident_id"] for r in rows} == {incident}

        stream = "/api/incidents/" + incident + "/alerts/stream"
        body = client.get(stream).text
        assert [line for line in body.splitlines() if line.startswith("id: ")] == [
            "id: " + r["id"] for r in rows
        ]
        resumed = client.get(stream, headers={"Last-Event-ID": rows[0]["id"]}).text
        assert "id: " + rows[0]["id"] not in resumed and "id: " + rows[1]["id"] in resumed
        assert "data: " not in client.get(stream, params={"after": rows[1]["id"]}).text
        assert client.get(stream, params={"after": "unknown"}).status_code == 422
        assert client.get("/api/incidents/missing/alerts/stream").status_code == 404
        assert client.get("/api/alerts", params={"incident_id": "missing"}).status_code == 404


@pytest.mark.demo
def test_parallel_deliveries_on_same_path_keep_highest_severity(cfg):
    def payload(component, severity):
        return {
            "fingerprint": component,
            "startsAt": datetime.now(UTC).isoformat(),
            "labels": {"component": component, "severity": severity},
        }

    with TestClient(create_app(cfg)) as client:
        url = "/api/webhooks/grafana"

        def send(item):
            response = client.post(url, json={"alerts": [item]})
            assert response.status_code == 202
            return response.json()[0]

        items = [payload("SW-02", "critical"), payload("SRV-02", "critical")]
        with ThreadPoolExecutor(2) as pool:
            first, second = pool.map(send, items)
        assert first["id"] == second["id"] == send(payload("NA-02", "warning"))["id"]
        base = "/api/incidents/" + first["incident_id"]
        case = client.get(base).json()
        assert case["severity"] == "critical" and case["alert_count"] == 3
        assert len(client.get(base + "/runs").json()) == 1
        missing = {**alert("firing"), "labels": {"incident_id": "missing"}}
        batch = [payload("SW-01", "warning"), missing]
        assert client.post(url, json={"alerts": batch}).status_code == 404
        assert len(client.get("/api/incidents").json()) == 4
        assert client.get("/api/incidents/missing/alerts").status_code == 404


def test_custom_topology_assigns_by_site_and_path_without_vendor_conventions(cfg):
    directory = topology.TopologyService(
        [
            topology.Component(id=name, vendor="Lab", datacenter_id=site, path="b")
            for name, site in [("edge", "DC-02"), ("sensor", "DC-02"), ("other", "DC-03")]
        ]
    )
    db = database(cfg)
    try:
        models.metadata.create_all(db)
        repo = service.build(settings=cfg, db=db, topology=directory)
        batch = [
            Alert(
                fingerprint=name,
                startsAt=datetime.now(UTC).isoformat(),
                labels={"component": name, "severity": "critical", "path": "a"},
            )
            for name in ("edge", "sensor", "other", "SW-01")
        ]
        results = repo.receive(batch)
        assert len(results) == 2
        assert {
            (case.datacenter_id, case.path, case.alert_count)
            for run, _ in results
            if (case := repo.get(run.incident_id))
        } == {("DC-02", "b", 2), ("DC-03", "b", 1)}
    finally:
        db.dispose()


def test_component_paths_and_unrecognized_alert(cfg):
    with TestClient(create_app(cfg)) as client:
        items = [
            {
                "fingerprint": component,
                "startsAt": datetime.now(UTC).isoformat(),
                "labels": {"component": component, "severity": "critical"},
            }
            for component in ("SW-02", "CP-02", "UNKNOWN-01")
        ]
        response = client.post("/api/webhooks/grafana", json={"alerts": items})
        assert response.status_code == 202
        assert len(response.json()) == 2
        cases = client.get("/api/incidents").json()
        assert {c["component"]: c["path"] for c in cases if c["component"]} == {
            "SW-02": "b",
            "CP-02": "shared",
        }
        with client.app.state.db.connect() as conn:
            rows = conn.execute(select(models.alerts.c.fingerprint, models.alerts.c.incident_id))
            assert dict(rows.all())["UNKNOWN-01"] is None


@pytest.mark.demo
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


@pytest.mark.demo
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


@pytest.mark.demo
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
