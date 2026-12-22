"""Live measurements, from the telemetry client to the screens."""

import pytest
from fakes import recorded_telemetry
from fastapi.testclient import TestClient

from app.contracts.incidents import Incident
from app.contracts.integrations import Sample
from app.core.errors import Unavailable
from app.core.samples import new_errors
from app.core.telemetry import Telemetry, TelemetryError, TelemetryReset
from app.main import create_app
from app.modules.integrations.live import CONNECTORS, LiveIntegrations, find_marks

pytestmark = pytest.mark.anyio


@pytest.mark.parametrize("component", ["CP-02", "NA-01"])
async def test_targeted_live_measurements(component: str) -> None:
    from copy import deepcopy

    reader = recorded_telemetry("ha")
    reader.answers = deepcopy(reader.answers)
    if component == "NA-01":
        for (tool, _), result in reader.answers.items():
            if tool == "get_volume_performance" and result["as_of_s"] == 30:
                for item in result["items"]:
                    if item["kind"] == "volume":
                        item["data"]["write_latency_ms"] = 125
    incident = Incident(
        id="INC-1000",
        datacenter_id="DC-01",
        scenario="unknown",
        title="Alert",
        severity="critical",
        status="open",
        opened_at="2026-01-01T00:00:00Z",
        component=component,
    )
    snapshot = await LiveIntegrations(reader).snapshot(incident)
    assert snapshot.marks.impact_s == 30
    assert component not in snapshot.missing
    if component == "NA-01":
        assert snapshot.samples[1].volume_ms == 125
        assert snapshot.interfaces[0]["lif"] == "lif-a"
    else:
        assert snapshot.gateway["CP-02"] == "down"


class Broken:
    def __init__(self, error):
        self.source = CONNECTORS[1].source
        self.error = error

    async def read(self, telemetry, at_s):
        raise self.error


@pytest.fixture
def live(cfg):
    """A client whose measurements come from one fault. Its name never reaches the app."""

    def start(case):
        # These screen tests investigate the recorded example with live measurements.
        with TestClient(create_app(cfg)):
            pass
        client = TestClient(create_app(cfg.model_copy(update={"measurements": "live"})))
        client.__enter__()
        started.append(client)
        client.app.state.services.integrations.telemetry = recorded_telemetry(case)
        return client

    started = []
    yield start
    for client in started:
        client.__exit__(None, None, None)


@pytest.mark.parametrize(
    ("case", "marks"),
    [
        ("network", [0, 90, 120, 210]),
        ("server", [0, 90, 120, 210]),
        ("port", [0, None, 30, 210]),
        # Gateways are not connected yet, so this fault is not visible.
        ("ha", [0, None, None, None]),
    ],
)
async def test_the_fault_is_found_in_the_measurements(case, marks):
    snapshot = await LiveIntegrations(recorded_telemetry(case)).snapshot(None)
    assert list(snapshot.marks.model_dump().values()) == marks
    assert [s.t_s for s in snapshot.samples] == list(range(0, 211, 30))
    assert snapshot.missing == ["CP-01", "CP-02", "NA-01", "NA-02"]
    assert snapshot.samples[0].volume_ms is None


@pytest.mark.demo
@pytest.mark.parametrize(
    ("case", "network", "decision", "status"),
    [
        ("network", "SW-01 logged 180 CRC errors in 30 seconds", "Inspect the link", "errors"),
        ("server", "SRV-01 waited 235 ms", "Check the server first", "healthy"),
        ("port", "SW-01 reports Eth1/7 down", "Check the port remotely", "down"),
        ("ha", "No new CRC errors on either switch", "Complete the missing checks", "healthy"),
    ],
)
def test_a_live_fault_reaches_the_screens(live, case, network, decision, status):
    client = live(case)
    root = "/api/incidents/INC-0043"
    client.post("/api/investigations", json={"incident_id": "INC-0043"})
    report = client.get(root + "/report").json()
    titles = [f["title"] for f in report["findings"]]
    assert network in report["findings"][2]["text"]
    assert decision in titles[4]
    assert (titles[0] == "A storage link is down") == (case == "port")
    assert titles[1] == "Gateways were not checked"
    assert titles[3] == "Storage was not checked"
    assert report["status"] == "partial" and report["confirmed_cause"] is None
    assert client.get(root + "/snapshot").json()["mode"] == "live"
    devices = client.get("/api/topology?incident_id=INC-0043").json()["devices"]
    states = {d["id"]: d["status"] for d in devices}
    assert len(states) == 18 and states["SW-01"] == status
    assert states["CP-01"] == states["NA-01"] == "unknown"
    ask = {"incident_id": "INC-0043", "question": "Is the storage slow?", "at_s": 120}
    assert client.post("/api/chat", json=ask).status_code == 200


@pytest.mark.demo
def test_an_incident_opens_before_anything_was_measured(live):
    client = live("network")

    def fail(*_):
        raise AssertionError("Opening a page must not read telemetry")

    client.app.state.services.integrations.telemetry.session = fail
    root = "/api/incidents/INC-0043"
    report = client.get(root + "/report").json()
    assert report["status"] == "pending" and report["findings"] == []
    assert client.get(root + "/snapshot").json()["samples"] == []
    devices = client.get("/api/topology?incident_id=INC-0043").json()["devices"]
    assert {d["status"] for d in devices} == {"unknown"}
    answer = client.post("/api/chat", json={"incident_id": "INC-0043", "question": "Why?"})
    assert "not investigated yet" in answer.json()["ans"]


async def test_one_silent_system_does_not_stop_the_others():
    quiet = Broken(TelemetryError("no answer"))
    integrations = LiveIntegrations(recorded_telemetry("network"), [CONNECTORS[0], quiet])
    snapshot = await integrations.snapshot(None)
    assert snapshot.marks.impact_s == 120
    assert {"SW-01", "SW-02"} < set(snapshot.missing)
    assert snapshot.samples[4].sw01_crc is None


async def test_two_runs_are_never_merged():
    reset = Broken(TelemetryReset("reset"))
    with pytest.raises(TelemetryReset):
        await LiveIntegrations(recorded_telemetry("network"), [reset]).snapshot(None)


async def test_no_telemetry_is_an_expected_failure():
    with pytest.raises(Unavailable):
        await LiveIntegrations(Telemetry("http://127.0.0.1:9/mcp", 1)).snapshot(None)


def sample(t_s, write=5, crc=0):
    names = Sample.model_fields.keys() - {"t_s", "observed_at"}
    values = {**dict.fromkeys(names), "probe_a_ms": write, "probe_b_ms": 5, "sw01_crc": crc}
    return Sample(t_s=t_s, observed_at="", **values)


def test_one_good_sample_is_not_a_recovery():
    rows = [sample(0), sample(30, 240), sample(60), sample(90, 220), sample(120), sample(150)]
    assert find_marks(rows).recovery_s is None
    assert find_marks([*rows, sample(180)]).recovery_s == 180
    # A sample without a measurement is not a healthy one.
    assert find_marks([*rows, sample(180, None)]).recovery_s is None


def test_a_reset_counter_is_not_a_number_of_errors():
    rows = [sample(0, crc=600), sample(30, crc=3)]
    assert new_errors(rows, rows[1], "SW-01") is None
    assert new_errors(rows, rows[0], "SW-01") is None
