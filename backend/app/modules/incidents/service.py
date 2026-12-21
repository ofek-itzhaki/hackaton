from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import Connection, Engine, Integer, cast, func, insert, select, update
from sqlalchemy.exc import IntegrityError

from app.contracts.incidents import (
    Alert,
    AlertMatch,
    ClassifiedAlert,
    Datacenter,
    Event,
    Incident,
    IncidentAlert,
    IncidentProvider,
    PolledAlert,
    Run,
    StoredAlert,
)
from app.contracts.topology import Location, TopologyProvider
from app.core.config import Settings
from app.core.errors import NotFound
from app.core.llm import LLM
from app.data import frames
from app.modules.incidents.alerts import current_alerts, link_recovery, recent, store_alert
from app.modules.incidents.matching import Matcher, age, instant
from app.modules.incidents.models import (
    alerts,
    datacenters,
    events,
    incidents,
    runs,
    seed_datacenters,
)

# The last column is the age in hours when the database is first seeded.
CASES = [
    ("INC-0043", "DC-01", "Slow writes on path A", "network", "critical", "open", 0.3),
    ("INC-0044", "DC-02", "Standby gateway unavailable", "ha", "warning", "open", 2),
    ("INC-0045", "DC-01", "Slow writes on SRV-01", "server", "critical", "resolved", 26),
]


class IncidentService:
    def __init__(
        self, db, *, settings: Settings, topology: TopologyProvider, llm: LLM | None = None
    ):
        self.db = db
        self.topology = topology
        self.matcher = Matcher(settings, topology, llm or LLM(settings))
        seed_datacenters(db)
        self.settings = settings
        # The example incidents replay recorded runs, so they exist only in the demo.
        if settings.demo and settings.measurements == "recorded":
            self.seed()
        self.close_interrupted()

    def seed(self):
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

    def _lock_deliveries(self, c: Connection) -> None:
        # Lock before looking up deliveries, matching paths or allocating numbers.
        if c.dialect.name == "sqlite":
            c.exec_driver_sql("BEGIN IMMEDIATE")
        else:
            # Incident numbers are global across sites.
            c.execute(select(datacenters.c.id).order_by(datacenters.c.id).with_for_update())

    def take(self, incident_id: str, run_id: str) -> list[StoredAlert]:
        with self.db.begin() as c:
            query = (
                update(alerts)
                .where(alerts.c.incident_id == incident_id, alerts.c.seen_by.is_(None))
                .values(seen_by=run_id)
                .returning(alerts)
            )
            return sorted(
                [StoredAlert(**r) for r in c.execute(query).mappings()], key=lambda a: a.starts_at
            )

    def _match(
        self, c: Connection, alert: Alert, location: Location, now: datetime
    ) -> AlertMatch | None:
        cutoff = (now - timedelta(seconds=self.settings.match_far_s)).isoformat()
        query = (
            select(incidents)
            .where(
                incidents.c.datacenter_id == location.datacenter_id,
                incidents.c.status == "open",
                incidents.c.last_alert_at >= cutoff,
                incidents.c.component.is_not(None),
            )
            .order_by(incidents.c.last_alert_at.desc())
        )
        candidates = [Incident(**r) for r in c.execute(query).mappings()]
        candidates = [case for case in candidates if age(alert, case) <= self.settings.match_far_s]
        if not candidates:
            return None
        history: dict[str, list[StoredAlert]] = {case.id: [] for case in candidates}
        query = (
            select(alerts)
            .where(alerts.c.incident_id.in_(history.keys()), alerts.c.status == "firing")
            .order_by(alerts.c.starts_at, alerts.c.received_at)
        )
        for row in c.execute(query).mappings():
            history[row["incident_id"]].append(StoredAlert(**row))
        match = self.matcher.match(alert, candidates, history)
        if not match:
            return None
        case = next(case for case in candidates if case.id == match.incident_id)
        threshold = (
            self.settings.match_near_confidence
            if age(alert, case) <= self.settings.match_near_s
            else self.settings.match_far_confidence
        )
        return match if match.confidence >= threshold else None

    def _attach_recent(self, c: Connection, case: Incident, now: datetime) -> None:
        cutoff = (now - timedelta(seconds=self.settings.match_near_s)).isoformat()
        waiting = (
            c.execute(
                select(alerts).where(
                    alerts.c.incident_id.is_(None),
                    alerts.c.status == "firing",
                    alerts.c.severity == "warning",
                    func.coalesce(alerts.c.changed_at, alerts.c.starts_at) >= cutoff,
                )
            )
            .mappings()
            .all()
        )
        for row in waiting:
            location = self.topology.locate(row["component"] or "")
            if not location or location.datacenter_id != case.datacenter_id:
                continue
            prior = Alert(
                fingerprint=row["fingerprint"], startsAt=row["starts_at"], labels=row["labels"]
            )
            if age(prior, case) > self.settings.match_near_s:
                continue
            match = self._match(c, prior, location, now)
            if match and match.incident_id == case.id:
                c.execute(
                    update(alerts)
                    .where(
                        alerts.c.incident_id.is_(None),
                        alerts.c.fingerprint == row["fingerprint"],
                        alerts.c.starts_at == row["starts_at"],
                    )
                    .values(**match.model_dump())
                )

    def _match_or_open(self, c: Connection, alert: Alert, now: datetime, key: str) -> str | None:
        labels = alert.labels
        component = labels.get("component", "")
        location = self.topology.locate(component)
        severity = labels.get("severity", "warning")
        if not location or severity not in ("critical", "warning"):
            return None
        site, path = location
        if not c.scalar(select(datacenters.c.id).where(datacenters.c.id == site)):
            return None
        existing = self._match(c, alert, location, now)
        if existing:
            c.execute(
                update(alerts)
                .where(alerts.c.id == key)
                .values(confidence=existing.confidence, reason=existing.reason)
            )
            if severity == "critical":
                c.execute(
                    update(incidents)
                    .where(incidents.c.id == existing.incident_id)
                    .values(severity=severity)
                )
            return existing.incident_id
        if severity != self.settings.incident_severity:
            return None
        number = c.scalar(select(func.max(cast(func.substr(incidents.c.id, 5), Integer))))
        incident_id = f"INC-{(number or 0) + 1:04d}"
        c.execute(
            insert(incidents).values(
                id=incident_id,
                datacenter_id=site,
                status="open",
                scenario="unknown",
                title=(labels.get("alertname") or component)[:255],
                component=component,
                service=labels.get("svc") or None,
                path=path,
                severity=severity,
                opened_at=alert.startsAt,
                last_alert_at=now.isoformat(),
            )
        )
        c.execute(update(alerts).where(alerts.c.id == key).values(incident_id=incident_id))
        return incident_id

    def receive(self, batch: list[Alert]) -> list[tuple[Run, bool]]:
        results = {}
        with self.db.begin() as c:
            self._lock_deliveries(c)
            now = datetime.now(UTC)
            for alert in sorted(
                batch,
                key=lambda a: (
                    a.changed_at
                    if isinstance(a, PolledAlert)
                    else a.startsAt
                    if isinstance(a, ClassifiedAlert)
                    else "",
                    a.status == "resolved",
                    a.labels.get("severity") != self.settings.incident_severity,
                ),
            ):
                at = (
                    datetime.fromisoformat(alert.changed_at)
                    if isinstance(alert, PolledAlert)
                    else instant(alert.startsAt)
                    if alert.status == "firing" or isinstance(alert, ClassifiedAlert)
                    else now
                )
                # Only the demo lets an alert name its incident.
                explicit = self.settings.demo and "incident_id" in alert.labels
                key, incident_id, fresh = store_alert(c, alert, now, explicit=explicit)
                if fresh and not incident_id and alert.status == "firing":
                    incident_id = self._match_or_open(c, alert, at, key)
                    if isinstance(alert, ClassifiedAlert):
                        link_recovery(c, alert, incident_id)
                if fresh and incident_id:
                    c.execute(
                        update(alerts).where(alerts.c.id == key).values(incident_id=incident_id)
                    )
                    c.execute(
                        update(incidents)
                        .where(incidents.c.id == incident_id)
                        .where(
                            incidents.c.last_alert_at.is_(None)
                            | (incidents.c.last_alert_at < at.isoformat())
                        )
                        .values(last_alert_at=at.isoformat())
                    )
                    if (
                        alert.status == "firing"
                        and not explicit
                        and alert.labels.get("severity") == self.settings.incident_severity
                    ):
                        case = (
                            c.execute(select(incidents).where(incidents.c.id == incident_id))
                            .mappings()
                            .one()
                        )
                        self._attach_recent(c, Incident(**case), at)
                if not incident_id:
                    continue
                target = incidents.c.id == incident_id
                if alert.status == "resolved":
                    # Only the explicit demo protocol controls the incident status.
                    if explicit and fresh:
                        c.execute(
                            update(incidents)
                            .where(target)
                            .values(status="resolved", resolved_at=now.isoformat())
                        )
                    continue
                if incident_id in results:
                    continue
                # Manual runs have no dedup key. Reuse the original automatic run,
                # including investigations started before grouping was enabled.
                query = select(runs).where(runs.c.incident_id == incident_id)
                if explicit:
                    query = query.where(runs.c.dedup == key)
                else:
                    query = query.where(runs.c.dedup.is_not(None)).order_by(runs.c.created_at)
                previous = c.execute(query).mappings().first()
                if previous:
                    results[incident_id] = Run(**previous), False
                    continue
                if explicit:
                    c.execute(
                        update(incidents)
                        .where(target)
                        .values(
                            status="open",
                            opened_at=alert.startsAt,
                            last_alert_at=now.isoformat(),
                            resolved_at=None,
                            resolved_by=None,
                        )
                    )
                if not fresh:
                    continue
                run = self._new_run(incident_id)
                c.execute(insert(runs).values(**run.model_dump(), dedup=key))
                results[incident_id] = run, True
        return list(results.values())

    def recent(
        self,
        since: str | None,
        *,
        until: str | None = None,
        unassigned: bool = False,
        after: str | None = None,
        limit: int | None = None,
        incident_id: str | None = None,
    ) -> list[StoredAlert]:
        with self.db.connect() as c:
            if incident_id is not None and not c.scalar(
                select(incidents.c.id).where(incidents.c.id == incident_id)
            ):
                raise NotFound(incident_id)
            return recent(
                c,
                since,
                until=until,
                unassigned=unassigned,
                after=after,
                limit=limit,
                incident_id=incident_id,
            )

    def alerts(self, incident_id: str) -> list[IncidentAlert]:
        with self.db.connect() as c:
            if not c.scalar(select(incidents.c.id).where(incidents.c.id == incident_id)):
                raise NotFound(incident_id)
            return current_alerts(c, incident_id)

    def delivered(self, ids: list[str]) -> dict[str, str | None]:
        found = {}
        with self.db.connect() as c:
            # Keep each query under the bound parameter limit of SQLite.
            for i in range(0, len(ids), 500):
                query = select(alerts.c.id, alerts.c.incident_id).where(
                    alerts.c.id.in_(ids[i : i + 500])
                )
                found.update({row.id: row.incident_id for row in c.execute(query)})
        return found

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

    def _cases(self):
        count = (
            select(func.count())
            .select_from(alerts)
            .where(alerts.c.incident_id == incidents.c.id, alerts.c.status == "firing")
            .scalar_subquery()
        )
        return select(incidents, count.label("alert_count"))

    def list(self, datacenter_id=None):
        query = self._cases().order_by(incidents.c.opened_at.desc(), incidents.c.id)
        if datacenter_id:
            query = query.where(incidents.c.datacenter_id == datacenter_id)
        with self.db.connect() as c:
            rows = c.execute(query).mappings().all()
        return [self._incident(row) for row in rows]

    def get(self, incident_id):
        with self.db.connect() as c:
            row = c.execute(self._cases().where(incidents.c.id == incident_id)).mappings().first()
        if not row:
            raise NotFound(incident_id)
        return self._incident(row)

    def _update(self, incident_id, **values):
        with self.db.begin() as c:
            c.execute(update(incidents).where(incidents.c.id == incident_id).values(**values))

    def reopen(self, incident_id, opened_at):
        self._update(incident_id, status="open", opened_at=opened_at)

    def resolve(self, incident_id):
        self._update(incident_id, status="resolved")

    def _new_run(self, incident_id: str) -> Run:
        return Run(
            id=uuid4().hex,
            incident_id=incident_id,
            status="running",
            created_at=datetime.now(UTC).isoformat(),
        )

    def start(self, incident, dedup=None):
        run = self._new_run(incident.id)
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
    *, settings: Settings, db: Engine, topology: TopologyProvider, llm: LLM | None = None
) -> IncidentProvider:
    return IncidentService(db, settings=settings, topology=topology, llm=llm)
