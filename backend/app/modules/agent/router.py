from fastapi import APIRouter, Request

from app.contracts.agent import Answer, ChatRequest
from app.core.dependencies import services

router = APIRouter(tags=["agent"])


@router.post("/chat")
async def chat(body: ChatRequest, request: Request) -> Answer:
    deps = services(request)
    incident = deps.incidents.get(body.incident_id)
    snapshot = deps.integrations.snapshot(incident)
    return await deps.agent.chat(
        body, deps.agent.report(incident, snapshot), snapshot, deps.topology.build(snapshot)
    )
