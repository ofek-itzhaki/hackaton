"""The read tools of alerts, documents, the map, the stored samples and the current report."""

from datetime import datetime, timedelta

import pytest
from fakes import call_tool as call
from fakes import tool_context as context_of
from fastapi.testclient import TestClient
from sqlalchemy import update

from app.contracts.incidents import StoredAlert
from app.core.errors import InvalidInput, NotFound, Unavailable
from app.main import create_app
from app.modules.incidents.models import incidents

pytestmark = pytest.mark.anyio


class AlertLog:
    """Only the reads the tools use, over a fixed list."""

    def __init__(self, alerts: list[StoredAlert]):
        self.alerts = alerts

    def of_incident(self, incident_id):
        return [a for a in self.alerts if a.incident_id == incident_id]

    def recent(self, since):
        return [a for a in self.alerts if a.received_at >= since]


def alert(name, component, severity, received_at, incident_id=None):
    return StoredAlert(
        id=f"{name}-{component}",
        fingerprint=name,
        status="firing",
        starts_at=received_at,
        received_at=received_at,
        labels={"alertname": name, "component": component, "severity": severity},
        severity=severity,
        component=component,
        incident_id=incident_id,
    )


async def test_alerts_of_the_incident_and_milder_ones_that_opened_nothing(cfg):
    with TestClient(create_app(cfg)) as client:
        opened = datetime.fromisoformat(
            client.app.state.services.incidents.get("INC-0043").opened_at
        )

        def at(minutes):
            return (opened + timedelta(minutes=minutes)).isoformat()

        log = AlertLog(
            [
                alert("Slow storage write", "SRV-01", "critical", at(0), "INC-0043"),
                alert("Cisco rising CRC errors", "SW-01", "warning", at(-10)),
                alert("Old warning", "SW-02", "warning", at(-180)),
                alert("Standby gateway down", "CP-02", "critical", at(-5), "INC-0044"),
            ]
        )
        context = await context_of(client, "INC-0043", alerts=log)

        joined = await call(context, "list_incident_alerts")
        assert [(a.component, a.confidence) for a in joined.alerts] == [("SRV-01", None)]
        recent = await call(context, "list_recent_alerts", minutes=60)
        assert [a.name for a in recent.alerts] == ["Cisco rising CRC errors"]
        assert "not a conclusion" in recent.note

        without = await context_of(client, "INC-0043")
        with pytest.raises(Unavailable):
            await call(without, "list_recent_alerts")


async def test_finds_and_cites_a_runbook_section_of_this_incident_only(cfg):
    with TestClient(create_app(cfg)) as client:
        uploaded = client.post(
            "/api/knowledge/documents",
            data={"scope": "INC-0044"},
            files={"file": ("other.md", b"# Other\n\nzebrafish procedure")},
        )
        assert uploaded.status_code == 201
        other = uploaded.json()
        context = await context_of(client, "INC-0043")

        found = await call(context, "search_documents", query="יתירות")
        assert found.passages[0].document_id == "runbook"
        section = await call(
            context, "read_document_section", document_id="runbook", heading="בידוד הבעיה"
        )
        assert section.text.startswith("## 2. בידוד הבעיה") and "## 3." not in section.text
        assert "LIF" in section.text and not section.cut

        assert (await call(context, "search_documents", query="zebrafish")).passages == []
        with pytest.raises(NotFound):
            await call(context, "read_document_section", document_id=other["id"], heading="Other")
        with pytest.raises(NotFound):
            await call(context, "read_document_section", document_id="runbook", heading="nothing")


async def test_neighbors_and_the_path_of_a_service(cfg):
    with TestClient(create_app(cfg)) as client:
        context = await context_of(client, "INC-0043")

        near = await call(context, "neighbors_of_component", component="SW-01")
        origins = {n.component: n.origin for n in near.neighbors}
        assert origins["CP-01"] == "mapping" and origins["SRV-01"] == "service mapping"

        path = await call(context, "path_of_service", service="files-a")
        assert path.criticality == "critical" and path.probe == "probe-a"
        assert [(h.gateway, h.switch) for h in path.hops] == [
            ("CP-01", "SW-01"),
            ("CP-02", "SW-01"),
        ]

        with pytest.raises(NotFound):
            await call(context, "neighbors_of_component", component="SW-99")
        with pytest.raises(NotFound):
            await call(context, "path_of_service", service="mail")


async def test_samples_around_the_fault_keep_what_was_not_measured(cfg):
    with TestClient(create_app(cfg)) as client:
        context = await context_of(client, "INC-0043")
        stored = context.snapshot

        around = await call(context, "read_samples")
        assert around.marks == stored.marks and around.missing == stored.missing
        assert around.samples and len(around.samples) <= 12
        first = stored.samples[0]
        one = await call(context, "read_samples", from_s=first.t_s, to_s=first.t_s)
        # None stays None: a value that was not measured is not zero.
        assert one.samples == [first.model_dump()]

        with pytest.raises(InvalidInput):
            await call(context, "read_samples", from_s=100, to_s=50)
        context.snapshot = stored.model_copy(update={"samples": []})
        with pytest.raises(Unavailable):
            await call(context, "read_samples")


async def test_the_current_report_of_this_incident_without_its_scenario(cfg):
    with TestClient(create_app(cfg)) as client:
        context = await context_of(client, "INC-0043")
        with pytest.raises(NotFound):
            await call(context, "read_current_report")

        run = client.post("/api/investigations", json={"incident_id": "INC-0043"}).json()
        stored = client.get("/api/incidents/INC-0043/report").json()
        current = await call(context, "read_current_report")
    assert current.run_id == run["id"] and current.status == stored["status"]
    assert [f.tool for f in current.findings] == [f["tool"] for f in stored["findings"]]
    assert "scenario" not in current.model_dump_json()


async def test_recent_alerts_are_found_whatever_offset_opened_the_incident(cfg):
    with TestClient(create_app(cfg)) as client:
        deps = client.app.state.services
        with deps.archive.db.begin() as c:
            # 10:00+02:00 is 08:00 UTC. Alerts are received in UTC.
            c.execute(
                update(incidents)
                .where(incidents.c.id == "INC-0043")
                .values(opened_at="2026-12-21T10:00:00+02:00")
            )
        log = AlertLog(
            [alert("Cisco rising CRC errors", "SW-01", "warning", "2026-12-21T07:50:00+00:00")]
        )
        context = await context_of(client, "INC-0043", alerts=log)
        recent = await call(context, "list_recent_alerts", minutes=30)
        assert [a.component for a in recent.alerts] == ["SW-01"]
