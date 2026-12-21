"""The report that an earlier investigation of this same incident stored."""

from pydantic import BaseModel, Field

from app.core.errors import NotFound
from app.modules.agent.tools import ToolContext, tool
from app.modules.agent.tools.history import PastFinding


class CurrentReportInput(BaseModel):
    findings: int = Field(default=5, ge=1, le=5, description="How many findings, in map order")


class CurrentReport(BaseModel):
    note: str = "An earlier investigation of this incident. New alerts may have changed it."
    run_id: str | None
    status: str
    findings: list[PastFinding]
    # What that investigation could not check.
    not_checked: list[str]
    # None when no person confirmed a cause.
    confirmed_cause: str | None


@tool(name="read_current_report", station=4, input=CurrentReportInput)
async def read_current_report(context: ToolContext, input: CurrentReportInput) -> CurrentReport:
    """Returns the last stored report of this incident: its findings with the tool and result
    behind each, what it could not check, and the cause a person confirmed, if any. Use it at the
    start of a new investigation of the same incident, so as not to repeat checks. It does not
    include alerts that arrived after it."""
    case = context.archive.latest(context.incident.id)
    if case is None or case.report is None:
        raise NotFound("No earlier investigation of this incident stored a report")
    report = case.report
    return CurrentReport(
        run_id=report.run_id,
        status=report.status,
        findings=[
            PastFinding(title=f.title, text=f.text, tool=f.tool, result=f.result)
            for f in report.findings[: input.findings]
        ],
        not_checked=report.missing,
        confirmed_cause=report.confirmed_cause,
    )
