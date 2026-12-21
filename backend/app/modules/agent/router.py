from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Request, Response

from app.contracts.agent import Answer, ChatRequest, InfrastructureQuestion, Investigation, Solved
from app.contracts.knowledge import Document
from app.core.dependencies import case_file, infrastructure_logs, services
from app.core.errors import InvalidInput

from . import usage
from .learning import document_name, solved_document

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


@router.post("/incidents/{incident_id}/solved", status_code=201)
def solved(
    incident_id: str, body: Solved, request: Request, response: Response, bg: BackgroundTasks
) -> Document:
    """A person confirms the report solved the fault. Later reviews find it in Knowledge."""
    deps = services(request)
    incident, _, report = case_file(deps, incident_id)
    if report.run_id is None or report.status not in ("complete", "partial"):
        raise InvalidInput("Investigate this incident before adding it to Knowledge")
    name = document_name(report)
    if existing := next((d for d in deps.knowledge.list() if d.name == name), None):
        if body.cause and body.cause != report.confirmed_cause:
            raise InvalidInput(
                "This report is already in Knowledge with another cause. "
                "Delete that document to confirm a different one"
            )
        response.status_code = 200
        return existing
    if body.cause:
        report = report.model_copy(update={"confirmed_cause": body.cause})
        deps.archive.save_report(report.run_id, report)
    today = datetime.now(UTC).date().isoformat()
    document = deps.knowledge.upload(name, "global", solved_document(incident, report, body, today))
    if document.embedding == "pending":
        # Same as an upload: vectors after the response, or the document stays pending.
        bg.add_task(deps.knowledge.embed, document.id)
    return document


@router.get("/investigations")
def investigations(request: Request) -> list[Investigation]:
    deps = services(request)
    return usage.investigations(deps.incidents, deps.archive)
