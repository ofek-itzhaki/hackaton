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
from app.contracts.connections import DeviceResult, NewConnection
from app.contracts.incidents import StoredAlert
from app.core.llm import CRASHED, LLMError
from app.core.telemetry import Telemetry
from app.main import create_app
from app.modules.agent import service as agent_service
from app.modules.agent.investigator import (
    LOCAL_TOOLS,
    TELEMETRY_TOOLS,
    LLMAgent,
    supports_conclusion,
)
from app.modules.agent.tools import (
    cisco_server,
    dell_server,
    linux_server,
    netapp_storage,
    registry,
)
from app.modules.agent.tools.mapping import DeviceState
from app.modules.integrations.logs import read_logs

pytestmark = [pytest.mark.anyio, pytest.mark.demo]

REFUSAL = {"content": [], "stop_reason": "refusal"}


def draft(*findings, classification="network", decisive_tool="", recommendations=()):
    return answer(
        {
            "classification": classification,
            "decisive_tool": decisive_tool,
            "recommendation": "Inspect the SW-01 link remotely first",
            "recommendations": list(recommendations),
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


async def test_the_report_recommends_three_things_from_the_investigation(cfg, deps):
    incident, snapshot, run_id = case(deps)
    advice = [
        "Inspect the SW-01 link remotely first",
        "Ask the network team for the optical readings of SW-01 Eth1/7",
        "Compare the write times of SRV-01 and SRV-02 again in ten minutes",
    ]
    turns = [
        use_tool("servers_compare_writes"),
        draft((0, "servers_compare_writes", "Only path A is slow"), recommendations=advice),
    ]
    built, _ = agent(cfg, deps, turns)
    _, report = await investigate(built, incident, snapshot, run_id)
    assert report.recommendations == advice


async def test_a_draft_with_one_recommendation_still_gives_three(cfg, deps):
    incident, snapshot, run_id = case(deps)
    turns = [
        use_tool("servers_compare_writes"),
        draft((0, "servers_compare_writes", "Only path A is slow")),
    ]
    built, _ = agent(cfg, deps, turns)
    _, report = await investigate(built, incident, snapshot, run_id)
    # Its one recommendation leads. The rest is what the review left unchecked, never a repeat.
    assert report.recommendations[0] == "Inspect the SW-01 link remotely first"
    assert len(set(report.recommendations)) == 3
    assert any(gap.rstrip(".") in text for gap in report.missing for text in report.recommendations)


def test_a_hebrew_report_is_completed_in_hebrew():
    report = Report(
        incident_id="INC-0043",
        findings=[],
        recovery="פתחו קריאה לצוות Storage כדי לבדוק את הדיסק ב-NA-01.",
        missing=["ה-gateways לא נבדקו"],
        checks=2,
    )
    assert report.recommendations == [
        "פתחו קריאה לצוות Storage כדי לבדוק את הדיסק ב-NA-01.",
        "לבדוק ידנית: ה-gateways לא נבדקו.",
        "לוודא שהשירות חזר לפעול לפני סגירת האירוע.",
    ]


def test_the_rules_recommend_three_things_for_each_recorded_fault(deps):
    reports = []
    for incident_id in ("INC-0043", "INC-0044", "INC-0045"):
        incident = deps.incidents.get(incident_id)
        reports.append(deps.agent.report(incident, deps.integrations.preview(incident)))
    assert all(len(set(r.recommendations)) == 3 for r in reports)
    # Each fault leads with its own advice, not one list for all.
    assert len({r.recommendations[0] for r in reports}) == 3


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
        "לא נבדק",
        "New CRC errors on SW-01",
        "לא נבדק",
        "לא נבדק",
    ]
    # The evidence is the tool result itself, not what the model wrote.
    assert report.findings[0].result == calls[0].result
    assert report.missing == [
        "ה-gateways לא נבדקו",
        "האחסון לא נבדק",
        "ההחלטה לא נבדקה",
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
    assert storage.title != "לא נבדק" and storage.text
    assert "האחסון לא נבדק" not in report.missing
    # What the snapshot did not measure is still said.
    assert "NA-01 לא נמדד" in report.missing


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
    assert report.missing[0].startswith("לא הייתה גישה לטלמטריה")
    assert report.findings[4].tool == "search_documents"
    # The telemetry stations say they were not measured, never a value.
    for finding in report.findings[:4]:
        assert finding.title == "לא נבדק" and "לא נמדד" in finding.text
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
    assert report.findings[0].title == "לא נבדק"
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
    assert report.findings[4].title == "לא נבדק"


async def test_a_call_the_model_sent_wrong_is_told_apart_from_a_crash(cfg, deps):
    incident, snapshot, run_id = case(deps)
    built, _ = agent(cfg, deps, [use_tool("search_documents"), draft()])
    steps, _ = await investigate(built, incident, snapshot, run_id)
    done = next(s for s in steps if s.type == "tool.completed")
    assert done.failed is True and "לא הייתה תקינה" in done.label and CRASHED not in done.label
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
    assert done.failed is True and done.label.startswith("לא נבדק")
    assert report.findings[2].title == "לא נבדק"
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
    assert [f.title for f in report.findings[1:]] == ["לא נבדק"] * 4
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

    async def slow_run(system, prompt, tools, output, steer=None, initial_read=None):
        await asyncio.sleep(5)
        yield None

    built.llm.run = slow_run
    with pytest.raises(LLMError, match="הזמן"):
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
    news = [s.label for s in steps if s.label.startswith("התראה חדשה")]
    assert news == ["התראה חדשה · Port flapping · SW-01"]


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
    assert first.label == "ממתין לתחקור אחר"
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


@pytest.mark.parametrize("lost_response", [False, True])
@pytest.mark.parametrize("oauth_ttl", [None, 30, 1800])
def test_ticket_requires_a_measured_conclusion(
    cfg, monkeypatch, caplog, lost_response: bool, oauth_ttl: int | None
) -> None:
    from pydantic import SecretStr

    cfg.agent_engine = "llm"
    cfg.snow_enabled = True
    cfg.snow_instance = "example"
    if oauth_ttl:
        cfg.snow_client_id = "lab"
        cfg.snow_client_secret = SecretStr("test-secret")
    else:
        cfg.snow_token = SecretStr("test")
    cfg.snow_groups = {"network": "a" * 32}
    requests = []
    tickets = []
    exchanges = []

    async def send(client: httpx.AsyncClient, request: httpx.Request, **kwargs) -> httpx.Response:
        assert request.url.host == "example.service-now.com"
        if request.url.path == "/oauth_token.do":
            assert oauth_ttl and request.method == "POST"
            assert b"grant_type=client_credentials" in request.content
            assert b"scope=relay_incidents" in request.content
            assert "authorization" not in request.headers
            exchanges.append("test-token-" + str(len(exchanges)))
            return httpx.Response(
                200, json={"access_token": exchanges[-1], "expires_in": oauth_ttl}, request=request
            )
        requests.append(request.method)
        assert b"test-secret" not in request.content
        assert request.headers["authorization"] == "Bearer " + (
            exchanges[-1] if oauth_ttl else "test"
        )
        latest = services.incidents.get("INC-0043").latest_run
        assert latest.status == "completed"
        assert services.archive.latest("INC-0043").run_id == latest.id
        if request.method == "GET":
            assert request.url.params["sysparm_query"] == "correlation_id=relay:INC-0043"
            return httpx.Response(200, json={"result": tickets}, request=request)
        tickets.append(json.loads(request.content))
        if lost_response:
            raise httpx.ReadTimeout("Response lost after insert")
        return httpx.Response(201, json={"result": {"sys_id": "id"}}, request=request)

    with TestClient(create_app(cfg)) as client:
        services = client.app.state.services
        monkeypatch.setattr(httpx.AsyncClient, "send", send)

        def review(domain: str, tool: str) -> None:
            # Another finding of the same station comes first. The decisive one must still count.
            result = draft(
                (0, "list_incident_alerts", "One alert on SW-01"),
                (0, "read_samples", "CRC increased on SW-01"),
                classification=domain,
                decisive_tool=tool,
            )
            turns = [use_tool("list_incident_alerts"), use_tool("read_samples"), result]
            services.agent, _ = agent(cfg, services, turns)
            run = client.post("/api/investigations", json={"incident_id": "INC-0043"})
            assert run.status_code == 202
            report = client.get("/api/incidents/INC-0043/report").json()
            assert report["status"] == "complete" and report["run_id"] == run.json()["id"]

        review("unknown", "read_samples")
        review("network", "")
        review("network", "get_cpu_information")
        review("server", "read_samples")
        cfg.snow_enabled = False
        review("network", "read_samples")
        assert not requests and not exchanges
        cfg.snow_enabled = True
        review("network", "read_samples")
        review("network", "read_samples")
        assert requests == ["GET", "POST", "GET"] + (["GET"] if lost_response else [])
        assert "Ticket delivery" not in caplog.text
        assert len(exchanges) == {None: 0, 30: 2, 1800: 1}[oauth_ttl]
        (ticket,) = tickets
        assert ticket["assignment_group"] == "a" * 32
        assert ticket["correlation_id"] == "relay:INC-0043"
        body = ticket["description"]
        assert "Conclusion: CRC increased on SW-01" in body
        assert "Inspect the SW-01 link remotely first" in body
        assert "Check remotely." in body
        assert "Not checked:" in body

        async def offline(*args, **kwargs) -> httpx.Response:
            raise httpx.ConnectError("offline")

        monkeypatch.setattr(httpx.AsyncClient, "send", offline)
        review("network", "read_samples")
        assert services.incidents.get("INC-0043").latest_run.status == "completed"


@pytest.fixture
def network() -> dict[str, dict[str, str]]:
    return {
        "switch_fabric": {"component": "SW-01"},
        "switch_details": {"component": "SW-01"},
        "switch_crc": {"component": "SW-01", "port": "Eth1/7"},
        "switch_topology": {"component": "SW-01"},
        "switch_anomalies": {"component": "SW-01"},
        "switch_anomaly": {"component": "SW-01", "anomaly_id": "A-0001"},
        "switch_rates": {"component": "SW-01"},
        "switch_queues": {"component": "SW-01"},
        "switch_optics": {"component": "SW-01"},
        "switch_resources": {"component": "SW-01"},
        "switch_environment": {"component": "SW-01"},
        "switch_show_logging": {"component": "SW-01", "port": "Eth1/7"},
        "switch_syslog": {"component": "SW-01"},
        "gateway_health": {"component": "CP-01"},
        "gateway_system_events": {"component": "CP-01"},
        "gateway_snapshot": {"component": "CP-01"},
        "gateway_compare": {"component": "CP-01"},
        "gateway_range": {"component": "CP-01"},
        "gateway_events": {"component": "CP-01"},
        "gateway_denies": {"component": "CP-01", "service": "files-a"},
        "gateway_sync": {"component": "CP-01"},
        "gateway_policy": {"component": "CP-01"},
        "gateway_vpn": {"component": "CP-01"},
        "management_logs": {"component": "CP-MGMT-01"},
        "management_gateways": {"component": "CP-MGMT-01"},
    }


async def test_every_registered_tool_runs_through_the_agent(cfg, deps, network):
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
    # Vendor functions join only when a component of their kind is connected.
    vendors = set(network) | set(dell_server.TOOLS) | set(cisco_server.TOOLS)
    vendors |= set(netapp_storage.TOOLS) | set(linux_server.TOOLS)
    assert set(calls) | vendors | monitoring == set(registry.tools) == LOCAL_TOOLS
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

    await llm.close()


async def test_connected_simulator_tools_run_at_impact(cfg, deps, network, monkeypatch) -> None:

    for device in deps.connections.list():
        if device.id in {"SW-01", "CP-01", "CP-MGMT-01"}:
            deps.connections.connect(
                device.id, NewConnection(kind=device.kind, url="http://lab.test/mcp", token="lab")
            )
    seen = []

    async def read(
        component: str, kind: str, tool: str, arguments: dict, trust_unannotated: bool
    ) -> DeviceResult:

        seen.append((component, tool, arguments))
        assert not trust_unannotated
        return DeviceResult(
            data={"run_id": NETWORK_RUN, "as_of_s": 120, "items": [], "missing": []}
        )

    monkeypatch.setattr(deps.connections, "read", read)
    blocks = [
        {"type": "tool_use", "id": "toolu_" + name, "name": name, "input": args}
        for name, args in network.items()
    ]
    llm, requests = scripted_llm(
        cfg,
        [
            {"content": blocks, "stop_reason": "tool_use"},
            draft((1, "gateway_sync", "Sync"), (2, "switch_crc", "CRC")),
        ],
    )
    built = LLMAgent(
        cfg,
        deps.knowledge,
        recorded_telemetry("network"),
        llm,
        deps.incidents,
        deps.archive,
        connections=deps.connections,
    )
    incident, snapshot, run_id = case(deps)
    _, report = await investigate(built, incident, snapshot, run_id)
    assert set(network) <= {t["name"] for t in requests[0]["tools"]}
    assert not {"health_summary", "get_nd_fabric_network_analytics"} & {
        t["name"] for t in requests[0]["tools"]
    }
    assert len(seen) == len(network) == 25
    assert all(a["at_s"] == 120 for _, _, a in seen)
    assert (
        "SW-01",
        "get_nd_fabric_network_analytics",
        {"switch_id": "SW-01", "port": "Eth1/7", "samples": 1, "at_s": 120},
    ) in seen
    assert ("CP-01", "snapshot_at", {"member_id": "CP-01", "at_s": 120}) in seen
    assert report.findings[1].tool == "gateway_sync"
    assert report.findings[2].tool == "switch_crc"
    assert all(c.result["connected"] for c in deps.archive.tool_calls(run_id))
    await llm.close()


async def test_network_tools_reject_a_different_simulation_run(cfg, deps, monkeypatch) -> None:
    deps.connections.connect(
        "SW-01", NewConnection(kind="cisco_switch", url="http://lab.test/mcp", token="lab")
    )

    async def changed(*args: object) -> DeviceResult:
        return DeviceResult(data={"run_id": "other", "as_of_s": 120})

    monkeypatch.setattr(deps.connections.devices, "call", changed)
    built, requests = agent(
        cfg,
        deps,
        [
            use_tool("switch_crc", component="SW-01", port="Eth1/7"),
            use_tool("switch_crc", component="SW-02", port="Eth1/7"),
            draft(),
        ],
    )
    built.connections = deps.connections
    incident, snapshot, run_id = case(deps)
    _, report = await investigate(built, incident, snapshot, run_id)
    first, second = deps.archive.tool_calls(run_id)
    assert first.error and "verify" in first.error
    assert second.result["connected"] is False
    assert report.findings[2].tool == ""
    assert "gateway_sync" not in {t["name"] for t in requests[0]["tools"]}
    await built.llm.close()


async def test_a_connected_dell_server_is_read_at_the_time_of_the_fault(cfg, deps, monkeypatch):
    deps.connections.connect(
        "dellesx01", NewConnection(kind="dell_server", url="http://lab.test/mcp", token="lab")
    )
    seen = []

    async def read(
        component: str, kind: str, tool: str, arguments: dict, trust_unannotated: bool
    ) -> DeviceResult:
        seen.append((component, tool, arguments))
        return DeviceResult(data={"Id": "dellesx01", "RunId": NETWORK_RUN, "AsOfS": 120})

    monkeypatch.setattr(deps.connections, "read", read)
    built, requests = agent(
        cfg,
        deps,
        [
            use_tool("dell_server_read_system", component="dellesx01"),
            use_tool("dell_server_read_changes", component="dellesx01", limit=5),
            draft(),
        ],
    )
    built.connections = deps.connections
    incident, snapshot, run_id = case(deps)
    await investigate(built, incident, snapshot, run_id)
    assert set(dell_server.TOOLS) <= {t["name"] for t in requests[0]["tools"]}
    # Relay names the server and the second of the fault. The model chooses neither.
    assert seen == [
        ("dellesx01", "get_system", {"server_id": "dellesx01", "at_s": 120}),
        ("dellesx01", "get_changes", {"limit": 5, "server_id": "dellesx01", "at_s": 120}),
    ]
    assert all(c.result["connected"] for c in deps.archive.tool_calls(run_id))
    await built.llm.close()


async def test_a_connected_cisco_server_is_read_at_the_time_of_the_fault(cfg, deps, monkeypatch):
    deps.connections.connect(
        "SRV-02", NewConnection(kind="cisco_server", url="http://lab.test/mcp", token="lab")
    )
    seen = []

    async def read(
        component: str, kind: str, tool: str, arguments: dict, trust_unannotated: bool
    ) -> DeviceResult:
        seen.append((component, kind, tool, arguments))
        return DeviceResult(data={"Id": "ciscowin02", "run_id": NETWORK_RUN, "as_of_s": 120})

    monkeypatch.setattr(deps.connections, "read", read)
    built, requests = agent(
        cfg,
        deps,
        [use_tool("cisco_server_read_hardware", component="SRV-02"), draft()],
    )
    built.connections = deps.connections
    incident, snapshot, run_id = case(deps)
    await investigate(built, incident, snapshot, run_id)
    offered = {t["name"] for t in requests[0]["tools"]}
    # Only the vendor that is connected is offered.
    assert set(cisco_server.TOOLS) <= offered and not set(dell_server.TOOLS) & offered
    assert seen == [
        ("SRV-02", "cisco_server", "get_hardware", {"server_id": "SRV-02", "at_s": 120})
    ]
    await built.llm.close()


async def test_connected_storage_is_read_at_the_time_of_the_fault(cfg, deps, monkeypatch):
    deps.connections.connect(
        "NA-01", NewConnection(kind="netapp_storage", url="http://lab.test/mcp", token="lab")
    )
    seen = []

    async def read(
        component: str, kind: str, tool: str, arguments: dict, trust_unannotated: bool
    ) -> DeviceResult:
        seen.append((component, kind, tool, arguments))
        return DeviceResult(data={"run_id": NETWORK_RUN, "as_of_s": 120, "items": []})

    monkeypatch.setattr(deps.connections, "read", read)
    built, requests = agent(
        cfg,
        deps,
        [
            use_tool("storage_volume_performance", component="NA-01", samples=3),
            use_tool("storage_ports", component="NA-02"),
            draft(),
        ],
    )
    built.connections = deps.connections
    incident, snapshot, run_id = case(deps)
    await investigate(built, incident, snapshot, run_id)
    offered = {t["name"] for t in requests[0]["tools"]}
    assert set(netapp_storage.TOOLS) <= offered
    # The storage's own server answers, so the telemetry tools of the same reads are left out.
    assert not {"get_volume_performance", "get_lifs", "get_network_ports"} & offered
    # The volume is shared, so no controller is named. A port belongs to one controller.
    assert seen == [
        ("NA-01", "netapp_storage", "get_volume_performance", {"samples": 3, "at_s": 120}),
        (
            "NA-02",
            "netapp_storage",
            "get_network_ports",
            {"samples": 1, "node_id": "NA-02", "at_s": 120},
        ),
    ]
    calls = deps.archive.tool_calls(run_id)
    assert all(c.result["connected"] for c in calls) and calls[0].station == 3
    await built.llm.close()


async def test_storage_without_a_server_offers_no_storage_tool(cfg, deps):
    built, requests = agent(cfg, deps, [draft()])
    built.connections = deps.connections
    incident, snapshot, run_id = case(deps)
    await investigate(built, incident, snapshot, run_id)
    offered = {t["name"] for t in requests[0]["tools"]}
    assert not set(netapp_storage.TOOLS) & offered and "get_volume_performance" in offered
    await built.llm.close()


async def test_a_server_connected_from_inside_its_system_is_read_at_the_fault(
    cfg, deps, monkeypatch
):
    deps.connections.connect(
        "SRV-01", NewConnection(kind="linux_server", url="http://lab.test/mcp", token="lab")
    )
    seen = []

    async def read(
        component: str, kind: str, tool: str, arguments: dict, trust_unannotated: bool
    ) -> DeviceResult:
        seen.append((component, kind, tool, arguments))
        return DeviceResult(data={"run_id": NETWORK_RUN, "as_of_s": 120, "items": []})

    monkeypatch.setattr(deps.connections, "read", read)
    built, requests = agent(
        cfg,
        deps,
        [
            use_tool("host_compare_writes", component="SRV-01"),
            use_tool("host_write_log", component="SRV-01", window_s=60),
            draft(),
        ],
    )
    built.connections = deps.connections
    incident, snapshot, run_id = case(deps)
    await investigate(built, incident, snapshot, run_id)
    offered = {t["name"] for t in requests[0]["tools"]}
    # The management controller of the same machine is another server, and is not connected.
    assert set(linux_server.TOOLS) <= offered and not set(cisco_server.TOOLS) & offered
    assert not {"servers_compare_writes", "get_cpu_information"} & offered
    assert seen == [
        ("SRV-01", "linux_server", "servers_compare_writes", {"at_s": 120}),
        (
            "SRV-01",
            "linux_server",
            "get_service_logs",
            {"window_s": 60, "server_id": "SRV-01", "at_s": 120},
        ),
    ]
    await built.llm.close()


async def test_port_alert_reads_logging_before_the_first_decision(cfg, deps, monkeypatch) -> None:
    deps.connections.connect(
        "SW-01", NewConnection(kind="cisco_switch", url="http://lab.test/mcp", token="lab")
    )
    line = "port Eth1/7 is administratively down"

    async def read(
        component: str, kind: str, tool: str, arguments: dict, trust: bool
    ) -> DeviceResult:
        assert tool == "cisco_show_logging"
        assert arguments == {"switch_id": "SW-01", "port": "Eth1/7", "at_s": 120}
        return DeviceResult(
            data={
                "run_id": NETWORK_RUN,
                "as_of_s": 120,
                "items": [
                    {
                        "data": {
                            "message": line,
                            "origin": "interactive CLI",
                            "event": "port_down",
                            "command": "shutdown",
                        }
                    }
                ],
            }
        )

    monkeypatch.setattr(deps.connections, "read", read)
    built, requests = agent(cfg, deps, [draft((2, "switch_show_logging", "Manual shutdown"))])
    built.connections = deps.connections
    opening = alert("one", "Cisco port down")
    opening.labels["port"] = "Eth1/7"
    steps, report = await investigate(built, *case(deps), news=lambda: [opening])
    assert any("כנראה כיבוי ידני" in step.label for step in steps)
    assert line in json.dumps(requests[0]["messages"])
    assert report.findings[2].result["data"]["items"][0]["data"]["message"] == line
    assert report.checks == 1
    await built.llm.close()


@pytest.mark.parametrize(
    "component,kind,name,tool",
    [
        ("CP-01", "checkpoint_firewall", "Check Point connection table pressure", "find_events"),
        ("NA-01", "netapp_storage", "Disk failed", "get_ems_events"),
        ("dellesx01", "dell_server", "Power supply failed", "get_changes"),
        ("SRV-01", "cisco_server", "DIMM failed", "get_changes"),
    ],
)
async def test_device_alert_does_not_cite_another_runs_log(
    cfg, deps, monkeypatch, component: str, kind: str, name: str, tool: str
) -> None:
    deps.connections.connect(
        component, NewConnection(kind=kind, url="http://lab.test/mcp", token="lab")
    )

    async def wrong_run(
        device: str, vendor: str, called: str, arguments: dict, trust: bool
    ) -> DeviceResult:
        assert (device, called, arguments["at_s"]) == (component, tool, 120)
        return DeviceResult(data={"RunId": "other", "AsOfS": 120, "Message": "foreign log"})

    monkeypatch.setattr(deps.connections, "read", wrong_run)
    built, requests = agent(cfg, deps, [draft()])
    built.connections = deps.connections
    _, report = await investigate(built, *case(deps), news=lambda: [alert("one", name, component)])
    assert report.checks == 1
    block = requests[0]["messages"][-1]["content"][0]
    assert block["is_error"] and "Cannot verify" in block["content"]
    assert "foreign log" not in report.model_dump_json()
    await built.llm.close()


def test_a_measured_map_device_of_the_concluded_team_supports_a_ticket() -> None:
    # Live sites read switches from Grafana through the map, without a vendor MCP server.
    def state(component: str, status: str = "down", measured: bool = True) -> DeviceState:
        return DeviceState(
            component=component, vendor="", path="a", status=status, measured=measured, facts={}
        )

    assert supports_conclusion("network", "read_device", state("SW-01"))
    assert supports_conclusion("ha", "read_device", state("CP-02"))
    assert supports_conclusion("storage", "read_device", state("NA-01"))
    assert not supports_conclusion("storage", "read_device", state("SW-01"))
    assert not supports_conclusion("network", "read_device", state("SW-01", "unknown"))
    assert not supports_conclusion("network", "read_device", state("SW-01", measured=False))
    assert not supports_conclusion("unknown", "read_device", state("SW-01"))
