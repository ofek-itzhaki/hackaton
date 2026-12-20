from sqlalchemy import JSON, Column, ForeignKey, Integer, MetaData, String, Table, insert, select

metadata = MetaData()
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
# Every alert as received, including those that match no incident.
alerts = Table(
    "alerts",
    metadata,
    Column("id", String(64), primary_key=True),
    Column("incident_id", ForeignKey("incidents.id"), index=True),
    Column("fingerprint", String(128), nullable=False),
    Column("status", String(20), nullable=False),
    Column("starts_at", String(64), nullable=False),
    Column("received_at", String(40), nullable=False),
    Column("labels", JSON, nullable=False),
)
# What one investigation measured and concluded. It outlives the telemetry.
case_files = Table(
    "case_files",
    metadata,
    Column("run_id", ForeignKey("runs.id"), primary_key=True),
    Column("incident_id", String(40), nullable=False, index=True),
    Column("saved_at", String(40), nullable=False),
    Column("snapshot", JSON, nullable=False),
    Column("report", JSON(none_as_null=True)),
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
