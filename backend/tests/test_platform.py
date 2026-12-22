"""The shared base. Also a worked example of testing a feature without network access."""

import pytest
from alembic import command
from alembic.config import Config
from fakes import answer, recorded_telemetry, scripted_llm, use_tool
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import create_engine, inspect

from app.core.checks import run_checks
from app.core.config import ROOT
from app.core.database import metadata
from app.core.errors import Unavailable
from app.core.llm import LLMError, telemetry_tools
from app.core.telemetry import Telemetry, TelemetryError
from app.main import create_app

pytestmark = pytest.mark.anyio


class Conclusion(BaseModel):
    summary: str


@pytest.mark.parametrize(
    ("case", "writes", "wait", "crc"),
    [("network", [240, 5], 0, 180), ("server", [240, 5], 235, 0), ("ha", [5, 5], 0, 0)],
)
async def test_reads_the_moment_of_the_fault(case, writes, wait, crc):
    async with recorded_telemetry(case).session() as reader:
        hosts = await reader.call("servers_compare_writes", at_s=120)
        port = await reader.call("get_nd_fabric_network_analytics", switch_id="SW-01", at_s=120)
    assert [row.data["write_ms"] for row in hosts.items] == writes
    assert hosts.items[0].data["local_wait_ms"] == wait
    assert port.items[0].data["crc_delta"] == crc


async def test_telemetry_failures_have_one_type():
    async with recorded_telemetry("network").session(run_id="an-older-run") as reader:
        with pytest.raises(TelemetryError, match="reset"):
            await reader.call("servers_compare_writes", at_s=120)
        with pytest.raises(TelemetryError, match="Unknown read tool"):
            await reader.call("delete_volume")
    with pytest.raises(TelemetryError, match="rejected the request. "):
        async with recorded_telemetry("network").session() as reader:
            await reader.call("servers_compare_writes", at_s=-1)
    with pytest.raises(TelemetryError, match="unavailable"):
        async with Telemetry("http://127.0.0.1:9/mcp", 1).session():
            pass


async def test_the_model_cannot_look_past_the_incident(cfg):
    llm, requests = scripted_llm(
        cfg,
        [
            use_tool("servers_compare_writes"),
            use_tool("servers_compare_writes", at_s=100000),
            use_tool("servers_compare_writes", at_s=-1),
            answer({"summary": "Path A is slow"}),
        ],
    )
    seen = []
    async with recorded_telemetry("network").session() as reader:
        tools = telemetry_tools(
            reader,
            {"servers_compare_writes"},
            until_s=120,
            on_result=lambda name, arguments, result: seen.append((arguments["at_s"], result)),
        )
        turns = [m async for m in llm.run("system", "question", tools, Conclusion)]
        with pytest.raises(ValueError):
            telemetry_tools(reader, {"delete_volume"}, until_s=120)
    # Three tool turns, each seen before and after its tool ran, and the answer.
    assert len(turns) == 7
    assert turns[-1].parsed_output == Conclusion(summary="Path A is slow")
    assert [at_s for at_s, _ in seen] == [120, 120, -1]
    assert isinstance(seen[2][1], TelemetryError)
    # The failed read reaches the model as an error, so it can try something else.
    assert requests[3]["messages"][-1]["content"][0]["is_error"] is True
    await llm.close()


async def test_a_note_reaches_the_model_between_checks(cfg):
    turns = [
        use_tool("servers_compare_writes"),
        use_tool("health_summary"),
        answer({"summary": "x"}),
    ]
    llm, requests = scripted_llm(cfg, turns)
    notes = iter(["New alert: Cisco port down on SW-01", None])
    async with recorded_telemetry("network").session() as reader:
        tools = telemetry_tools(reader, {"servers_compare_writes", "health_summary"}, until_s=120)
        async for _message in llm.run("system", "question", tools, Conclusion, lambda: next(notes)):
            pass
    first, second = requests[1]["messages"][-1]["content"], requests[2]["messages"][-1]["content"]
    assert [block["type"] for block in first] == ["tool_result", "text"]
    assert first[1]["text"] == "New alert: Cisco port down on SW-01"
    # Nothing new, nothing added.
    assert [block["type"] for block in second] == ["tool_result"]
    await llm.close()


async def test_an_unfinished_answer_is_an_error(cfg):
    limited = cfg.model_copy(update={"agent_max_turns": 1})
    llm, _ = scripted_llm(limited, [use_tool("servers_compare_writes")])
    with pytest.raises(LLMError, match="limit"):
        async with recorded_telemetry("network").session() as reader:
            tools = telemetry_tools(reader, {"servers_compare_writes"}, until_s=120)
            async for _message in llm.run("system", "question", tools, Conclusion):
                pass
    refusal = {"content": [], "stop_reason": "refusal"}
    with pytest.raises(LLMError, match="declined"):
        await scripted_llm(cfg, [refusal])[0].ask("system", "question", Conclusion)


@pytest.mark.demo
def test_reports_survive_a_restart(cfg):
    with TestClient(create_app(cfg)) as client:
        assert client.get("/api/incidents/INC-0043/report").json()["run_id"] is None
        run = client.post("/api/investigations", json={"incident_id": "INC-0043"}).json()
        report = client.get("/api/incidents/INC-0043/report").json()
        snapshot = client.get("/api/incidents/INC-0043/snapshot").json()
        assert report["run_id"] == run["id"]
    with TestClient(create_app(cfg)) as client:

        async def gone(_case):
            raise AssertionError("A stored incident must not read live telemetry")

        client.app.state.services.integrations.snapshot = gone
        assert client.get("/api/incidents/INC-0043/report").json() == report
        assert client.get("/api/incidents/INC-0043/snapshot").json() == snapshot


@pytest.mark.demo
def test_a_failed_review_does_not_hide_the_last_report(cfg):
    with TestClient(create_app(cfg)) as client:
        body = {"incident_id": "INC-0043"}
        done = client.post("/api/investigations", json=body).json()

        async def broken(case, snapshot):
            raise LLMError("The model declined the request")
            yield

        client.app.state.services.agent.investigate = broken
        client.post("/api/investigations", json=body)
        assert client.get("/api/incidents/INC-0043/report").json()["run_id"] == done["id"]


@pytest.mark.demo
def test_expected_failures_have_a_status_and_bugs_do_not_look_like_them(cfg):
    with TestClient(create_app(cfg), raise_server_exceptions=False) as client:
        agent = client.app.state.services.agent
        body = {"incident_id": "INC-0043", "question": "why"}
        for error, status in [(LLMError("The answer was too long"), 503), (KeyError("bug"), 500)]:

            async def fail(*_, error=error):
                raise error

            agent.chat = fail
            assert client.post("/api/chat", json=body).status_code == status


def test_webhook_token(cfg):
    locked = type(cfg)(_env_file=None, database_url=cfg.database_url, webhook_token="secret")
    body = {"alerts": [{"fingerprint": "a", "startsAt": "b", "labels": {}, "status": "resolved"}]}
    with TestClient(create_app(locked)) as client:

        def send(token):
            headers = {"Authorization": "Bearer " + token}
            return client.post("/api/webhooks/grafana", json=body, headers=headers).status_code

        assert send("wrong") == 401
        assert send("secret") == 202


@pytest.mark.demo
def test_readiness_checks_only_what_the_settings_use(cfg):
    with TestClient(create_app(cfg)) as client:
        checks = {c["name"]: c["ok"] for c in client.get("/api/readiness").json()}
    assert checks == {"database": True, "telemetry": None, "llm": None}


async def test_a_missing_service_is_named_without_its_error(cfg):
    class Broken:
        async def check(self):
            raise OSError("private details")

    real = cfg.model_copy(update={"agent_engine": "llm"})
    db = create_engine("sqlite://")
    checks = await run_checks(real, db, Telemetry("http://127.0.0.1:9/mcp", 1), Broken())
    assert [(c.ok, c.detail) for c in checks] == [
        (False, "Run make db-upgrade"),
        (False, "The telemetry service is unavailable"),
        (False, "OSError"),
    ]


def test_migrations_match_the_models(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'migrated.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(ROOT / "alembic.ini")
    config.set_main_option("script_location", str(ROOT / "migrations"))
    command.upgrade(config, "head")
    engine = create_engine(url)
    tables = inspect(engine)
    for name, table in metadata.tables.items():
        assert {c["name"] for c in tables.get_columns(name)} == set(table.columns.keys()), name
    engine.dispose()
    command.downgrade(config, "base")


@pytest.mark.demo
async def test_a_new_incident_works_offline(cfg):
    with TestClient(create_app(cfg)) as client:
        deps = client.app.state.services
        new = deps.incidents.get("INC-0043").model_copy(update={"scenario": "unknown"})
        known = new.model_copy(update={"component": "CP-02"})
        assert (await deps.integrations.snapshot(known)).gateway["CP-02"] == "down"
        with pytest.raises(Unavailable):
            await deps.integrations.snapshot(new)
