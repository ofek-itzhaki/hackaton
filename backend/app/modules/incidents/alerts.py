import hashlib
import json
from datetime import UTC, datetime

from sqlalchemy import Engine, insert, select, update
from sqlalchemy.exc import IntegrityError

from app.contracts.incidents import Alert, AlertMatch, StoredAlert

from .models import alerts


def delivery_id(alert: Alert) -> str:
    key = json.dumps([alert.fingerprint, alert.startsAt, alert.status])
    return hashlib.sha256(key.encode()).hexdigest()


class DatabaseAlertLog:
    def __init__(self, db: Engine):
        self.db = db

    def save(self, alert: Alert, match: AlertMatch | None) -> tuple[StoredAlert, bool]:
        row = StoredAlert(
            id=delivery_id(alert),
            fingerprint=alert.fingerprint,
            status=alert.status,
            starts_at=alert.startsAt,
            received_at=datetime.now(UTC).isoformat(),
            labels=alert.labels,
            severity=alert.labels.get("severity"),
            component=alert.labels.get("component"),
            **(match.model_dump() if match else {}),
        )
        try:
            with self.db.begin() as c:
                c.execute(insert(alerts).values(**row.model_dump()))
        except IntegrityError:
            with self.db.connect() as c:
                existing = c.execute(select(alerts).where(alerts.c.id == row.id)).mappings().first()
                if existing is None:
                    raise
                return StoredAlert(**existing), False
        return row, True

    def of_incident(self, incident_id: str) -> list[StoredAlert]:
        with self.db.connect() as c:
            query = select(alerts).where(alerts.c.incident_id == incident_id)
            return [
                StoredAlert(**r)
                for r in c.execute(
                    query.order_by(alerts.c.starts_at, alerts.c.received_at)
                ).mappings()
            ]

    def recent(self, since: str) -> list[StoredAlert]:
        with self.db.connect() as c:
            query = (
                select(alerts).where(alerts.c.received_at >= since).order_by(alerts.c.received_at)
            )
            return [StoredAlert(**r) for r in c.execute(query).mappings()]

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
