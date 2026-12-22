"""Live measurements read from the metrics of a datacenter's Grafana."""

import re
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest
from fakes import answer, scripted_llm, use_tool
from fastapi.testclient import TestClient

from app.contracts.connections import MonitoringServer
from app.core.errors import Unavailable
from app.main import create_app
from app.modules.agent.investigator import TELEMETRY_TOOLS, LLMAgent
from app.modules.integrations.metrics import MetricSource

pytestmark = pytest.mark.anyio

RUN = "run-7"
# The run before it ended when RUN began, and its metrics stay visible for a while.
OLD = "run-6"
# The run began at STARTED. The write on path A is slow for a moment, at FAULT, between two
# samples. The first sample after it is at IMPACT.
STARTED = 1_800_000_000
FAULT = STARTED + 600
OPENED = FAULT + 40
IMPACT = FAULT + 10
LIVED = {OLD: (STARTED - 3600, STARTED + 900), RUN: (STARTED, STARTED + 86400)}


def lab(at: int, run: str = RUN) -> dict[str, list[tuple[dict, float]]]:
    """Every series of the lab at one moment, with the lab's own component names."""
    # Each sample holds the slowest write of the 30 seconds before it.
    slow = at - 30 < FAULT <= at and run == RUN
    errors = 836 if at >= FAULT and run == RUN else 656
    storage = {"device_type": "switch", "purpose": "Data", "peer_port": "e2a"}
    return {
        "relay_run_active": [({"component": "SW-01"}, 1)],
        "relay_write_ms": [
            ({"component": "ciscowin01", "service_path": "files-a"}, 240 if slow else 5),
            ({"component": "ciscowin02", "service_path": "files-b"}, 5),
        ],
        "relay_cpu_percent": [
            ({"component": "ciscowin01", "device_type": "server"}, 32),
            ({"component": "ciscowin02", "device_type": "server"}, 28),
        ],
        "relay_crc_errors": [
            ({"component": "SW-01", "device_type": "switch", "port": "Eth1/7"}, errors),
            ({"component": "SW-01", "device_type": "switch", "port": "Eth1/1"}, 0),
            ({"component": "SW-02", "device_type": "switch", "port": "Eth1/7"}, 18),
        ],
        "relay_port_up": [
            ({**storage, "component": "SW-01", "port": "Eth1/7", "peer": "netapp1"}, 1),
            ({**storage, "component": "SW-02", "port": "Eth1/7", "peer": "netapp2"}, 1),
            ({"device_type": "switch", "component": "SW-01", "port": "Eth1/1", "peer": "CP-01"}, 1),
        ],
        "relay_device_up": [
            ({"component": "CP-01", "device_type": "firewall"}, 1),
            ({"component": "CP-02", "device_type": "firewall"}, 1),
            ({"component": "netapp1", "device_type": "netapp"}, 1),
            ({"component": "netapp2", "device_type": "netapp"}, 1),
        ],
        "relay_sync_up": [({"component": "CP-01"}, 1)],
    }


def prometheus(request: httpx.Request) -> httpx.Response:
    """Answers the instant and range queries of one metric, as Grafana's proxy does."""
    query = request.url.params["query"]
    if request.url.path.startswith("/api/datasources/proxy/uid/logs/loki/api/v1/"):
        # The simulator's own clock, which runs twice as fast as real time.
        assert RUN in query and "unwrap t_s" in query
        start, end, step = (int(request.url.params[k]) for k in ("start", "end", "step"))
        ticks = [[at, str(2 * (at - STARTED))] for at in range(start, end + 1, step)]
        result = [{"metric": {}, "values": ticks}]
        return httpx.Response(200, json={"status": "success", "data": {"result": result}})
    assert request.url.path.startswith("/api/datasources/proxy/uid/prom/api/v1/")
    metric = re.search(r"relay_\w+", query).group()
    runs = [run for run in LIVED if run in query] or list(LIVED)
    if request.url.path.endswith("/query"):
        start = end = int(float(request.url.params["time"]))
        step = 1
    else:
        start, end, step = (int(request.url.params[k]) for k in ("start", "end", "step"))
    series: dict[str, dict] = {}
    for run in runs:
        for at in range(max(start, LIVED[run][0]), min(end, LIVED[run][1]) + 1, step):
            for labels, value in lab(at, run)[metric]:
                found = {"run_id": run} if query.startswith("count by") else labels
                row = series.setdefault(
                    run + str(found),
                    {"metric": {"job": "relay-simulations", "run_id": run, **found}, "points": {}},
                )
                row["points"][at] = str(value)
    rows = []
    for row in series.values():
        points = [[at, value] for at, value in row["points"].items()]
        if request.url.path.endswith("/query"):
            rows.append({"metric": row["metric"], "value": points[0]})
        else:
            rows.append({"metric": row["metric"], "values": points})
    return httpx.Response(200, json={"status": "success", "data": {"result": rows}})


class Clients:
    """Stands in for the Grafana clients. Every URL reaches the same handler."""

    def __init__(self, handler=prometheus):
        self.handler = handler

    def get(self, url):
        return httpx.AsyncClient(base_url=url, transport=httpx.MockTransport(self.handler))

    async def close(self):
        pass


class Monitoring:
    def __init__(self, loki_uid=None):
        self.loki_uid = loki_uid

    def monitoring(self):
        return [
            MonitoringServer(
                url="http://grafana.test",
                prometheus_uid="prom",
                loki_uid=self.loki_uid,
                datacenter_id="DC-01",
                token_set=False,
            )
        ]


def incident(site="DC-01"):
    opened = datetime.fromtimestamp(OPENED, UTC).isoformat()
    return SimpleNamespace(datacenter_id=site, opened_at=opened)


def source(handler=prometheus, loki_uid=None):
    # Long after the fault: the samples must still be those of the incident's own time.
    monitoring = Monitoring(loki_uid)
    return MetricSource(monitoring, lambda: Clients(handler), now=lambda: OPENED + 7200)


async def test_the_fault_is_read_at_the_time_the_incident_opened():
    snapshot = await source().snapshot(incident())
    assert snapshot.mode == "live" and snapshot.telemetry_run_id == RUN
    assert snapshot.marks.impact_s == IMPACT - STARTED
    point = next(s for s in snapshot.samples if s.t_s == snapshot.marks.impact_s)
    assert (point.probe_a_ms, point.probe_b_ms, point.cpu_pct) == (240, 5, 32)
    assert point.observed_at == "2027-01-15T08:10:10Z"
    # Each total is the sum of the switch's ports. The lab's server names become Relay's.
    assert (point.sw01_crc, point.sw02_crc, point.sync) == (836, 18, "in_sync")
    assert snapshot.hosts == {
        "SRV-01": {"write_ms": 240, "cpu_pct": 32},
        "SRV-02": {"write_ms": 5, "cpu_pct": 28},
    }
    assert snapshot.gateway == {"CP-01": "up", "CP-02": "up", "sync": "in_sync"}
    first = snapshot.lldp[0]
    assert (first["local"], first["port"], first["neighbor"]) == ("SW-01", "Eth1/7", "NA-01")
    assert first["oper"] == "up" and first["crc_delta"] == 180


async def test_the_run_that_began_last_is_read_while_the_one_before_lingers():
    # The incident opens while the previous run is still visible. Its values show no fault.
    snapshot = await source().snapshot(incident())
    assert snapshot.telemetry_run_id == RUN
    assert max(s.probe_a_ms for s in snapshot.samples) == 240


async def test_samples_carry_the_simulators_own_second_when_its_logs_are_read():
    # Device tools are asked for the second of the fault, on the simulator's clock.
    snapshot = await source(loki_uid="logs").snapshot(incident())
    assert snapshot.marks.impact_s == 2 * (IMPACT - STARTED)
    point = next(s for s in snapshot.samples if s.t_s == snapshot.marks.impact_s)
    assert point.probe_a_ms == 240 and point.observed_at == "2027-01-15T08:10:10Z"


async def test_a_fault_seconds_before_the_investigation_is_in_the_newest_sample():
    # The alert opens the incident right after the slow write, and the review starts at once.
    early = MetricSource(Monitoring(), Clients, now=lambda: FAULT + 7)
    snapshot = await early.snapshot(incident())
    assert snapshot.samples[-1].probe_a_ms == 240
    assert snapshot.marks.impact_s == snapshot.samples[-1].t_s == FAULT + 7 - STARTED


async def test_what_the_metrics_do_not_hold_is_not_measured():
    snapshot = await source().snapshot(incident())
    assert snapshot.missing == ["NA-01", "NA-02"]
    assert all(s.volume_ms is None and s.local_wait_ms is None for s in snapshot.samples)


async def test_a_silent_grafana_is_unavailable_and_never_a_value():
    def refuse(request):
        return httpx.Response(502, text="secret upstream detail")

    with pytest.raises(Unavailable) as failure:
        await source(refuse).snapshot(incident())
    assert "secret" not in str(failure.value)


def test_a_datacenter_with_grafana_metrics_needs_no_telemetry_service(cfg):
    # The lab simulator may already be listening on the default port.
    live = cfg.model_copy(
        update={"measurements": "live", "telemetry_url": "http://127.0.0.1:0/mcp"}
    )
    with TestClient(create_app(live)) as client:
        ready = {c["name"]: c for c in client.get("/api/readiness").json()}
        assert ready["telemetry"]["ok"] is False
        saved = client.put(
            "/api/monitoring/DC-01", json={"url": "http://grafana.test", "prometheus_uid": "prom"}
        )
        assert saved.status_code == 200
        measured = client.app.state.services.integrations
        measured.metrics.clients = Clients
        measured.metrics.now = lambda: OPENED
        ready = {c["name"]: c for c in client.get("/api/readiness").json()}
        assert ready["telemetry"]["ok"] is True and RUN in ready["telemetry"]["detail"]
        # Another datacenter still reads the telemetry service.
        assert measured.from_telemetry(incident("DC-02")) is True
        assert measured.from_telemetry(incident("DC-01")) is False


@pytest.mark.demo
async def test_the_model_reads_the_stored_metrics_and_is_not_told_nothing_was_measured(cfg):
    with TestClient(create_app(cfg)) as client:
        deps = client.app.state.services
        case = deps.incidents.get("INC-0043")
        run, _ = deps.incidents.start(case)
        snapshot = await source().snapshot(incident())
        llm, requests = scripted_llm(
            cfg,
            [
                use_tool("read_samples"),
                answer(
                    {
                        "classification": "network",
                        "recommendation": "Inspect the link",
                        "findings": [
                            {
                                "station": 0,
                                "title": "Path A was slow",
                                "text": "Path A was slow.",
                                "tool": "read_samples",
                                "question": "What next?",
                                "answer": "Check the link.",
                            }
                        ],
                    }
                ),
            ],
        )
        measured = SimpleNamespace(from_telemetry=lambda incident: False, list=lambda: [])
        built = LLMAgent(
            cfg,
            deps.knowledge,
            deps.telemetry,
            llm,
            deps.incidents,
            deps.archive,
            integrations=measured,
        )
        updates = [u async for u in built.investigate(case, snapshot, news=None, run_id=run.id)]
    report = updates[-1]
    offered = {tool["name"] for tool in requests[0]["tools"]}
    assert "read_samples" in offered and not offered & set(TELEMETRY_TOOLS)
    opening = requests[0]["messages"][0]["content"]
    assert "monitoring metrics" in opening and "unreachable" not in opening
    assert report.status == "complete" and report.findings[0].tool == "read_samples"
    assert not any("unreachable" in line for line in report.missing)
