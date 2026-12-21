from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import Engine, func, insert, select, update
from sqlalchemy.exc import IntegrityError

from app.contracts.incidents import (
    Alert,
    AlertMatch,
    AlertMatcher,
    Datacenter,
    Event,
    Incident,
    IncidentProvider,
    Run,
    StoredAlert,
)
from app.contracts.integrations import Snapshot
from app.contracts.topology import TopologyProvider
from app.core.config import Settings
from app.core.errors import NotFound
from app.core.llm import LLM
from app.data import frames
from app.modules.incidents.models import (
    alerts,
    datacenters,
    events,
    incidents,
    runs,
    seed_datacenters,
)

from .alerts import DatabaseAlertLog
from .matching import Matcher, age, instant

# The last column is the age in hours when the database is first seeded.
CASES = [
    ("INC-0043", "DC-01", "Slow writes on path A", "network", "critical", "open", 0.3),
    ("INC-0044", "DC-02", "Standby gateway unavailable", "ha", "warning", "open", 2),
    ("INC-0045", "DC-01", "Slow writes on SRV-01", "server", "critical", "resolved", 26),
]


class IncidentService:
    def __init__(self, db: Engine, settings: Settings, topology: TopologyProvider, llm: LLM):
        self.db = db
        self.settings = settings
        self.alerts = DatabaseAlertLog(db)
        mapping = topology.build(Snapshot.empty(settings.measurements))
        self.paths = {d.id: d.path for d in mapping.devices}
        self.matcher: AlertMatcher = Matcher(settings, self.alerts, mapping, llm)
        self.intake = asyncio.Lock()
        self.seed()
        self.close_interrupted()

    def seed(self):
        seed_datacenters(self.db)
        if self.settings.measurements != "recorded":
            return
        with self.db.begin() as c:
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
            raise NotFound(incident_id)
        return self._incident(row)

    def _update(self, incident_id, **values):
        with self.db.begin() as c:
            c.execute(update(incidents).where(incidents.c.id == incident_id).values(**values))

    def reopen(self, incident_id, opened_at):
        self._update(
            incident_id, status="open", opened_at=opened_at, resolved_at=None, resolved_by=None
        )

    def resolve(self, incident_id):
        self._update(incident_id, status="resolved", resolved_at=datetime.now(UTC).isoformat())

    def open(self, alert: Alert) -> Incident:
        row, _ = self.alerts.save(alert, None)
        if row.incident_id:
            return self.get(row.incident_id)
        return self._open_stored(alert, row)

    def _open_stored(self, alert: Alert, row: StoredAlert) -> Incident:
        labels = alert.labels
        component = labels["component"]
        with self.db.begin() as c:
            if c.dialect.name == "sqlite":
                c.exec_driver_sql("BEGIN IMMEDIATE")
            else:
                c.execute(select(datacenters).where(datacenters.c.id == "DC-01").with_for_update())
            number = (
                max(
                    (
                        int(i[4:])
                        for i in c.scalars(select(incidents.c.id))
                        if i.startswith("INC-") and i[4:].isdigit()
                    ),
                    default=0,
                )
                + 1
            )
            case = Incident(
                id=f"INC-{number:04d}",
                datacenter_id="DC-01",
                scenario="unknown",
                title=f"{labels.get('alertname', 'Alert')} on {component}"[:255],
                component=component,
                service=labels.get("svc"),
                path=self.paths[component],
                severity=labels["severity"],
                status="open",
                opened_at=alert.startsAt,
                last_alert_at=alert.startsAt,
            )
            c.execute(insert(incidents).values(**case.model_dump(exclude={"latest_run"})))
            c.execute(update(alerts).where(alerts.c.id == row.id).values(incident_id=case.id))
        return case

    def _candidates(self) -> list[Incident]:
        # Matching needs no runs, reports or telemetry.
        query = select(incidents).where(
            incidents.c.datacenter_id == "DC-01",
            incidents.c.last_alert_at.is_not(None),
            incidents.c.component.is_not(None),
        )
        with self.db.connect() as c:
            return [Incident(**r) for r in c.execute(query).mappings()]

    async def _match(self, alert: Alert, cases: list[Incident]) -> AlertMatch | None:
        cfg = self.settings
        candidates = sorted(
            (case for case in cases if age(alert, case) <= cfg.match_far_s),
            key=lambda case: age(alert, case),
        )
        if not candidates:
            return None
        match = await self.matcher.match(alert, candidates)
        if match is None:
            return None
        case = next(c for c in candidates if c.id == match.incident_id)
        limit = (
            cfg.match_near_confidence
            if age(alert, case) <= cfg.match_near_s
            else cfg.match_far_confidence
        )
        return match if match.confidence >= limit else None

    def _attach(self, row: StoredAlert, case: Incident, match: AlertMatch) -> None:
        with self.db.begin() as c:
            c.execute(update(alerts).where(alerts.c.id == row.id).values(**match.model_dump()))
            if row.status == "resolved":
                return
            latest = max(row.starts_at, case.last_alert_at or row.starts_at, key=instant)
            c.execute(
                update(incidents)
                .where(incidents.c.id == case.id)
                .values(
                    last_alert_at=latest,
                    status="open",
                    resolved_at=None,
                    resolved_by=None,
                    severity="critical" if row.severity == "critical" else case.severity,
                )
            )

    async def _precursors(self, case: Incident) -> None:
        # Use event time, including when replaying an older batch.
        with self.db.connect() as c:
            pending = (
                c.execute(
                    select(alerts).where(
                        alerts.c.incident_id.is_(None),
                        alerts.c.status == "firing",
                        alerts.c.component.in_(self.paths),
                        alerts.c.severity != self.settings.incident_severity,
                    )
                )
                .mappings()
                .all()
            )
        for record in pending:
            row = StoredAlert(**record)
            prior = Alert(fingerprint=row.fingerprint, startsAt=row.starts_at, labels=row.labels)
            if age(prior, case) <= self.settings.match_near_s:
                if match := await self._match(prior, [case]):
                    self._attach(row, case, match)

    async def receive(self, batch: list[Alert]) -> list[tuple[Run, bool]]:
        # Serialize decisions across concurrent requests to this Relay instance.
        async with self.intake:
            for alert in batch:
                if alert.status == "firing":
                    instant(alert.startsAt)
                if "incident_id" in alert.labels:
                    self.get(alert.labels["incident_id"])
            results: dict[str, tuple[Run, bool]] = {}
            for alert in batch:
                row, fresh = self.alerts.save(alert, None)
                explicit = alert.labels.get("incident_id")
                if not fresh:
                    if row.incident_id and row.status == "firing":
                        with self.db.connect() as c:
                            existing = (
                                c.execute(select(runs).where(runs.c.dedup == row.id))
                                .mappings()
                                .first()
                            )
                        if existing:
                            run = Run(**existing)
                            results.setdefault(run.id, (run, False))
                    continue
                if explicit:
                    case = self.get(explicit)
                    self._attach(
                        row,
                        case,
                        AlertMatch(
                            incident_id=explicit, confidence=1, reason="Explicit incident ID"
                        ),
                    )
                    if row.status == "resolved":
                        if case.component is None:
                            self.resolve(explicit)
                        continue
                    self.reopen(explicit, row.starts_at)
                elif row.status == "resolved":
                    with self.db.connect() as c:
                        target = c.scalar(
                            select(alerts.c.incident_id).where(
                                alerts.c.fingerprint == row.fingerprint,
                                alerts.c.starts_at == row.starts_at,
                                alerts.c.status == "firing",
                            )
                        )
                    if target:
                        self._attach(
                            row,
                            self.get(target),
                            AlertMatch(
                                incident_id=target, confidence=1, reason="Same firing alert"
                            ),
                        )
                    continue
                elif row.component not in self.paths:
                    continue
                elif match := await self._match(alert, self._candidates()):
                    case = self.get(match.incident_id)
                    known = any(
                        a.component == row.component for a in self.alerts.of_incident(case.id)
                    )
                    self._attach(row, case, match)
                    if case.status == "open" and (
                        known or (case.latest_run and case.latest_run.status == "running")
                    ):
                        continue
                elif row.severity == self.settings.incident_severity:
                    case = self._open_stored(alert, row)
                    await self._precursors(case)
                else:
                    continue
                run, created = self.start(case, row.id)
                results[run.id] = (run, created)
            return list(results.values())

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
                raise NotFound(run_id)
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


def build(
    *, settings: Settings, db: Engine, topology: TopologyProvider, llm: LLM
) -> IncidentProvider:
    return IncidentService(db, settings, topology, llm)
