"""The screen replays an investigation only when its stored measurements cover the replay."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.modules.incidents.replay import replayable


def investigated(client, incident_id: str) -> dict:
    client.post("/api/investigations", json={"incident_id": incident_id})
    return client.get(f"/api/incidents/{incident_id}/report").json()


@pytest.mark.parametrize("incident_id", ["INC-0043", "INC-0044", "INC-0045"])
def test_a_recorded_fault_with_every_moment_can_be_replayed(cfg, incident_id):
    # INC-0044 is a gateway failover: it has no warning moment, and needs none.
    with TestClient(create_app(cfg)) as client:
        assert investigated(client, incident_id)["replayable"] is True


@pytest.mark.parametrize(
    "change",
    [
        {"missing": ["NA-01"]},
        # The impact moment points at a time that has no sample.
        {"marks": {"baseline_s": 0, "warning_s": 90, "impact_s": 125, "recovery_s": 210}},
        {"marks": {"baseline_s": 0, "impact_s": 120, "recovery_s": 210}},
    ],
)
def test_without_full_measurements_there_is_no_replay(cfg, change):
    with TestClient(create_app(cfg)) as client:
        deps = client.app.state.services
        measure = deps.integrations.snapshot

        async def partial(case):
            snapshot = await measure(case)
            update = dict(change)
            if "marks" in update:
                update["marks"] = snapshot.marks.model_validate(update["marks"])
            return snapshot.model_copy(update=update)

        deps.integrations.snapshot = partial
        assert investigated(client, "INC-0043")["replayable"] is False


@pytest.mark.anyio
async def test_an_unknown_fault_has_no_replay(cfg):
    with TestClient(create_app(cfg)) as client:
        deps = client.app.state.services
        snapshot = await deps.integrations.snapshot(deps.incidents.get("INC-0043"))
        assert replayable("network", snapshot)
        assert not replayable("unknown", snapshot)
