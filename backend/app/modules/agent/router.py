from fastapi import APIRouter, Request

from app.contracts.agent import Answer, ChatRequest, InfrastructureQuestion, Investigation, ToolCall
from app.core.dependencies import case_file, infrastructure_logs, services
from app.core.errors import InvalidInput

from . import usage

router = APIRouter(tags=["agent"])


@router.post("/chat")
async def chat(body: ChatRequest, request: Request) -> Answer:
    deps = services(request)
    _, snapshot, report = case_file(deps, body.incident_id)
    return await deps.agent.chat(body, report, snapshot, deps.topology.build(snapshot))


@router.post("/chat/infrastructure")
async def infrastructure(body: InfrastructureQuestion, request: Request) -> Answer:
    deps = services(request)
    return await deps.agent.ask_infrastructure(body, await infrastructure_logs(deps))


@router.post("/incidents/{incident_id}/next-check")
async def next_check(incident_id: str, request: Request) -> Answer:
    deps = services(request)
    _, snapshot, report = case_file(deps, incident_id)
    if not report.next_check:
        raise InvalidInput("This report has no next check")
    return await deps.agent.run_next_check(report.next_check, snapshot)


@router.get("/investigations")
def investigations(request: Request) -> list[Investigation]:
    deps = services(request)
    return usage.investigations(deps.incidents, deps.archive)


@router.get("/investigations/{run_id}/checks")
def checks(run_id: str, request: Request) -> list[ToolCall]:
    deps = services(request)
    return usage.checks(deps.incidents, deps.archive, run_id)
