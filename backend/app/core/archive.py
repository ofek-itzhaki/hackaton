"""Stored measurements and reports. Screens read these, not live telemetry."""

from datetime import UTC, datetime

from pydantic import BaseModel
from sqlalchemy import Engine, insert, select, update

from app.contracts.agent import Report
from app.contracts.integrations import Snapshot
from app.core.errors import NotFound
from app.modules.incidents.models import case_files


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
