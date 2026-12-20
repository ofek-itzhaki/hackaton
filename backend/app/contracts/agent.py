from collections.abc import AsyncIterator
from typing import Literal, Protocol

from pydantic import BaseModel, Field

from .incidents import Incident
from .integrations import Snapshot
from .topology import Topology


class ChatRequest(BaseModel):
    incident_id: str
    question: str = Field(min_length=1, max_length=2000, pattern=r"\S")
    context: str = Field(default="Impact", max_length=80)
    at_s: int | None = Field(default=None, ge=0)


class Evidence(BaseModel):
    title: str
    result: dict


class Answer(BaseModel):
    ans: str
    sources: list[Evidence]


class Finding(BaseModel):
    title: str
    text: str
    tool: str
    result: dict
    question: str
    answer: str


class Report(BaseModel):
    incident_id: str
    findings: list[Finding]
    recovery: str
    confirmed_cause: str | None = None


class Step(BaseModel):
    """One live update. The incidents module numbers it and stores it as an Event."""

    type: Literal["agent.thinking", "tool.started", "tool.completed"]
    step: int = Field(ge=0, le=4)
    label: str
    detail: str | None = None


class AgentProvider(Protocol):
    def investigate(self, incident: Incident, snapshot: Snapshot) -> AsyncIterator[Step]: ...
    def report(self, incident: Incident, snapshot: Snapshot) -> Report: ...
    async def chat(
        self, question: ChatRequest, report: Report, snapshot: Snapshot, topology: Topology
    ) -> Answer: ...
