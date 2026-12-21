"""Deliver classified simulator events through the normal incident transaction."""

import hashlib
import json
from datetime import UTC, datetime

from sqlalchemy import Engine, Select

from app.contracts.incidents import ClassifiedAlert, IncidentProvider, Run
from app.contracts.log_events import LogEvent


def delivery(event: LogEvent) -> ClassifiedAlert:
    data = event.details
    recovery = event.category == "recovery"
    symptom = data.get("metric") or data.get("event") or data.get("message_name") or event.kind
    # Port up and down are opposite transitions of the same signal.
    if symptom in ("port_up", "port_down"):
        symptom = "port"
    identity = [
        event.telemetry_run_id,
        event.source,
        event.component,
        event.kind,
        symptom,
        data.get("port"),
        data.get("member"),
        data.get("disk"),
        data.get("lif"),
        data.get("unit"),
    ]
    severity = "warning"
    if (
        data.get("severity") in ("critical", "emergency", "alert")
        or data.get("event") == "port_down"
        or data.get("state") in ("down", "failed")
    ):
        severity = "critical"
    labels = {
        "component": str(data.get("member") or event.component)
        if event.kind == "ha_event"
        else event.component,
        "severity": severity,
        "alertname": f"Loki · {event.category} · {str(symptom).replace('_', ' ')}",
        "log_event_id": event.id,
        "telemetry_run_id": event.telemetry_run_id,
        "category": str(event.category),
        "classification_confidence": str(event.confidence),
        "source": event.source,
    }
    if data.get("port"):
        labels["port"] = str(data["port"])
    return ClassifiedAlert(
        log_event_id=event.id,
        fingerprint=hashlib.sha256(json.dumps(identity).encode()).hexdigest(),
        startsAt=datetime.fromisoformat(event.observed_at)
        .astimezone(UTC)
        .isoformat(timespec="microseconds"),
        status="resolved" if recovery else "firing",
        labels=labels,
    )


def deliver(db: Engine, feed: Select, repo: IncidentProvider) -> list[Run]:
    """The alert itself is the durable acknowledgement, even when still unassigned."""
    cols = feed.selected_columns
    query = (
        feed.where(
            cols.status == "classified",
            cols.delivery_id.is_(None),
            cols.category.in_(("network", "gateway", "storage", "host", "recovery")),
        )
        .order_by(cols.timestamp_ns, cols.id)
        .limit(25)
    )
    with db.connect() as c:
        batch = [delivery(LogEvent.model_validate(row)) for row in c.execute(query).mappings()]
    return [run for run, created in repo.receive(batch) if created] if batch else []
