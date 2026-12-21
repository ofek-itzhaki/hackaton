"""Keep simulator events and the Loki read position independently of alert history."""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"


def upgrade():
    op.create_table(
        "log_cursors",
        sa.Column("source", sa.String(64), primary_key=True),
        sa.Column("through_ms", sa.BigInteger, nullable=False),
    )
    op.create_table(
        "log_events",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("timestamp_ns", sa.BigInteger, nullable=False),
        sa.Column("telemetry_run_id", sa.String(64), nullable=False),
        sa.Column("observed_at", sa.String(64), nullable=False),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("component", sa.String(64), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("details", sa.JSON, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("category", sa.String(32)),
        sa.Column("confidence", sa.Float),
        sa.Column("attempts", sa.Integer, nullable=False),
        sa.Column("due_ms", sa.BigInteger, nullable=False),
    )
    op.create_index("ix_log_queue", "log_events", ["status", "due_ms"])
    op.create_index("ix_log_time", "log_events", ["timestamp_ns"])
    op.create_index("ix_log_run", "log_events", ["telemetry_run_id", "timestamp_ns"])


def downgrade():
    op.drop_table("log_events")
    op.drop_table("log_cursors")
