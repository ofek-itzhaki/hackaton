"""Stored measurements and reports. Screens read these, not live telemetry."""

from datetime import UTC, datetime

from pydantic import BaseModel
from sqlalchemy import (
    JSON,
    Column,
    Engine,
    ForeignKey,
    Integer,
    String,
    Table,
    insert,
    select,
    update,
)

from app.contracts.agent import Report, ToolCall
from app.contracts.integrations import Snapshot
from app.core.database import metadata
from app.core.errors import NotFound

# What one investigation measured and concluded. It outlives the telemetry.
case_files = Table(
    "case_files",
    metadata,
    Column("run_id", ForeignKey("runs.id"), primary_key=True),
    Column("incident_id", String(40), nullable=False, index=True),
    Column("saved_at", String(40), nullable=False),
    Column("snapshot", JSON, nullable=False),
    Column("report", JSON(none_as_null=True)),
)
# Every tool the model called in one investigation, in order. A partial report is built from
# these, and a past incident is read from them.
tool_calls = Table(
    "tool_calls",
    metadata,
    Column("run_id", ForeignKey("runs.id"), primary_key=True),
    Column("seq", Integer, primary_key=True),
    Column("tool", String(80), nullable=False),
    # The station of the map it reported to, 0 to 4.
    Column("station", Integer),
    Column("called_at", String(40), nullable=False),
    Column("arguments", JSON, nullable=False),
    # Empty when the call failed. Then `error` says why.
    Column("result", JSON(none_as_null=True)),
    Column("error", String(300)),
)


class CaseFile(BaseModel):
    run_id: str
    snapshot: Snapshot
    report: Report | None


class Archive:
    def __init__(self, db: Engine):
        self.db = db

    def save_snapshot(self, incident_id: str, run_id: str, snapshot: Snapshot):
        """Call again while the incident develops. The last one wins."""
        values = {
            "snapshot": snapshot.model_dump(mode="json"),
            "saved_at": datetime.now(UTC).isoformat(),
        }
        with self.db.begin() as c:
            changed = c.execute(
                update(case_files).where(case_files.c.run_id == run_id).values(**values)
            )
            if not changed.rowcount:
                c.execute(
                    insert(case_files).values(run_id=run_id, incident_id=incident_id, **values)
                )

    def save_report(self, run_id: str, report: Report):
        with self.db.begin() as c:
            saved = c.execute(
                update(case_files)
                .where(case_files.c.run_id == run_id)
                .values(report=report.model_dump(mode="json"))
            )
            if not saved.rowcount:
                raise NotFound(run_id)

    def latest(self, incident_id: str) -> CaseFile | None:
        """The newest case with a report. A running or failed review does not hide it."""
        query = (
            select(case_files.c.run_id, case_files.c.snapshot, case_files.c.report)
            .where(case_files.c.incident_id == incident_id)
            .order_by(case_files.c.report.is_(None), case_files.c.saved_at.desc())
            .limit(1)
        )
        with self.db.connect() as c:
            row = c.execute(query).mappings().first()
        return CaseFile(**row) if row else None

    def reports(self) -> dict[str, Report]:
        """Every stored report, by the investigation that produced it."""
        query = select(case_files.c.run_id, case_files.c.report).where(
            case_files.c.report.is_not(None)
        )
        with self.db.connect() as c:
            rows = c.execute(query).all()
        return {run_id: Report.model_validate(report) for run_id, report in rows}

    def save_tool_call(self, run_id: str, call: ToolCall):
        """Stores one call as soon as it ends, so it outlives an investigation that fails."""
        values = call.model_dump(mode="json")
        if values["error"]:
            values["error"] = values["error"][: tool_calls.c.error.type.length]
        with self.db.begin() as c:
            c.execute(insert(tool_calls).values(run_id=run_id, **values))

    def tool_calls(self, run_id: str) -> list[ToolCall]:
        query = select(tool_calls).where(tool_calls.c.run_id == run_id).order_by(tool_calls.c.seq)
        with self.db.connect() as c:
            rows = c.execute(query).mappings().all()
        return [ToolCall(**{k: v for k, v in row.items() if k != "run_id"}) for row in rows]
