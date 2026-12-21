"""The model investigation, offline: recorded telemetry and a scripted model."""

import asyncio
import dataclasses
import json
from contextlib import asynccontextmanager

import httpx
import pytest
from fakes import RECORDING, answer, recorded_telemetry, scripted_llm, use_tool
from fastapi.testclient import TestClient

from app.contracts.agent import Report, Step
from app.contracts.incidents import StoredAlert
from app.core.llm import CRASHED, LLMError
from app.core.telemetry import Telemetry
from app.main import create_app
from app.modules.agent import service as agent_service
from app.modules.agent.investigator import LOCAL_TOOLS, TELEMETRY_TOOLS, LLMAgent
from app.modules.agent.tools import registry
from app.modules.integrations.logs import read_logs

pytestmark = pytest.mark.anyio

REFUSAL = {"content": [], "stop_reason": "refusal"}


def draft(*findings, classification="network"):
    return answer(
        {
            "classification": classification,
            "recommendation": "Inspect the SW-01 link remotely first",
            "findings": [
                {
                    "station": station,
                    "title": title,
                    "text": title + ".",
                    "tool": tool,
                    "question": "What next?",
                    "answer": "Check remotely.",
                }
                for station, tool, title in findings
            ],
        }
    )


@pytest.fixture
def deps(cfg):
    with TestClient(create_app(cfg)) as client:
        yield client.app.state.services


# The run the recorded telemetry holds. A live snapshot of the fault names it.
NETWORK_RUN = RECORDING["cases"]["network"][0][2]["run_id"]


def case(deps, incident_id="INC-0043", **snapshot):
    """A live incident measured in the recorded telemetry run, unless `snapshot` says otherwise."""
    incident = deps.incidents.get(incident_id)
    run, _ = deps.incidents.start(incident)
    measured = deps.integrations.preview(incident).model_copy(
        update={"mode": "live", "telemetry_run_id": NETWORK_RUN, **snapshot}
    )
    deps.archive.save_snapshot(incident.id, run.id, measured)
    return incident, measured, run.id


def agent(cfg, deps, turns, telemetry: str | Telemetry = "network"):
    llm, requests = scripted_llm(cfg, turns)
    source = recorded_telemetry(telemetry) if isinstance(telemetry, str) else telemetry
    built = LLMAgent(cfg, deps.knowledge, source, llm, deps.incidents, deps.archive)
    return built, requests


class Unreachable(Telemetry):
    """A telemetry service that refuses every connection."""

    def __init__(self):
        super().__init__("http://unreachable.test/mcp")
        self.opened = 0

    @asynccontextmanager
    async def connect(self):
        self.opened += 1
        raise httpx.ConnectError("refused")
        yield


async def investigate(built, incident, snapshot, run_id, news=None):
    updates = [u async for u in built.investigate(incident, snapshot, news=news, run_id=run_id)]
    steps = [u for u in updates if isinstance(u, Step)]
    assert isinstance(updates[-1], Report)
    return steps, updates[-1]


async def test_each_check_is_shown_as_it_happens(cfg, deps):
    incident, snapshot, run_id = case(deps)
    built, _ = agent(
        cfg,
        deps,
        [
            use_tool("servers_compare_writes"),
            use_tool("get_nd_fabric_network_analytics", switch_id="SW-01"),
            use_tool("get_cpu_information", server_id="SRV-01"),
            draft(
                (0, "servers_compare_writes", "Only path A is slow"),
                (2, "get_nd_fabric_network_analytics", "New CRC errors on SW-01"),
            ),
        ],
    )
    steps, report = await investigate(built, incident, snapshot, run_id)

    tools = [(s.type, s.step, s.label) for s in steps if s.type != "agent.thinking"]
    assert [t[:2] for t in tools] == [
        ("tool.started", 0),
        ("tool.completed", 0),
        ("tool.started", 2),
        ("tool.completed", 2),
        ("tool.started", 2),
        ("tool.completed", 2),
    ]
    # Two checks at one station are both shown, each with what it found.
    assert [label for kind, _, label in tools if kind == "tool.started"] == [
        "servers_compare_writes",
        "get_nd_fabric_network_analytics",
        "get_cpu_information",
    ]
    assert "SRV-01" in tools[1][2] and "240" in tools[1][2]
    # The thought comes before the first check of each station.
    assert [s.step for s in steps if s.type == "agent.thinking"] == [0, 2]

    calls = deps.archive.tool_calls(run_id)
    assert [(c.tool, c.station, c.arguments["at_s"]) for c in calls] == [
        ("servers_compare_writes", 0, 120),
        ("get_nd_fabric_network_analytics", 2, 120),
        ("get_cpu_information", 2, 120),
    ]
    assert report.status == "complete" and report.checks == 3
    assert report.scenario == "network"
    assert report.recovery == "Inspect the SW-01 link remotely first"
    assert [f.title for f in report.findings] == [
        "Only path A is slow",
        "Not checked",
        "New CRC errors on SW-01",
        "Not checked",
        "Not checked",
    ]
    # The evidence is the tool result itself, not what the model wrote.
    assert report.findings[0].result == calls[0].result
    assert report.missing == [
        "Gateways were not checked",
        "Storage was not checked",
        "Decision was not checked",
    ]
    # The check the measurements point at, as the rules engine derives it.
    assert report.next_check and report.next_check.id == "optics"


async def test_a_station_whose_tool_answered_is_never_not_checked(cfg, deps):
    incident, snapshot, run_id = case(deps, missing=["NA-01"])
    built, _ = agent(
        cfg,
        deps,
        [
            use_tool("servers_compare_writes"),
            use_tool("get_volume_performance"),
            # The draft leaves out the storage check that ran.
            draft((0, "servers_compare_writes", "Only path A is slow")),
        ],
    )
    _, report = await investigate(built, incident, snapshot, run_id)
    storage = report.findings[3]
    assert storage.tool == "get_volume_performance" and storage.result["items"]
    assert storage.title != "Not checked" and storage.text
    assert "Storage was not checked" not in report.missing
    # What the snapshot did not measure is still said.
    assert "NA-01 was not measured" in report.missing


async def test_unreachable_telemetry_still_reviews_with_the_local_tools(cfg, deps):
    incident, snapshot, run_id = case(deps)
    built, requests = agent(
        cfg,
        deps,
        [
            use_tool("search_documents", query="CRC errors"),
            draft((4, "search_documents", "The runbook says to inspect the link")),
        ],
        telemetry=Unreachable(),
    )
    steps, report = await investigate(built, incident, snapshot, run_id)
    offered = {tool["name"] for tool in requests[0]["tools"]}
    assert offered and not offered & set(TELEMETRY_TOOLS)
    assert "unreachable" in requests[0]["messages"][0]["content"]
    assert report.status == "partial"
    assert report.missing[0].startswith("Telemetry was unreachable")
    assert report.findings[4].tool == "search_documents"
    # The telemetry stations say they were not measured, never a value.
    for finding in report.findings[:4]:
        assert finding.title == "Not checked" and "not measured" in finding.text
        assert finding.result == {}


async def test_a_recorded_incident_never_reads_another_runs_telemetry(cfg, deps):
    incident, snapshot, run_id = case(deps, mode="recorded")
    telemetry = Unreachable()
    built, requests = agent(cfg, deps, [use_tool("read_samples"), draft()], telemetry=telemetry)
    _, report = await investigate(built, incident, snapshot, run_id)
    assert telemetry.opened == 0
    offered = {tool["name"] for tool in requests[0]["tools"]}
    assert "read_samples" in offered and not offered & set(TELEMETRY_TOOLS)
    assert "recorded incident" in requests[0]["messages"][0]["content"]
    assert report.status == "complete" and report.findings[0].tool == "read_samples"


async def test_a_live_incident_reads_only_its_own_run(cfg, deps):
    incident, snapshot, run_id = case(deps, telemetry_run_id="another-run")
    built, _ = agent(cfg, deps, [use_tool("servers_compare_writes"), draft()])
    steps, report = await investigate(built, incident, snapshot, run_id)
    done = next(s for s in steps if s.type == "tool.completed")
    assert done.failed is True
    assert report.findings[0].title == "Not checked"
    [call] = deps.archive.tool_calls(run_id)
    assert call.result is None


async def test_a_crashed_tool_is_stored_and_shown_as_failed(cfg, deps, monkeypatch):
    async def crash(context, input):
        raise KeyError("secret-detail")

    tool = registry.tools["search_documents"]
    monkeypatch.setitem(registry.tools, tool.name, dataclasses.replace(tool, run=crash))
    incident, snapshot, run_id = case(deps)
    built, requests = agent(cfg, deps, [use_tool("search_documents", query="CRC"), draft()])
    steps, report = await investigate(built, incident, snapshot, run_id)
    done = next(s for s in steps if s.type == "tool.completed")
    assert done.failed is True and CRASHED in done.label
    [call] = deps.archive.tool_calls(run_id)
    assert call.tool == "search_documents" and call.error == CRASHED and call.result is None
    result = requests[1]["messages"][-1]["content"][0]
    assert result["is_error"] is True and "secret-detail" not in json.dumps(result)
    assert report.findings[4].title == "Not checked"


async def test_a_call_the_model_sent_wrong_is_told_apart_from_a_crash(cfg, deps):
    incident, snapshot, run_id = case(deps)
    built, _ = agent(cfg, deps, [use_tool("search_documents"), draft()])
    steps, _ = await investigate(built, incident, snapshot, run_id)
    done = next(s for s in steps if s.type == "tool.completed")
    assert done.failed is True and "invalid" in done.label and CRASHED not in done.label
    assert deps.archive.tool_calls(run_id) == []


async def test_the_model_gets_no_hint_of_the_answer(cfg, deps):
    incident, snapshot, run_id = case(deps)
    seen = []
    for variant in [incident, incident.model_copy(update={"scenario": "unknown", "title": "x"})]:
        built, requests = agent(cfg, deps, [draft()])
        await investigate(built, variant, snapshot, run_id)
        seen.append(requests[0])
    first, second = seen
    assert incident.title not in json.dumps(first)
    assert first["system"] == second["system"] and first["messages"] == second["messages"]
    # Only allowed tools reach the model.
    offered = {tool["name"] for tool in first["tools"]}
    assert offered and offered <= set(TELEMETRY_TOOLS) | LOCAL_TOOLS
    # The registered local tools join the telemetry tools.
    assert {"search_documents", "list_past_incidents", "read_current_report"} <= offered


async def test_a_failed_tool_is_shown_and_not_counted_as_checked(cfg, deps):
    incident, snapshot, run_id = case(deps)
    built, requests = agent(
        cfg,
        deps,
        [
            use_tool("get_cpu_information", server_id="SRV-09"),
            draft((2, "get_cpu_information", "The server is busy")),
        ],
    )
    steps, report = await investigate(built, incident, snapshot, run_id)
    done = next(s for s in steps if s.type == "tool.completed")
    assert done.failed is True and done.label.startswith("Not checked")
    assert report.findings[2].title == "Not checked"
    [call] = deps.archive.tool_calls(run_id)
    assert call.result is None and "rejected" in call.error
    assert requests[1]["messages"][-1]["content"][0]["is_error"] is True


@pytest.mark.parametrize(
    ("limit", "turns", "reason"),
    [
        (12, [use_tool("servers_compare_writes"), REFUSAL], "declined"),
        (1, [use_tool("servers_compare_writes")], "limit"),
    ],
)
async def test_a_stopped_review_keeps_what_it_checked(cfg, deps, limit, turns, reason):
    incident, snapshot, run_id = case(deps)
    built, _ = agent(cfg.model_copy(update={"agent_max_turns": limit}), deps, turns)
    _, report = await investigate(built, incident, snapshot, run_id)
    assert report.status == "partial"
    assert report.findings[0].tool == "servers_compare_writes"
    assert report.findings[0].result["items"]
    assert [f.title for f in report.findings[1:]] == ["Not checked"] * 4
    assert reason in report.missing[0]


async def test_a_review_with_nothing_checked_fails(cfg, deps):
    incident, snapshot, run_id = case(deps)
    built, _ = agent(cfg, deps, [REFUSAL])
    with pytest.raises(LLMError, match="declined"):
        await investigate(built, incident, snapshot, run_id)


async def test_a_review_that_runs_out_of_time_ends(cfg, deps):
    incident, snapshot, run_id = case(deps)
    # One model request may take long. The whole review has its own limit.
    limits = {"agent_timeout_s": 600, "agent_review_timeout_s": 0.5}
    built, _ = agent(cfg.model_copy(update=limits), deps, [])

    async def slow_run(system, prompt, tools, output, steer=None):
        await asyncio.sleep(5)
        yield None

    built.llm.run = slow_run
    with pytest.raises(LLMError, match="time"):
        await investigate(built, incident, snapshot, run_id)


def alert(fingerprint, name="Port flapping", component="SW-01"):
    return StoredAlert(
        id=fingerprint + "-" + name,
        fingerprint=fingerprint,
        status="firing",
        starts_at="2026-12-21T10:42:00Z",
        received_at="2026-12-21T10:42:01Z",
        labels={"alertname": name, "severity": "warning"},
        severity="warning",
        component=component,
        incident_id="INC-0043",
    )


async def test_new_alerts_reach_the_model_once_between_checks(cfg, deps):
    incident, snapshot, run_id = case(deps)
    opening = [alert("open", "Slow writes", "SRV-01")]
    burst = [alert("f" + str(i % 5)) for i in range(10)]
    batches = iter([opening, burst, []])
    built, requests = agent(
        cfg,
        deps,
        [
            use_tool("servers_compare_writes"),
            use_tool("get_nd_fabric_network_analytics", switch_id="SW-01"),
            draft(),
        ],
    )
    steps, _ = await investigate(built, incident, snapshot, run_id, news=lambda: next(batches))

    assert "Slow writes" in requests[0]["messages"][0]["content"]
    first = requests[1]["messages"][-1]["content"]
    assert [block["type"] for block in first] == ["tool_result", "text"]
    # Ten alerts, five fingerprints: one note with five lines.
    assert first[1]["text"].count("Port flapping") == 5
    assert "not a conclusion" in first[1]["text"]
    assert [block["type"] for block in requests[2]["messages"][-1]["content"]] == ["tool_result"]
    news = [s.label for s in steps if s.label.startswith("New alert")]
    assert news == ["New alert · Port flapping · SW-01"]


async def test_without_new_alerts_the_request_does_not_change(cfg, deps):
    turns = [use_tool("servers_compare_writes"), draft()]
    built, plain = agent(cfg, deps, turns)
    await investigate(built, *case(deps))
    built, quiet = agent(cfg, deps, turns)
    await investigate(built, *case(deps), news=lambda: [])
    assert plain == quiet


async def test_reviews_wait_their_turn(cfg, deps):
    incident, snapshot, run_id = case(deps)
    built, _ = agent(cfg, deps, [use_tool("servers_compare_writes"), draft()])
    await built.slots.acquire()
    await built.slots.acquire()
    review = built.investigate(incident, snapshot, run_id=run_id)
    first = await review.__anext__()
    assert first.label == "Waiting for another review"
    built.slots.release()
    built.slots.release()
    rest = [u async for u in review]
    assert isinstance(rest[-1], Report)


def test_the_server_starts_with_the_llm_engine_without_a_key(cfg):
    llm = cfg.model_copy(update={"agent_engine": "llm"})
    with TestClient(create_app(llm)) as client:
        assert client.get("/api/health").json()["agent_engine"] == "llm"
        report = client.get("/api/incidents/INC-0043/report").json()
        assert report["status"] == "pending" and report["findings"] == []


def test_an_investigation_through_the_api(cfg):
    with TestClient(create_app(cfg.model_copy(update={"agent_engine": "llm"}))) as client:
        services = client.app.state.services
        services.agent, _ = agent(
            cfg,
            services,
            # A recorded incident: its stored samples, never another run's telemetry.
            [use_tool("read_samples"), draft((0, "read_samples", "Slow"))],
        )
        run = client.post("/api/investigations", json={"incident_id": "INC-0043"}).json()
        events = client.get(f"/api/investigations/{run['id']}/events").json()
        kinds = [e["type"] for e in events]
        assert kinds[-1] == "investigation.completed"
        assert "tool.started" in kinds and "tool.completed" in kinds
        report = client.get("/api/incidents/INC-0043/report").json()
        assert report["run_id"] == run["id"] and report["findings"][0]["title"] == "Slow"
        # The stored checks are served without calling the model or a tool again.
        calls = client.get(f"/api/investigations/{run['id']}/tool-calls").json()
        assert [(c["seq"], c["tool"], c["station"]) for c in calls] == [(1, "read_samples", 0)]
        assert calls[0]["result"]["samples"] and calls[0]["error"] is None
        assert client.get("/api/investigations/nope/tool-calls").status_code == 404
        # A model report offers the next check too.
        assert client.post("/api/incidents/INC-0043/next-check").status_code == 200


def test_each_investigation_shows_its_time_checks_and_tokens(cfg):
    with TestClient(create_app(cfg.model_copy(update={"agent_engine": "llm"}))) as client:
        services = client.app.state.services
        services.agent, _ = agent(
            cfg,
            services,
            [
                use_tool("read_samples") | {"usage": {"input_tokens": 1200, "output_tokens": 80}},
                draft((0, "read_samples", "Slow"))
                | {
                    "usage": {
                        "input_tokens": 300,
                        "output_tokens": 400,
                        "cache_read_input_tokens": 1000,
                    }
                },
            ],
        )
        run = client.post("/api/investigations", json={"incident_id": "INC-0043"}).json()
        listed = client.get("/api/investigations").json()
        mine = next(i for i in listed if i["run_id"] == run["id"])
        assert mine["incident_id"] == "INC-0043" and mine["run_status"] == "completed"
        assert mine["report_status"] == "complete" and mine["classification"] == "network"
        assert mine["checks"] == 1 and mine["failed_checks"] == 0
        assert mine["duration_s"] is not None
        # Each answer of the model counts once, though the client yields a tool turn twice.
        assert mine["usage"] == {
            "model": cfg.llm_model,
            "model_calls": 2,
            "input_tokens": 1500,
            "output_tokens": 480,
            "cache_read_tokens": 1000,
            "cache_write_tokens": 0,
        }
        assert "scenario" not in mine and "title" not in mine
        # The checks of one investigation come from /tool-calls, next to its events.
        checks = client.get(f"/api/investigations/{run['id']}/tool-calls").json()
        assert [c["tool"] for c in checks] == ["read_samples"]


def test_an_investigation_by_rules_has_no_token_usage(cfg):
    with TestClient(create_app(cfg)) as client:
        run = client.post("/api/investigations", json={"incident_id": "INC-0043"}).json()
        mine = next(i for i in client.get("/api/investigations").json() if i["run_id"] == run["id"])
        assert mine["usage"] is None and mine["report_status"] is not None


async def test_every_registered_tool_runs_through_the_agent(cfg, deps):
    # Each local tool with arguments a model would send for INC-0043. INC-0045 is an earlier
    # incident of the same datacenter.
    calls = {
        "list_incident_alerts": {},
        "list_recent_alerts": {"minutes": 60},
        "list_measured_changes": {"component": "SW-01"},
        "list_measurement_sources": {},
        "read_samples": {},
        "read_device": {"component": "SW-01"},
        "neighbors_of_component": {"component": "SW-01"},
        "path_of_service": {"service": "files-a"},
        "search_documents": {"query": "slow file save"},
        "read_document_section": {"document_id": "runbook", "heading": "2. בידוד הבעיה"},
        "list_past_incidents": {"component": "SW-01"},
        "read_past_incident": {"incident_id": "INC-0045"},
        "read_current_report": {},
    }
    # This site has no monitoring server. The configured case runs in test_tools_grafana.
    monitoring = {"read_incident_logs", "read_service_metrics", "search_error_traces"}
    assert set(calls) | monitoring == set(registry.tools) == LOCAL_TOOLS
    blocks = [
        {"type": "tool_use", "id": "toolu_" + name, "name": name, "input": arguments}
        for name, arguments in calls.items()
    ]
    llm, _ = scripted_llm(
        cfg,
        [{"content": blocks, "stop_reason": "tool_use"}, draft((0, "read_samples", "Slow"))],
    )
    # Built as the server builds it, with the map, the sources, the logs and the connections.
    built = agent_service.build(
        settings=cfg.model_copy(update={"agent_engine": "llm"}),
        knowledge=deps.knowledge,
        telemetry=recorded_telemetry("network"),
        llm=llm,
        incidents=deps.incidents,
        archive=deps.archive,
        topology=deps.topology,
        integrations=deps.integrations,
        logs=read_logs,
        connections=deps.connections,
    )
    # An earlier review of this incident, for read_current_report.
    _, _, earlier = case(deps)
    deps.archive.save_report(earlier, Report(incident_id="INC-0043", findings=[], recovery=""))
    incident, snapshot, run_id = case(deps)
    steps, report = await investigate(built, incident, snapshot, run_id)
    stored = deps.archive.tool_calls(run_id)
    assert {call.tool for call in stored} == set(calls)
    assert [(call.tool, call.error) for call in stored if call.error] == []
    assert not [s for s in steps if s.type == "tool.completed" and s.failed]
    assert report.status == "complete" and report.checks == len(calls)
