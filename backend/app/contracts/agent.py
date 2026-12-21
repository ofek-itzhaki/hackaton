from collections.abc import AsyncIterator, Callable
from typing import Literal, Protocol

from pydantic import BaseModel, Field, field_validator, model_validator

from .incidents import Incident, Scenario, StoredAlert
from .integrations import LogEntry, Snapshot
from .topology import Topology


class ChatRequest(BaseModel):
    incident_id: str
    question: str = Field(min_length=1, max_length=2000, pattern=r"\S")
    context: str = Field(default="Impact", max_length=80)
    at_s: int | None = Field(default=None, ge=0)


class InfrastructureQuestion(BaseModel):
    """A question about the logs of every datacenter, outside any incident."""

    question: str = Field(min_length=1, max_length=2000, pattern=r"\S")


class Solved(BaseModel):
    """A person confirms the fault is solved, by the report or another way. It becomes a
    Knowledge document."""

    # What was done, in the person's words.
    note: str = Field(min_length=1, max_length=2000, pattern=r"\S")
    # The cause the person confirmed, if they know it. Stored as the report's confirmed_cause.
    cause: str | None = Field(default=None, max_length=500)
    # False when the fault was solved another way. The note then says how, and the
    # report's suspicion is kept as what was not the fix. Left out, the report solved it.
    report_helped: bool | None = None

    @field_validator("cause")
    @classmethod
    def _blank_cause_is_none(cls, cause: str | None) -> str | None:
        # A blank cause would store an empty confirmed_cause and an empty section.
        return (cause or "").strip() or None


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


# How many recommendations a report carries.
RECOMMENDATIONS = 3
# General steps that complete a report with fewer, in English and in Hebrew.
COMPLETIONS = [
    "Confirm that the service recovered before you close the incident.",
    "Confirm the cause with the owning team. Until then it is a suspicion.",
    "Read the findings and their measurements before you act.",
]
COMPLETIONS_HE = [
    "לוודא שהשירות חזר לפעול לפני סגירת האירוע.",
    "לאמת את הסיבה מול הצוות האחראי. עד אז זו רק השערה.",
    "לקרוא את הממצאים ואת המדידות שלהם לפני שפועלים.",
]


def hebrew(text: str) -> bool:
    return any("\u05d0" <= letter <= "\u05ea" for letter in text)


class NextCheck(BaseModel):
    """The check to run after the report. The person starts it, and it only reads."""

    id: str
    label: str


class Report(BaseModel):
    incident_id: str
    # The investigation that produced it. Empty before the first one ends.
    run_id: str | None = None
    status: Literal["pending", "partial", "complete", "failed"] = "complete"
    # Empty while pending. Otherwise exactly five, in the order the map visits them:
    # impact, gateways, network, storage, decision. A check that was not made says so.
    findings: list[Finding]
    recovery: str
    scenario: Scenario = "unknown"
    # Checks that could not be completed, in words for the person on call.
    missing: list[str] = Field(default_factory=list)
    confirmed_cause: str | None = None
    # Empty when there is nothing to run from here.
    next_check: NextCheck | None = None
    # How long the investigation took and how many tools it called. Empty for the rules agent.
    duration_s: float | None = None
    checks: int | None = None
    # What to do next, most important first. Empty while pending, otherwise exactly three:
    # the investigation's own, then completed from the rest of the report.
    recommendations: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def three_recommendations(self) -> "Report":
        if self.status == "pending":
            return self
        # The rules agent has no check count, and its recovery describes instead of advising.
        candidates = [*self.recommendations, self.recovery if self.checks is not None else ""]
        if self.next_check:
            candidates.append(self.next_check.label)
        # What completes them is written in the language of the report, so the list reads as one.
        for item in self.missing:
            prefix = "לבדוק ידנית" if hebrew(item) else "Check by hand"
            candidates.append(f"{prefix}: {item.strip().rstrip('.')}.")
        candidates += COMPLETIONS_HE if hebrew(" ".join(candidates)) else COMPLETIONS
        chosen: list[str] = []
        for text in candidates:
            text = text.strip()
            # A candidate that an earlier one already says, in full or as a part, adds nothing.
            said = text.casefold().rstrip(".")
            if said and not any(said in c.casefold() for c in chosen):
                chosen.append(text)
        self.recommendations = chosen[:RECOMMENDATIONS]
        return self


class ConclusiveReport(Report):
    """Internal signal for a decision supported by a measured finding."""

    decisive_tool: str = Field(exclude=True)


class Step(BaseModel):
    """One live update. The incidents module numbers it and stores it as an Event."""

    type: Literal["agent.thinking", "tool.started", "tool.completed"]
    step: int = Field(ge=0, le=4)
    label: str
    detail: str | None = None
    # Set on tool.completed when the tool failed. The check then counts as not made.
    failed: bool | None = None


class ToolCall(BaseModel):
    """One tool the model called. Stored in `tool_calls`, in the order of the calls."""

    seq: int
    tool: str
    station: int | None = Field(default=None, ge=0, le=4)
    called_at: str
    arguments: dict
    # None when the call failed. Then `error` says why.
    result: dict | None = None
    error: str | None = None


class AgentProvider(Protocol):
    def investigate(
        self,
        incident: Incident,
        snapshot: Snapshot,
        news: Callable[[], list[StoredAlert]] | None = None,
        run_id: str | None = None,
    ) -> AsyncIterator[Step | Report]:
        """Yields each step as it happens and ends with one Report, which the investigation stores.

        `news()` returns the alerts that joined the incident since the last call. Call it once
        at the start and again between checks. An alert is a reason to look, not a conclusion.
        `run_id` is the investigation. Each tool call is stored under it.
        """
        ...

    def report(self, incident: Incident, snapshot: Snapshot) -> Report:
        """What to show before a stored report exists. Never calls a model or a tool."""
        ...

    async def chat(
        self, question: ChatRequest, report: Report, snapshot: Snapshot, topology: Topology
    ) -> Answer: ...
    async def run_next_check(self, check: NextCheck, snapshot: Snapshot) -> Answer: ...
    async def ask_infrastructure(
        self, question: InfrastructureQuestion, logs: list[LogEntry]
    ) -> Answer: ...
