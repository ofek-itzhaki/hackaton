"""The read tools of alerts, documents, the map, the stored samples and the current report."""

from datetime import UTC, datetime, timedelta, timezone

import pytest
from fakes import call_tool as call
from fakes import tool_context as context_of
from fastapi.testclient import TestClient
from sqlalchemy import update

from app.contracts.topology import Location
from app.core.errors import InvalidInput, NotFound, Unavailable
from app.main import create_app
from app.modules.incidents.models import incidents

pytestmark = [pytest.mark.anyio, pytest.mark.demo]


def alert(name, component, severity, **labels):
    return {
        "fingerprint": name,
        "startsAt": datetime.now(UTC).isoformat(),
        "labels": {"alertname": name, "component": component, "severity": severity, **labels},
    }


def open_at(client, incident_id, opened_at):
    with client.app.state.services.archive.db.begin() as c:
        c.execute(
            update(incidents).where(incidents.c.id == incident_id).values(opened_at=opened_at)
        )


class ElsewhereMap:
    """A map that places one component in another datacenter."""

    def __init__(self, component):
        self.component = component

    def locate(self, component):
        return Location("DC-02", "a") if component == self.component else None


async def test_alerts_of_the_incident_and_milder_ones_that_opened_nothing(cfg):
    with TestClient(create_app(cfg)) as client:
        sent = client.post(
            "/api/webhooks/grafana",
            json={
                "alerts": [
                    alert("Slow storage write", "SRV-01", "critical", incident_id="INC-0043"),
                    alert("Fan speed", "edge", "info"),
                    alert("Standby gateway down", "CP-02", "critical", incident_id="INC-0044"),
                ]
            },
        )
        assert sent.status_code == 202
        context = await context_of(client, "INC-0043")

        joined = await call(context, "list_incident_alerts")
        assert [(a.name, a.component, a.severity, a.status) for a in joined.alerts] == [
            ("Slow storage write", "SRV-01", "critical", "firing")
        ]
        recent = await call(context, "list_recent_alerts", minutes=60)
        assert [a.name for a in recent.alerts] == ["Fan speed"]
        assert "not a conclusion" in recent.note

        # An hour and a half later, the alert is outside the last hour and inside the last two.
        open_at(client, "INC-0043", (datetime.now(UTC) + timedelta(minutes=90)).isoformat())
        later = await context_of(client, "INC-0043")
        assert (await call(later, "list_recent_alerts", minutes=60)).alerts == []
        assert len((await call(later, "list_recent_alerts", minutes=120)).alerts) == 1

        # A component that the map places in another datacenter stays out.
        context.topology = ElsewhereMap("edge")
        assert (await call(context, "list_recent_alerts")).alerts == []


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
        assert origins["SW-MGMT"] == "lab design" and origins["SW-02"] == "lab design"

        pdu = await call(context, "read_device", component="PDU-01")
        assert pdu.status == "unknown" and pdu.measured is False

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
        sent = client.post(
            "/api/webhooks/grafana",
            json={"alerts": [alert("Cisco rising CRC errors", "edge", "warning")]},
        )
        assert sent.status_code == 202
        # Opened 20 minutes from now, written with Grafana's own offset. Alerts are received in UTC.
        opened = datetime.now(timezone(timedelta(hours=2))) + timedelta(minutes=20)
        open_at(client, "INC-0043", opened.isoformat())
        context = await context_of(client, "INC-0043")
        recent = await call(context, "list_recent_alerts", minutes=30)
        assert [a.component for a in recent.alerts] == ["edge"]


async def test_a_device_as_the_map_shows_it_and_one_that_was_not_measured(cfg):
    with TestClient(create_app(cfg)) as client:
        context = await context_of(client, "INC-0043")
        shown = client.get("/api/devices/SW-01", params={"incident_id": "INC-0043"}).json()

        device = await call(context, "read_device", component="SW-01")
        assert device.measured and device.vendor == "Cisco Nexus" and device.path == "a"
        assert (device.status, device.facts) == (shown["status"], shown["facts"])

        context.snapshot = context.snapshot.model_copy(update={"missing": ["SW-01"]})
        unknown = await call(context, "read_device", component="SW-01")
        assert (unknown.measured, unknown.status, unknown.facts) == (False, "unknown", {})
        with pytest.raises(NotFound):
            await call(context, "read_device", component="SW-99")
        context.topology = None
        with pytest.raises(Unavailable):
            await call(context, "read_device", component="SW-01")


async def test_measured_changes_as_the_log_panel_lists_them(cfg):
    with TestClient(create_app(cfg)) as client:
        context = await context_of(client, "INC-0043")
        shown = [e for e in client.get("/api/logs").json() if e["incident_id"] == "INC-0043"]
        shown.sort(key=lambda e: e["observed_at"])

        every = await call(context, "list_measured_changes", limit=50)
        assert every.changes and not every.cut and every.missing == context.snapshot.missing
        assert sorted(c.message for c in every.changes) == sorted(e["message"] for e in shown)
        assert "scenario" not in every.model_dump_json()

        errors = await call(context, "list_measured_changes", component="SW-01", level="error")
        assert errors.changes and {(c.device, c.level) for c in errors.changes} == {
            ("SW-01", "error")
        }
        assert (await call(context, "list_measured_changes", limit=1)).cut
        assert (await call(context, "list_measured_changes", component="SW-99")).changes == []

        context.snapshot = context.snapshot.model_copy(update={"samples": []})
        with pytest.raises(Unavailable):
            await call(context, "list_measured_changes")


async def test_sources_say_which_devices_were_not_measured(cfg):
    with TestClient(create_app(cfg)) as client:
        context = await context_of(client, "INC-0043")
        shown = client.get("/api/integrations").json()

        listed = await call(context, "list_measurement_sources")
        assert [(s.name, s.mode, s.devices) for s in listed.sources] == [
            (s["name"], s["mode"], s["devices"]) for s in shown
        ]
        device = shown[0]["devices"][0]
        context.snapshot = context.snapshot.model_copy(update={"missing": [device]})
        one = await call(context, "list_measurement_sources", vendor=shown[0]["name"])
        assert [s.not_measured for s in one.sources] == [[device]] and one.missing == [device]
        assert (await call(context, "list_measurement_sources", vendor="Nobody")).sources == []
