from sqlalchemy import (
    JSON,
    BigInteger,
    Column,
    Float,
    ForeignKey,
    Integer,
    String,
    Table,
    insert,
    select,
)

from app.core.database import metadata

datacenters = Table(
    "datacenters",
    metadata,
    Column("id", String(40), primary_key=True),
    Column("name", String(120), nullable=False),
    Column("location", String(120), nullable=False),
)
incidents = Table(
    "incidents",
    metadata,
    Column("id", String(40), primary_key=True),
    Column("datacenter_id", ForeignKey("datacenters.id"), nullable=False, index=True),
    Column("title", String(255), nullable=False),
    Column("scenario", String(20), nullable=False),
    Column("severity", String(20), nullable=False),
    Column("status", String(20), nullable=False),
    Column("opened_at", String(40), nullable=False),
    Column("component", String(40)),
    Column("service", String(40)),
    Column("path", String(10)),
    Column("telemetry_run_id", String(64)),
    # When the last alert joined. The age of a match is measured from here.
    Column("last_alert_at", String(40)),
    Column("resolved_at", String(40)),
    # "person" or "measurements".
    Column("resolved_by", String(20)),
)
runs = Table(
    "runs",
    metadata,
    Column("id", String(40), primary_key=True),
    Column("incident_id", String(40), nullable=False, index=True),
    Column("status", String(20), nullable=False),
    Column("created_at", String(40), nullable=False),
    Column("dedup", String(64), unique=True),
)
events = Table(
    "events",
    metadata,
    Column("run_id", ForeignKey("runs.id"), primary_key=True),
    Column("seq", Integer, primary_key=True),
    Column("payload", JSON, nullable=False),
)
poll_positions = Table(
    "poll_positions",
    metadata,
    Column("source", String(64), primary_key=True),
    Column("through_ms", BigInteger, nullable=False),
)

# Every alert as received, including those that match no incident.
alerts = Table(
    "alerts",
    metadata,
    Column("id", String(64), primary_key=True),
    Column("incident_id", ForeignKey("incidents.id"), index=True),
    Column("fingerprint", String(128), nullable=False),
    Column("status", String(20), nullable=False),
    Column("starts_at", String(64), nullable=False),
    Column("received_at", String(40), nullable=False, index=True),
    Column("annotation_id", BigInteger),
    Column("changed_at", String(40)),
    Column("labels", JSON, nullable=False),
    # Copied from the labels, to find alerts by severity and by component.
    Column("severity", String(20)),
    Column("component", String(40), index=True),
    # How sure the match with incident_id was, 0 to 1, and why.
    Column("confidence", Float),
    Column("reason", String(255)),
    # The investigation that was told about this alert.
    Column("seen_by", ForeignKey("runs.id")),
)

DATACENTERS = [
    ("DC-01", "DC-01", "Primary site"),
    ("DC-02", "DC-02", "Secondary site"),
    ("DC-03", "DC-03", "Recovery site"),
]


def seed_datacenters(db):
    with db.begin() as c:
        known = set(c.scalars(select(datacenters.c.id)))
        for id, name, location in DATACENTERS:
            if id not in known:
                c.execute(insert(datacenters).values(id=id, name=name, location=location))
