from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import func, insert, select, update
from sqlalchemy.exc import IntegrityError

from app.contracts.incidents import Datacenter, Event, Incident, Run
from app.modules.incidents.models import datacenters, events, incidents, runs

from .fixtures import frames

DATACENTERS = [
    ("DC-01", "DC-01", "Primary site"),
    ("DC-02", "DC-02", "Secondary site"),
    ("DC-03", "DC-03", "Recovery site"),
]
# The last column is the age in hours when the database is first seeded.
CASES = [
    ("INC-0043", "DC-01", "Slow writes on path A", "network", "critical", "open", 0.3),
    ("INC-0044", "DC-02", "Standby gateway unavailable", "ha", "warning", "open", 2),
    ("INC-0045", "DC-01", "Slow writes on SRV-01", "server", "critical", "resolved", 26),
]


class MockIncidents:
    def __init__(self, db):
        self.db = db
        self.seed()
        self.close_interrupted()

    def seed(self):
        with self.db.begin() as c:
            known = set(c.scalars(select(datacenters.c.id)))
            for id, name, location in DATACENTERS:
                if id not in known:
                    c.execute(insert(datacenters).values(id=id, name=name, location=location))
            known = set(c.scalars(select(incidents.c.id)))
            for id, dc, title, scenario, severity, status, age in CASES:
                if id not in known:
                    c.execute(
                        insert(incidents).values(
                            id=id,
                            datacenter_id=dc,
                            title=title,
                            scenario=scenario,
                            severity=severity,
                            status=status,
                            opened_at=(datetime.now(UTC) - timedelta(hours=age)).isoformat(),
                        )
                    )

    def close_interrupted(self):
        """Background tasks do not survive a restart. Do not leave their runs open."""
        with self.db.connect() as c:
            rows = c.execute(
                select(runs.c.id, func.coalesce(func.max(events.c.seq), 0))
                .outerjoin(events, events.c.run_id == runs.c.id)
                .where(runs.c.status == "running")
                .group_by(runs.c.id)
            ).all()
        for run_id, seq in rows:
            label = "Interrupted by a server restart"
            self.record(run_id, Event(seq=seq + 1, type="investigation.failed", label=label))

    def _incident(self, row):
        return Incident(
            **row,
            run_id=frames[row["scenario"]][0]["run_id"],
            latest_run=next(iter(self.runs(row["id"])), None),
        )

    def datacenters(self):
        with self.db.connect() as c:
            rows = c.execute(select(datacenters).order_by(datacenters.c.id)).mappings().all()
        result = []
        for row in rows:
            active = [i for i in self.list(row["id"]) if i.status == "open"]
            result.append(
                Datacenter(**row, open_incidents=len(active), alert=active[0] if active else None)
            )
        return result

    def list(self, datacenter_id=None):
        query = select(incidents).order_by(incidents.c.opened_at.desc(), incidents.c.id)
        if datacenter_id:
            query = query.where(incidents.c.datacenter_id == datacenter_id)
        with self.db.connect() as c:
            rows = c.execute(query).mappings().all()
        return [self._incident(row) for row in rows]

    def get(self, incident_id):
        with self.db.connect() as c:
            row = (
                c.execute(select(incidents).where(incidents.c.id == incident_id)).mappings().first()
            )
        if not row:
            raise KeyError(incident_id)
        return self._incident(row)

    def _update(self, incident_id, **values):
        with self.db.begin() as c:
            c.execute(update(incidents).where(incidents.c.id == incident_id).values(**values))

    def reopen(self, incident_id, opened_at):
        self._update(incident_id, status="open", opened_at=opened_at)

    def resolve(self, incident_id):
        self._update(incident_id, status="resolved")

    def start(self, incident, dedup=None):
        run = Run(
            id=uuid4().hex,
            incident_id=incident.id,
            status="running",
            created_at=datetime.now(UTC).isoformat(),
        )
        try:
            with self.db.begin() as c:
                c.execute(insert(runs).values(**run.model_dump(), dedup=dedup))
        except IntegrityError:
            if dedup is None:
                raise
            with self.db.connect() as c:
                existing = c.execute(select(runs).where(runs.c.dedup == dedup)).mappings().one()
                return Run(**existing), False
        return run, True

    def runs(self, incident_id):
        with self.db.connect() as c:
            return [
                Run(**r)
                for r in c.execute(
                    select(runs)
                    .where(runs.c.incident_id == incident_id)
                    .order_by(runs.c.created_at.desc())
                    .limit(20)
                ).mappings()
            ]

    def get_run(self, run_id):
        with self.db.connect() as c:
            row = c.execute(select(runs).where(runs.c.id == run_id)).mappings().first()
            if not row:
                raise KeyError(run_id)
            return Run(**row)

    def events(self, run_id, after):
        with self.db.connect() as c:
            return [
                Event(**p)
                for p in c.scalars(
                    select(events.c.payload)
                    .where(events.c.run_id == run_id, events.c.seq > after)
                    .order_by(events.c.seq)
                )
            ]

    def record(self, run_id, event):
        with self.db.begin() as c:
            c.execute(
                insert(events).values(run_id=run_id, seq=event.seq, payload=event.model_dump())
            )
            if event.type in ("investigation.completed", "investigation.failed"):
                c.execute(
                    update(runs).where(runs.c.id == run_id).values(status=event.type.split(".")[-1])
                )
