from sqlalchemy import JSON, BigInteger, Column, Float, Index, Integer, String, Table

from app.core.database import metadata

log_cursors = Table(
    "log_cursors",
    metadata,
    Column("source", String(64), primary_key=True),
    Column("through_ms", BigInteger, nullable=False),
)

log_events = Table(
    "log_events",
    metadata,
    Column("id", String(64), primary_key=True),
    Column("timestamp_ns", BigInteger, nullable=False),
    Column("telemetry_run_id", String(64), nullable=False),
    Column("observed_at", String(64), nullable=False),
    Column("source", String(32), nullable=False),
    Column("component", String(64), nullable=False),
    Column("kind", String(32), nullable=False),
    Column("details", JSON, nullable=False),
    Column("status", String(16), nullable=False),
    Column("category", String(32)),
    Column("confidence", Float),
    Column("attempts", Integer, nullable=False),
    Column("due_ms", BigInteger, nullable=False),
    Index("ix_log_queue", "status", "due_ms"),
    Index("ix_log_time", "timestamp_ns"),
    Index("ix_log_run", "telemetry_run_id", "timestamp_ns"),
)
