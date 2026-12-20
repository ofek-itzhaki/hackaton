from sqlalchemy import JSON, Column, ForeignKey, Integer, MetaData, String, Table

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
