"""The past-incident tools: list_past_incidents and read_past_incident."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from app.core.errors import InvalidInput, NotFound
from app.main import create_app
from app.modules.agent.tools import ToolContext, registry
from app.modules.incidents.models import incidents

pytestmark = pytest.mark.anyio


async def call(context: ToolContext, name: str, **arguments):
    tool = registry.tools[name]
    return await tool.run(context, tool.input(**arguments))


async def context_of(client, incident_id: str) -> ToolContext:
    deps = client.app.state.services
    case = deps.incidents.get(incident_id)
    snapshot = await deps.integrations.snapshot(case)
    return ToolContext(case, snapshot, deps.knowledge, deps.incidents, deps.archive)


async def test_lists_earlier_incidents_of_the_same_datacenter_with_their_report(cfg):
    with TestClient(create_app(cfg)) as client:
        run = client.post("/api/investigations", json={"incident_id": "INC-0045"}).json()
        stored = client.get("/api/incidents/INC-0045/report").json()
        context = await context_of(client, "INC-0043")

        listed = await call(context, "list_past_incidents")
        # INC-0044 is in another datacenter, and INC-0043 is the current incident.
        assert [i.id for i in listed.incidents] == ["INC-0045"]
        assert listed.incidents[0].has_report and listed.incidents[0].confirmed_cause is None
        assert "does not prove" in listed.note

        past = await call(context, "read_past_incident", incident_id="INC-0045")
        assert stored["run_id"] == run["id"]
        assert [f.tool for f in past.findings] == [f["tool"] for f in stored["findings"]]
        assert [f.result for f in past.findings] == [f["result"] for f in stored["findings"]]
        assert past.report_status == stored["status"]


async def test_filters_by_component_and_service(cfg):
    with TestClient(create_app(cfg)) as client:
        deps = client.app.state.services
        with deps.archive.db.begin() as c:
            c.execute(
                update(incidents)
                .where(incidents.c.id == "INC-0045")
                .values(component="SRV-01", service="orders")
            )
        context = await context_of(client, "INC-0043")

        async def ids(**arguments):
            return [
                i.id for i in (await call(context, "list_past_incidents", **arguments)).incidents
            ]

        assert await ids(component="SRV-01") == ["INC-0045"]
        assert await ids(service="orders") == ["INC-0045"]
        assert await ids(component="SW-99") == []


async def test_missing_data_is_said_and_not_invented(cfg):
    with TestClient(create_app(cfg)) as client:
        context = await context_of(client, "INC-0043")

        past = await call(context, "read_past_incident", incident_id="INC-0045")
        assert past.findings == [] and past.report_status is None and past.alerts is None
        assert any("report" in m for m in past.missing)
        assert any("alerts" in m for m in past.missing)

        with pytest.raises(NotFound):
            await call(context, "read_past_incident", incident_id="INC-9999")
        # Another datacenter, and an incident opened later, are not history of this one.
        with pytest.raises(NotFound):
            await call(context, "read_past_incident", incident_id="INC-0044")
        later = await context_of(client, "INC-0045")
        with pytest.raises(NotFound):
            await call(later, "read_past_incident", incident_id="INC-0043")
        with pytest.raises(InvalidInput):
            await call(context, "read_past_incident", incident_id="INC-0043")


async def test_never_gives_away_the_scenario_or_title_of_a_past_incident(cfg):
    with TestClient(create_app(cfg)) as client:
        client.post("/api/investigations", json={"incident_id": "INC-0045"})
        context = await context_of(client, "INC-0043")
        listed = await call(context, "list_past_incidents")
        past = await call(context, "read_past_incident", incident_id="INC-0045")
    for output in (listed, past):
        text = output.model_dump_json()
        assert "scenario" not in text
        assert "Slow writes on SRV-01" not in text
