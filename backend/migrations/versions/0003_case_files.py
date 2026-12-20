"""Alert details, stored measurements and reports."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade():
    op.add_column("incidents", sa.Column("component", sa.String(40)))
    op.add_column("incidents", sa.Column("service", sa.String(40)))
    op.add_column("incidents", sa.Column("path", sa.String(10)))
    op.add_column("incidents", sa.Column("telemetry_run_id", sa.String(64)))
    op.create_table(
        "alerts",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("incident_id", sa.String(40), sa.ForeignKey("incidents.id")),
        sa.Column("fingerprint", sa.String(128), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("starts_at", sa.String(64), nullable=False),
        sa.Column("received_at", sa.String(40), nullable=False),
        sa.Column("labels", sa.JSON(), nullable=False),
    )
    op.create_index("ix_alerts_incident_id", "alerts", ["incident_id"])
    op.create_table(
        "case_files",
        sa.Column("run_id", sa.String(40), sa.ForeignKey("runs.id"), primary_key=True),
        sa.Column("incident_id", sa.String(40), nullable=False),
        sa.Column("saved_at", sa.String(40), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column("report", sa.JSON()),
    )
    op.create_index("ix_case_files_incident_id", "case_files", ["incident_id"])


def downgrade():
    op.drop_table("case_files")
    op.drop_table("alerts")
    with op.batch_alter_table("incidents") as table:
        for name in ("telemetry_run_id", "path", "service", "component"):
            table.drop_column(name)
