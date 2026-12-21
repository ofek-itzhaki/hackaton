"""Match by the site and path in the inventory, never by a vendor prefix."""

from datetime import datetime, timedelta

from sqlalchemy import Connection, func, select, update

from app.contracts.incidents import Alert, AlertMatch
from app.contracts.topology import Location, TopologyProvider
from app.core.config import Settings
from app.modules.incidents.models import alerts, incidents


def match_path(
    c: Connection, alert: Alert, location: Location, now: datetime, settings: Settings
) -> AlertMatch | None:
    cutoff = (now - timedelta(seconds=settings.match_far_s)).isoformat()
    near = (now - timedelta(seconds=settings.match_near_s)).isoformat()
    candidates = c.execute(
        select(incidents)
        .where(
            incidents.c.datacenter_id == location.datacenter_id,
            incidents.c.path == location.path,
            incidents.c.status == "open",
            incidents.c.last_alert_at >= cutoff,
        )
        .order_by(incidents.c.last_alert_at.desc())
    )
    for case in candidates:
        same = case.component == alert.labels.get("component")
        score = 0.95 if same else 0.8
        threshold = (
            settings.match_near_confidence
            if case.last_alert_at >= near
            else settings.match_far_confidence
        )
        if score >= threshold:
            return AlertMatch(
                incident_id=case.id,
                confidence=score,
                reason="Same component" if same else "Same site and path",
            )
    return None


def attach_recent(
    c: Connection,
    topology: TopologyProvider,
    location: Location,
    incident_id: str,
    now: datetime,
    settings: Settings,
) -> None:
    cutoff = (now - timedelta(seconds=settings.match_near_s)).isoformat()
    waiting = c.execute(
        select(alerts).where(
            alerts.c.incident_id.is_(None),
            func.coalesce(alerts.c.changed_at, alerts.c.received_at) >= cutoff,
        )
    ).all()
    keys = {
        (r.fingerprint, r.starts_at)
        for r in waiting
        if r.status == "firing" and topology.locate(r.component or "") == location
    }
    ids = [r.id for r in waiting if (r.fingerprint, r.starts_at) in keys]
    if ids and settings.match_near_confidence <= 0.8:
        c.execute(
            update(alerts)
            .where(alerts.c.id.in_(ids))
            .values(incident_id=incident_id, confidence=0.8, reason="Same site and path")
        )
