from fastapi import APIRouter, Request

from app.contracts.agent import Answer, ChatRequest
from app.core.dependencies import case_file, services

router = APIRouter(tags=["agent"])


@router.post("/chat")
async def chat(body: ChatRequest, request: Request) -> Answer:
    deps = services(request)
    _, snapshot, report = await case_file(deps, body.incident_id)
    return await deps.agent.chat(body, report, snapshot, deps.topology.build(snapshot))
