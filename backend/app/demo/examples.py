"""The example incidents and documents. They are invented and never exist outside the demo."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import Engine, insert, select

from app.demo.data import folder, frames
from app.modules.incidents.models import incidents

# Document ID -> file. The IDs are EXAMPLE_IDS in modules/knowledge/service.py.
DOCUMENTS = {"runbook": folder / "runbook.md", "history": folder / "history.json"}

# The last column is the age in hours when the database is first seeded.
CASES = [
    ("INC-0043", "DC-01", "Slow writes on path A", "network", "critical", "open", 0.3),
    ("INC-0044", "DC-02", "Standby gateway unavailable", "ha", "warning", "open", 2),
    ("INC-0045", "DC-01", "Slow writes on SRV-01", "server", "critical", "resolved", 26),
]


def seed_incidents(db: Engine) -> None:
    with db.begin() as c:
        known = set(c.scalars(select(incidents.c.id)))
        for id, dc, title, scenario, severity, status, hours in CASES:
            if id not in known:
                c.execute(
                    insert(incidents).values(
                        id=id,
                        datacenter_id=dc,
                        title=title,
                        scenario=scenario,
                        telemetry_run_id=frames[scenario][0]["run_id"],
                        severity=severity,
                        status=status,
                        opened_at=(datetime.now(UTC) - timedelta(hours=hours)).isoformat(),
                    )
                )
