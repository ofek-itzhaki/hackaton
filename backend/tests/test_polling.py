import asyncio
from datetime import UTC, datetime

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import create_app
from app.modules.incidents.models import poll_positions
from app.modules.incidents.polling import poll_alerts, poll_once
from app.modules.integrations.grafana import read_changes


def sample(number: int, at: int, state: str, device: str = "SRV-01") -> dict:
    return {
        "id": number,
        "time": at,
        "alertUID": "rule-" + device,
        "alertName": "Write delay",
        "tags": [
            "project:relay",
            "component:" + device,
            "severity:critical",
            "port:eth:1",
            "incident_id:INC-0043",
        ],
        "newState": state,
        "prevState": "Normal" if state == "Alerting" else "Alerting",
    }


@pytest.mark.demo
@pytest.mark.anyio
async def test_short_fault_replay_and_restart(cfg) -> None:
    start = int(datetime.now(UTC).timestamp() * 1000)
    data = [sample(2, start - 2000, "Normal"), sample(1, start - 9000, "Alerting")]
    seen = []

    def respond(request: httpx.Request) -> httpx.Response:
        params = request.url.params
        assert params["tags"] == "project:relay" and params["type"] == "alert"
        seen.append(int(params["from"]))
        return httpx.Response(200, json=data)

    async with httpx.AsyncClient(
        base_url="http://grafana", transport=httpx.MockTransport(respond)
    ) as client:
        with TestClient(create_app(cfg)) as api:
            state = api.app.state
            (run,) = await poll_once(
                client, state.db, state.services.incidents, read_changes, start
            )
            assert run.incident_id == "INC-0046"
            assert (
                await poll_once(
                    client, state.db, state.services.incidents, read_changes, start + 10000
                )
                == []
            )
            rows = api.get("/api/alerts").json()
            assert sorted(row["annotation_id"] for row in rows) == [1, 2]
            assert rows[0]["starts_at"] == rows[1]["starts_at"]
            assert rows[0]["labels"]["port"] == "eth:1"
            active = api.get("/api/incidents/INC-0046/alerts").json()
            assert len(active) == 1 and active[0]["status"] == "resolved"
            assert api.get("/api/incidents/INC-0046").json()["status"] == "open"
        with TestClient(create_app(cfg)) as api:
            state = api.app.state
            await poll_once(
                client, state.db, state.services.incidents, read_changes, start + 200000
            )
            assert seen[-1] == start + 10000 - 60000
            assert len(api.get("/api/alerts").json()) == 2
            assert len(api.get("/api/incidents/INC-0046/runs").json()) == 1


@pytest.mark.anyio
async def test_outage_does_not_advance_the_cursor(cfg) -> None:
    now = 1800000000000

    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    with TestClient(create_app(cfg)) as api:
        state = api.app.state
        async with httpx.AsyncClient(
            base_url="http://grafana", transport=httpx.MockTransport(respond)
        ) as client:
            for at in (now, now + 100000):
                with pytest.raises(httpx.HTTPStatusError):
                    await poll_once(client, state.db, state.services.incidents, read_changes, at)
        with state.db.connect() as c:
            assert c.scalar(select(poll_positions.c.through_ms)) == now - 60000
        assert api.get("/api/alerts").json() == []


@pytest.mark.anyio
async def test_full_windows_are_split_and_other_projects_are_ignored() -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        start = int(request.url.params["from"])
        end = int(request.url.params["to"])
        rows = [sample(i, i, "Alerting") for i in range(start, end + 1)]
        rows.append({**sample(0, 0, "Normal"), "tags": ["project:other"]})
        return httpx.Response(200, json=rows[::-1][:1000])

    async with httpx.AsyncClient(
        base_url="http://grafana", transport=httpx.MockTransport(respond)
    ) as client:
        result = await read_changes(client, 1, 1111)
        assert [item.annotation_id for item in result] == list(range(1, 1112))


@pytest.mark.anyio
async def test_backfill_groups_by_event_time(cfg) -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json=[sample(1, 1000, "Alerting"), sample(2, 4000000, "Alerting")]
        )

    async with httpx.AsyncClient(
        base_url="http://grafana", transport=httpx.MockTransport(respond)
    ) as client:
        changes = await read_changes(client, 0, 4000001)
        with TestClient(create_app(cfg)) as api:
            assert len(api.app.state.services.incidents.receive(list(changes))) == 2
            api.put("/api/monitoring/DC-01", json={"url": "http://grafana"}).raise_for_status()
            api.app.state.settings.grafana_polling = True
            assert (
                api.post(
                    "/api/webhooks/grafana", json={"alerts": [changes[0].model_dump()]}
                ).status_code
                == 409
            )


@pytest.mark.anyio
async def test_polls_the_grafana_saved_in_monitoring(cfg) -> None:
    """Devices → Monitoring decides which Grafana is read, also after Relay started."""
    polled = []

    async def read(client, start, end):
        polled.append(str(client.base_url))
        return []

    live = cfg.model_copy(update={"grafana_polling": True, "grafana_poll_seconds": 1})
    with TestClient(create_app(cfg)) as api:
        deps = api.app.state.services
        async with poll_alerts(live, api.app.state.db, deps, read):
            await asyncio.sleep(0.2)
            assert polled == []
            server = {"url": "http://grafana.lab:3000", "loki_uid": "loki"}
            saved = api.put("/api/monitoring/DC-01", json=server)
            assert saved.status_code == 200 and saved.json()["mcp_url"] is None
            api.put("/api/monitoring/DC-02", json=server).raise_for_status()
            for _ in range(30):
                if polled:
                    break
                await asyncio.sleep(0.1)
        # Two datacenters on one Grafana poll it once.
        assert set(polled) == {"http://grafana.lab:3000"}
        assert len(polled) == 1
        assert [s.model_dump() for s in deps.connections.grafana_sources()] == [server]
