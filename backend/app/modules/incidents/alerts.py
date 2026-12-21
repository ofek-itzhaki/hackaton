"""Store deliveries in the same transaction as their incident and run."""

import hashlib
from datetime import UTC, datetime

from sqlalchemy import Connection, insert, select, tuple_, update

from app.contracts.incidents import Alert, ClassifiedAlert, IncidentAlert, PolledAlert, StoredAlert
from app.core.errors import InvalidInput, NotFound
from app.modules.incidents.models import alerts, incidents

# Why a classified recovery joins the incident of the fault it ends.
RECOVERY = "Recovery of the same signal"


def store_alert(
    c: Connection, alert: Alert, now: datetime, *, explicit: bool
) -> tuple[str, str | None, bool]:
    """explicit: the alert joins the incident its incident_id label names, as in the demo."""
    source = alert if isinstance(alert, PolledAlert) else None
    named = alert.labels.get("incident_id") if explicit else None
    if named is not None and not c.scalar(select(incidents.c.id).where(incidents.c.id == named)):
        raise NotFound(named)
    identity = (named, alert.fingerprint, alert.startsAt)
    # Keep the existing demo's run key for firing notifications.
    key = hashlib.sha256(
        str(identity if alert.status == "firing" else (*identity, alert.status)).encode()
    ).hexdigest()
    if source:
        key = hashlib.sha256(
            f"grafana:{source.fingerprint}:{source.annotation_id}:{source.changed_at}".encode()
        ).hexdigest()
    log = isinstance(alert, ClassifiedAlert)
    if log:
        key = alert.log_event_id
    previous = c.execute(select(alerts.c.incident_id).where(alerts.c.id == key)).first()
    if previous:
        return key, previous.incident_id, False
    incident_id = named
    starts_at = alert.startsAt
    changed_at = source.changed_at if source else alert.startsAt if log else None
    if changed_at and alert.status == "resolved":
        opening = c.execute(
            select(alerts.c.incident_id, alerts.c.starts_at)
            .where(
                alerts.c.fingerprint == alert.fingerprint,
                alerts.c.status == "firing",
                alerts.c.changed_at <= changed_at,
            )
            .order_by(alerts.c.changed_at.desc())
        ).first()
        if opening:
            incident_id, starts_at = opening
    elif alert.status == "resolved" and named is None:
        incident_id = c.scalar(
            select(alerts.c.incident_id).where(
                alerts.c.fingerprint == alert.fingerprint,
                alerts.c.starts_at == alert.startsAt,
                alerts.c.status == "firing",
            )
        )
    c.execute(
        insert(alerts).values(
            id=key,
            incident_id=incident_id,
            fingerprint=alert.fingerprint,
            status=alert.status,
            starts_at=starts_at,
            annotation_id=source.annotation_id if source else None,
            changed_at=changed_at,
            received_at=now.isoformat(),
            labels=alert.labels,
            component=alert.labels.get("component"),
            severity=alert.labels.get("severity"),
            confidence=1.0 if log and alert.status == "resolved" and incident_id else None,
            reason=RECOVERY if log and alert.status == "resolved" and incident_id else None,
        )
    )
    return key, incident_id, True


def link_recovery(c: Connection, alert: ClassifiedAlert, incident_id: str | None) -> None:
    """A retried opening can finish classification after its recovery."""
    later = c.scalar(
        select(alerts.c.changed_at)
        .where(
            alerts.c.fingerprint == alert.fingerprint,
            alerts.c.status == "firing",
            alerts.c.changed_at > alert.startsAt,
        )
        .order_by(alerts.c.changed_at)
        .limit(1)
    )
    query = update(alerts).where(
        alerts.c.fingerprint == alert.fingerprint,
        alerts.c.status == "resolved",
        alerts.c.changed_at >= alert.startsAt,
    )
    if later:
        query = query.where(alerts.c.changed_at < later)
    joined = dict(confidence=1.0, reason=RECOVERY) if incident_id else {}
    c.execute(query.values(starts_at=alert.startsAt, incident_id=incident_id, **joined))


def current_alerts(c: Connection, incident_id: str) -> list[IncidentAlert]:
    """Keep both deliveries in storage and show one current state per alert."""
    rows = c.execute(
        select(alerts)
        .where(alerts.c.incident_id == incident_id)
        .order_by(alerts.c.starts_at, alerts.c.received_at, alerts.c.status)
    )
    result = {}
    for row in rows:
        key = (row.fingerprint, row.starts_at)
        if key not in result or row.status == "resolved":
            result[key] = IncidentAlert(
                confidence=result[key].confidence if key in result else row.confidence,
                reason=result[key].reason if key in result else row.reason,
                fingerprint=row.fingerprint,
                startsAt=row.starts_at,
                labels=row.labels,
                status=row.status,
            )
    return list(result.values())


def utc_time(value: str) -> str:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise InvalidInput("Expected an ISO timestamp") from exc
    if parsed.tzinfo is None:
        raise InvalidInput("Include a timezone in the timestamp")
    return parsed.astimezone(UTC).isoformat()


def recent(
    c: Connection,
    since: str | None,
    *,
    until: str | None,
    unassigned: bool,
    after: str | None,
    limit: int | None,
    incident_id: str | None = None,
) -> list[StoredAlert]:
    """Read a half-open UTC interval. A whole batch can share a receipt time."""
    query = select(alerts)
    start = utc_time(since) if since is not None else None
    if start is not None:
        query = query.where(alerts.c.received_at >= start)
    if until is not None:
        end = utc_time(until)
        if start is not None and end <= start:
            raise InvalidInput("until must be later than since")
        query = query.where(alerts.c.received_at < end)
    if incident_id is not None:
        query = query.where(alerts.c.incident_id == incident_id)
    if unassigned:
        query = query.where(alerts.c.incident_id.is_(None))
    if after is not None:
        timestamp = c.scalar(select(alerts.c.received_at).where(alerts.c.id == after))
        if timestamp is None:
            raise InvalidInput("Unknown alert cursor")
        query = query.where(tuple_(alerts.c.received_at, alerts.c.id) > (timestamp, after))
    query = query.order_by(alerts.c.received_at, alerts.c.id).limit(limit)
    return [StoredAlert.model_validate(row) for row in c.execute(query).mappings()]
