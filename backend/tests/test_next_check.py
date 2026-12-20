import asyncio

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.modules.agent import next_check


@pytest.fixture
def client(cfg):
    with TestClient(create_app(cfg)) as api:
        yield api


@pytest.mark.parametrize(
    ("case", "label", "answer"),
    [
        ("INC-0043", "Compare optical readings", "7.2 dB weaker"),
        ("INC-0044", "Check CP-02 again", "in standby and in sync"),
        ("INC-0045", "Check the load on SRV-01", "32% CPU"),
    ],
)
def test_the_report_names_a_check_that_can_run(client, case, label, answer):
    root = "/api/incidents/" + case
    assert client.get(root + "/report").json()["next_check"]["label"] == label
    done = client.post(root + "/next-check").json()
    assert answer in done["ans"]
    assert len(done["sources"]) == 1


def test_mock_optics_say_that_they_are_simulated(client):
    done = client.post("/api/incidents/INC-0043/next-check").json()
    assert done["ans"].startswith("Simulated reading")
    assert done["sources"][0]["result"]["simulated"] is True
    assert "unconfirmed" in done["ans"]


@pytest.mark.parametrize("check", [next_check.STANDBY, next_check.LOAD])
def test_a_missing_measurement_is_not_healthy(client, check):
    deps = client.app.state.services
    snapshot = asyncio.run(deps.integrations.snapshot(deps.incidents.get("INC-0043")))
    blank = {"CP-02": None, "sync": None, "cpu_pct": None, "local_wait_ms": None}
    snapshot.samples[-1] = snapshot.samples[-1].model_copy(update=blank)
    assert "not measured" in next_check.run(check, snapshot).ans


def test_unknown_incident(client):
    assert client.post("/api/incidents/missing/next-check").status_code == 404
