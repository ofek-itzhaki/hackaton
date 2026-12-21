import json

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.llm import Choice, LLMError
from app.main import create_app
from app.modules.integrations import log_events as events
from app.modules.integrations.models import log_cursors


def line(**overrides):
    return json.dumps(
        {
            "schema": "relay.v1",
            "simulated": True,
            "run_id": "test1",
            "observed_at": "2026-12-21T11:01:18Z",
            "source": "cisco",
            "component": "SW-01",
            "kind": "anomaly",
            "data": {
                "metric": "crc_delta",
                "state": "open",
                "value": 41,
                "message": "untrusted raw text",
                "scenario": "answer",
            },
            **overrides,
        }
    )


def streams(values):
    return httpx.Response(
        200,
        json={
            "status": "success",
            "data": {"resultType": "streams", "result": [{"values": values}]},
        },
    )


@pytest.mark.anyio
async def test_restart_replay_and_classification(cfg):
    def handler(request):
        assert request.url.path == "/api/datasources/proxy/uid/loki/loki/api/v1/query_range"
        assert 'service_name="relay-simulations"' in request.url.params["query"]
        return streams(
            [
                ["1000000000", line()],
                ["1000000001", line()],
                ["1000000002", line(run_id="test2")],
                ["1000000003", line(simulated=False)],
                ["1000000004", line(kind="host")],
                ["1000000005", "not json"],
            ]
        )

    class Model:
        def classify(self, state, instructions, criteria):
            assert state == {
                "component": "SW-01",
                "source": "cisco",
                "kind": "anomaly",
                "details": {"metric": "crc_delta", "state": "open", "value": 41},
            }
            return Choice(type="choice", choice="network", confidence=0.98)

    async with httpx.AsyncClient(
        base_url="http://grafana", transport=httpx.MockTransport(handler)
    ) as client:
        with TestClient(create_app(cfg)) as api:
            db = api.app.state.db
            await events.collect(client, db, "loki", 5000)
            assert len(api.get("/api/log-events").json()) == 2
            assert events.classify_next(db, Model(), 5000)
            assert events.classify_next(db, Model(), 5000)
        with TestClient(create_app(cfg)) as api:
            db = api.app.state.db
            await events.collect(client, db, "loki", 8000)
            assert not events.classify_next(db, Model(), 8000)
            rows = api.get("/api/log-events?telemetry_run_id=test1").json()
            assert len(rows) == 1
            assert rows[0]["category"] == "network" and rows[0]["confidence"] == 0.98
            assert rows[0]["attempts"] == 1 and rows[0]["status"] == "classified"
            assert api.get("/api/log-events?limit=0").status_code == 422


@pytest.mark.anyio
async def test_outage_and_backoff(cfg):
    class Offline:
        def classify(self, *args):
            raise LLMError("Unavailable")

    requests = []

    def handler(request):
        requests.append(request.url.params["start"])
        if len(requests) == 1:
            return httpx.Response(503)
        return streams([["1000000000", line()]])

    with TestClient(create_app(cfg)) as api:
        db = api.app.state.db
        async with httpx.AsyncClient(
            base_url="http://grafana", transport=httpx.MockTransport(handler)
        ) as client:
            with pytest.raises(httpx.HTTPStatusError):
                await events.collect(client, db, "loki", 4000000)
            with db.connect() as c:
                assert c.scalar(select(log_cursors.c.through_ms)) == 400000
            await events.collect(client, db, "loki", 4100000)
        assert requests[0] == requests[1]
        now = 4100000
        for n in range(5):
            assert events.classify_next(db, Offline(), now)
            assert not events.classify_next(db, Offline(), now + 1)
            now += 30000 * 2**n
        row = events.recent(db, None, 1)[0]
        assert row.attempts == 5 and row.status == "failed" and row.category is None
        assert not events.classify_next(db, Offline(), now)


@pytest.mark.anyio
async def test_split_saturated_range(monkeypatch):
    monkeypatch.setattr(events, "LIMIT", 2)

    def handler(request):
        params = request.url.params
        return streams(
            [
                [str(i), line(run_id=str(i))]
                for i in (1, 2, 3)
                if int(params["start"]) <= i < int(params["end"])
            ][:2]
        )

    async with httpx.AsyncClient(
        base_url="http://grafana", transport=httpx.MockTransport(handler)
    ) as client:
        rows = await events.read(client, "loki", 1, 4)
        assert [r["timestamp_ns"] for r in rows] == [1, 2, 3]
