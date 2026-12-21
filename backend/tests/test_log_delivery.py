import asyncio
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert

from app.contracts.incidents import Alert
from app.main import create_app
from app.modules.incidents.log_delivery import deliver
from app.modules.incidents.polling import poll_alerts
from app.modules.integrations.grafana import read_changes
from app.modules.integrations.models import log_events


def add(api, key, category, at, run="lab", **details):
    with api.app.state.db.begin() as c:
        c.execute(
            insert(log_events).values(
                id=key,
                timestamp_ns=int(at.timestamp() * 1e9),
                telemetry_run_id=run,
                observed_at=at.isoformat(),
                source="cisco",
                component="SW-01",
                kind="anomaly",
                details={"port": "Eth1/7", "metric": "crc_delta", **details},
                category=category,
                confidence=0.98,
                status="classified" if category else "pending",
                attempts=1,
                due_ms=0,
            )
        )


def drain(api):
    deps = api.app.state.services
    return deliver(deps.log_events, deps.incidents)


def critical(at):
    return Alert(
        fingerprint="storage",
        startsAt=at.isoformat(),
        labels={"severity": "critical", "component": "SRV-01", "alertname": "Slow storage write"},
    )


def test_log_opens_once_and_recovery_is_scoped(cfg):
    at = datetime.now(UTC)
    with TestClient(create_app(cfg)) as api:
        add(api, "one", "network", at, severity="critical")
        add(api, "other", "other", at, severity="critical")
        add(api, "waiting", None, at)
        add(api, "wrong", "recovery", at + timedelta(seconds=1), run="other")
        add(api, "back", "recovery", at + timedelta(seconds=2))
        (run,) = drain(api)
        assert not drain(api)
        case = run.incident_id
        rows = api.get("/api/log-events").json()
        assert {r["id"] for r in rows if r["incident_id"] == case} == {"one", "back"}
        (current,) = api.get(f"/api/incidents/{case}/alerts").json()
        assert current["status"] == "resolved"
        assert api.app.state.services.incidents.get(case).status == "open"
    with TestClient(create_app(cfg)) as api:
        assert not drain(api)
        assert len(api.get("/api/alerts").json()) == 3


def test_early_warning_joins_existing_case_on_later_critical(cfg):
    at = datetime.now(UTC)
    with TestClient(create_app(cfg)) as api:
        repo = api.app.state.services.incidents
        ((run, _),) = repo.receive([critical(at - timedelta(minutes=20))])
        add(api, "warning", "network", at, severity="warning")
        assert not drain(api)
        assert api.get("/api/log-events").json()[0]["incident_id"] is None
        ((again, created),) = repo.receive([critical(at + timedelta(seconds=15))])
        assert again.id == run.id and not created
        assert api.get("/api/log-events").json()[0]["incident_id"] == run.incident_id


def test_late_opening_and_existing_case(cfg):
    at = datetime.now(UTC)
    with TestClient(create_app(cfg)) as api:
        repo = api.app.state.services.incidents
        ((run, _),) = repo.receive([critical(at)])
        add(api, "back", "recovery", at + timedelta(seconds=10))
        assert not drain(api)
        add(api, "opening", "network", at + timedelta(seconds=1))
        assert not drain(api)
        assert all(r["incident_id"] == run.incident_id for r in api.get("/api/log-events").json())
        assert any(a.status == "resolved" for a in repo.alerts(run.incident_id))


@pytest.mark.anyio
async def test_lab_alert_and_log_share_a_case_only_within_one_run(cfg):
    at = datetime.now(UTC)
    with TestClient(create_app(cfg)) as api:
        repo = api.app.state.services.incidents
        add(api, "old", "network", at, run="old", severity="critical")
        (old,) = drain(api)
        add(api, "new", "network", at + timedelta(seconds=1))
        assert not drain(api)
        data = [
            {
                "id": 42,
                "time": int(at.timestamp() * 1000) + 20000,
                "alertUID": "relay-lab-write",
                "alertName": "Slow storage write",
                "tags": [
                    "project:relay",
                    "job:relay-simulations",
                    "component:ciscowin01",
                    "service_path:files-a",
                    "run_id:lab",
                ],
                "text": "Slow storage write {service_path=files-a, severity=critical, site=LAB-DC1}",
                "prevState": "Normal",
                "newState": "Alerting",
            }
        ]
        async with httpx.AsyncClient(
            base_url="http://grafana",
            transport=httpx.MockTransport(lambda _: httpx.Response(200, json=data)),
        ) as client:
            batch = await read_changes(client, 0, data[0]["time"])
        ((new, created),) = repo.receive(batch)
        assert created and new.incident_id != old.incident_id
        assert repo.get(new.incident_id).component == "SRV-01"
        assert repo.get(new.incident_id).service == "files-a"
        rows = api.get("/api/log-events?telemetry_run_id=lab").json()
        assert rows[0]["incident_id"] == new.incident_id
        assert len(repo.alerts(new.incident_id)) == 2


def test_late_recovery_shows_why_it_joined_in_events(cfg):
    at = datetime.now(UTC)
    with TestClient(create_app(cfg)) as api:
        ((run, _),) = api.app.state.services.incidents.receive([critical(at)])
        add(api, "back", "recovery", at + timedelta(seconds=10))
        drain(api)
        add(api, "opening", "network", at + timedelta(seconds=1))
        drain(api)
        rows = api.get("/api/alerts", params={"incident_id": run.incident_id}).json()
        (back,) = [r for r in rows if r["id"] == "back"]
        assert back["status"] == "resolved"
        assert back["confidence"] == 1.0 and back["reason"]


@pytest.mark.anyio
async def test_polling_delivers_classified_events_to_incident_events(cfg):
    """With Grafana and Loki configured, the running server delivers on its own."""
    at = datetime.now(UTC)
    live = cfg.model_copy(
        update={
            "grafana_polling": True,
            "grafana_poll_seconds": 1,
        }
    )

    async def no_changes(client, start, end):
        return []

    with TestClient(create_app(cfg)) as api:
        add(api, "one", "network", at, severity="critical")
        server = {"url": "http://grafana", "loki_uid": "loki"}
        api.put("/api/monitoring/DC-01", json=server).raise_for_status()
        deps = api.app.state.services
        async with poll_alerts(live, api.app.state.db, deps, no_changes):
            for _ in range(50):
                (event,) = api.get("/api/log-events").json()
                if event["incident_id"]:
                    break
                await asyncio.sleep(0.1)
        case = event["incident_id"]
        assert case
        # The Events tab reads these deliveries and then follows the stream.
        (row,) = api.get("/api/alerts", params={"incident_id": case}).json()
        assert row["id"] == "one"
        assert row["status"] == "firing"
        assert row["severity"] == "critical"
        assert row["component"] == "SW-01"
        assert row["labels"]["alertname"]
        assert row["labels"]["port"] == "Eth1/7"
