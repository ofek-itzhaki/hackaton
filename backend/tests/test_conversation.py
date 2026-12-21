"""The infrastructure chat with the model, offline: a scripted model over the demo incidents."""

import json

import pytest
from fakes import answer, recorded_telemetry, scripted_llm, use_tool
from fastapi.testclient import TestClient

from app.contracts.agent import InfrastructureQuestion
from app.core.dependencies import infrastructure_logs
from app.core.llm import LLMError
from app.main import create_app
from app.modules.agent.investigator import LLMAgent
from app.modules.integrations.logs import read_logs

pytestmark = pytest.mark.anyio


@pytest.fixture
def deps(cfg):
    with TestClient(create_app(cfg)) as client:
        yield client.app.state.services


async def ask(cfg, deps, turns, question="Which devices had errors?"):
    llm, _ = scripted_llm(cfg, turns)
    built = LLMAgent(
        cfg,
        deps.knowledge,
        recorded_telemetry("network"),
        llm,
        deps.incidents,
        deps.archive,
        topology=deps.topology,
        integrations=deps.integrations,
        logs=read_logs,
        connections=deps.connections,
    )
    logs = await infrastructure_logs(deps)
    try:
        return await built.ask_infrastructure(InfrastructureQuestion(question=question), logs)
    finally:
        await llm.close()


def results(request) -> list[dict]:
    """The tool results the model received with this request."""
    return [b for b in request["messages"][-1]["content"] if b["type"] == "tool_result"]


async def test_the_model_reads_every_datacenter_and_cites_what_it_used(cfg, deps):
    turns = [
        use_tool("list_incidents"),
        use_tool("list_measured_changes", incident_id="INC-0043", level="error"),
        answer({"answer": "SW-01 in DC-01 logged new CRC errors.", "sources": [2, 9]}),
    ]
    llm, requests = scripted_llm(cfg, turns)
    built = LLMAgent(
        cfg,
        deps.knowledge,
        recorded_telemetry("network"),
        llm,
        deps.incidents,
        deps.archive,
        logs=read_logs,
        integrations=deps.integrations,
    )
    reply = await built.ask_infrastructure(
        InfrastructureQuestion(question="Which devices had errors?"),
        await infrastructure_logs(deps),
    )
    await llm.close()

    assert reply.ans == "SW-01 in DC-01 logged new CRC errors."
    # Source 9 does not exist, and the list of incidents was not cited.
    assert [s.title for s in reply.sources] == ["list_measured_changes · INC-0043"]
    assert any("CRC" in c["message"] for c in reply.sources[0].result["changes"])

    # The question reaches the model as it was asked, with the tools and no data.
    assert "Which devices had errors?" in requests[0]["messages"][0]["content"]
    assert "INC-0043" not in json.dumps(requests[0]["messages"])
    offered = {t["name"] for t in requests[0]["tools"]}
    assert {"list_incidents", "search_logs", "list_alerts", "read_current_report"} <= offered

    listed = json.loads(results(requests[1])[0]["content"])
    assert listed["source"] == 1
    seen = {i["datacenter_id"] for i in listed["result"]["incidents"]}
    assert seen == {"DC-01", "DC-02"}
    # Neither the fault's name nor the title that describes it.
    known = deps.incidents.list()
    text = json.dumps(listed)
    assert "scenario" not in text
    assert not any(i.title in text for i in known)


async def test_logs_the_model_cites_are_shown_as_log_lines(cfg, deps):
    turns = [
        use_tool("search_logs", datacenter_id="DC-02", level="error"),
        answer({"answer": "DC-02 had errors.", "sources": [1]}),
    ]
    reply = await ask(cfg, deps, turns, "Any errors in DC-02?")
    assert [s.title for s in reply.sources] == ["Logs"]
    entries = reply.sources[0].result["entries"]
    assert entries
    assert {e["datacenter_id"] for e in entries} == {"DC-02"}
    assert {e["level"] for e in entries} == {"error"}


async def test_an_unknown_incident_is_an_error_the_model_can_react_to(cfg, deps):
    turns = [
        use_tool("read_samples", incident_id="INC-9999"),
        answer({"answer": "No such incident.", "sources": [1]}),
    ]
    llm, requests = scripted_llm(cfg, turns)
    built = LLMAgent(
        cfg, deps.knowledge, recorded_telemetry("network"), llm, deps.incidents, deps.archive
    )
    reply = await built.ask_infrastructure(InfrastructureQuestion(question="INC-9999?"), [])
    await llm.close()
    assert results(requests[1])[0]["is_error"] is True
    # A failed read is not a source.
    assert reply.sources == []


async def test_a_model_that_does_not_answer_is_reported(cfg, deps):
    with pytest.raises(LLMError):
        await ask(cfg, deps, [{"content": [], "stop_reason": "refusal"}])


def test_the_demo_still_answers_from_the_logs_without_a_model(cfg):
    with TestClient(create_app(cfg)) as client:
        r = client.post("/api/chat/infrastructure", json={"question": "What happened on SW-01?"})
    assert r.status_code == 200
    assert "log entr" in r.json()["ans"]
