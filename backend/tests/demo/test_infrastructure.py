import asyncio

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.modules.integrations.logs import read_logs

pytestmark = pytest.mark.demo


@pytest.fixture
def client(cfg):
    with TestClient(create_app(cfg)) as c:
        yield c


def ask(client, question):
    r = client.post("/api/chat/infrastructure", json={"question": question})
    assert r.status_code == 200
    answer = r.json()
    logs = next((s["result"]["entries"] for s in answer["sources"] if s["title"] == "Logs"), [])
    return answer["ans"], logs


def test_logs_cover_every_datacenter_newest_first(client):
    logs = client.get("/api/logs").json()
    assert {e["datacenter_id"] for e in logs} == {"DC-01", "DC-02"}
    times = [e["observed_at"] for e in logs]
    assert times == sorted(times, reverse=True)
    assert any("180 new CRC errors" in e["message"] for e in logs if e["device"] == "SW-01")


def test_questions_filter_by_device_family_place_and_level(client):
    assert {e["device"] for e in ask(client, "What happened on SW-01?")[1]} == {"SW-01"}
    assert {e["device"] for e in ask(client, "מה קרה בשערים של gateway")[1]} == {"CP-02"}
    # A Hebrew prefix can touch the identifier.
    assert {e["device"] for e in ask(client, "מה קרה בSW-01?")[1]} == {"SW-01"}
    _, errors = ask(client, "Any errors in DC-02?")
    assert errors
    assert {e["datacenter_id"] for e in errors} == {"DC-02"}
    assert "info" not in {e["level"] for e in errors}


def test_missing_logs_are_reported_as_missing(client):
    answer, logs = ask(client, "Is NA-01 healthy?")
    assert logs == []
    assert answer.startswith("No matching log entries")
    assert client.post("/api/chat/infrastructure", json={"question": " "}).status_code == 422


def test_a_missing_measurement_is_not_a_change(client):
    deps = client.app.state.services
    incident = deps.incidents.get("INC-0043")
    snapshot = asyncio.run(deps.integrations.snapshot(incident))
    blank = {
        name: None for name in ("probe_a_ms", "probe_b_ms", "volume_ms", "sw01_crc", "sw02_crc")
    } | {"local_wait_ms": None, "sync": None, "CP-01": None, "CP-02": None}
    first = snapshot.samples[0]
    gap = first.model_copy(update=blank)
    assert read_logs(incident, snapshot.model_copy(update={"samples": [first, gap, first]})) == []
