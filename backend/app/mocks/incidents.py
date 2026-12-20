from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import insert, select, update
from sqlalchemy.exc import IntegrityError

from app.contracts.incidents import Event, Incident, Run
from app.modules.incidents.models import events, runs

from .fixtures import frames


class MockIncidents:
    def __init__(self, db):
        self.db = db
        self.cases = {
            id: Incident(id=id, title=title, scenario=key, run_id=frames[key][0]["run_id"])
            for id, title, key in [
                ("INC-0043", "Slow writes on path A", "network"),
                ("INC-0044", "Standby gateway unavailable", "ha"),
                ("INC-0045", "Slow writes on SRV-01", "server"),
            ]
        }

    def list(self):
        return list(self.cases.values())

    def get(self, incident_id):
        return self.cases[incident_id]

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
