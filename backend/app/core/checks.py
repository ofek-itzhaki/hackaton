"""Is everything this configuration needs reachable? Used by /api/readiness and make doctor."""

from pydantic import BaseModel
from sqlalchemy import inspect

from app.core.config import Settings
from app.core.errors import Unavailable


class Health(BaseModel):
    status: str
    measurements: str
    agent_engine: str
    # True only with DEMO=true. The web app offers demo-only controls then.
    demo: bool


class Check(BaseModel):
    name: str
    # False when the current modes do not use it.
    required: bool
    # None when it was not checked.
    ok: bool | None
    detail: str


async def run_checks(
    cfg: Settings, db, telemetry, llm, everything=False, metrics=None
) -> list[Check]:
    """`metrics` answers for the Grafana metrics of a datacenter, or None when none is set."""
    agent = cfg.agent_engine == "llm"

    async def database():
        missing = {"documents", "incidents", "case_files", "tool_calls"} - set(
            inspect(db).get_table_names()
        )
        if missing:
            raise Unavailable("Run make db-upgrade")
        return db.dialect.name

    async def source():
        # A datacenter measured through its Grafana does not need the telemetry service.
        if metrics and (found := await metrics()):
            return found
        async with telemetry.session() as reader:
            result = await reader.call("servers_compare_writes")
            return f"{len(reader.tools)} read tools, run {result.run_id} at {result.as_of_s} s"

    results = []
    for name, required, check in [
        ("database", True, database),
        ("telemetry", agent or cfg.measurements == "live", source),
        ("llm", agent, llm.check),
    ]:
        if not (required or everything):
            results.append(Check(name=name, required=False, ok=None, detail="Not used"))
            continue
        try:
            ok, detail = True, await check()
        except Exception as exc:
            # Other errors can contain connection details.
            ok, detail = False, str(exc) if isinstance(exc, Unavailable) else type(exc).__name__
        results.append(Check(name=name, required=required, ok=ok, detail=detail))
    return results
