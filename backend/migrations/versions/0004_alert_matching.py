"""Matching alerts to incidents, and the tool calls of an investigation."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"

ALERTS = [
    sa.Column("severity", sa.String(20)),
    sa.Column("component", sa.String(40)),
    sa.Column("confidence", sa.Float()),
    sa.Column("reason", sa.String(255)),
    sa.Column("seen_by", sa.String(40)),
]
INCIDENTS = [
    sa.Column("last_alert_at", sa.String(40)),
    sa.Column("resolved_at", sa.String(40)),
    sa.Column("resolved_by", sa.String(20)),
]


def upgrade():
    with op.batch_alter_table("alerts") as table:
        for column in ALERTS:
            table.add_column(column)
        table.create_foreign_key("fk_alerts_seen_by_runs", "runs", ["seen_by"], ["id"])
        table.create_index("ix_alerts_component", ["component"])
    with op.batch_alter_table("incidents") as table:
        for column in INCIDENTS:
            table.add_column(column)
    op.create_table(
        "tool_calls",
        sa.Column("run_id", sa.String(40), sa.ForeignKey("runs.id"), primary_key=True),
        sa.Column("seq", sa.Integer, primary_key=True),
        sa.Column("tool", sa.String(80), nullable=False),
        sa.Column("station", sa.Integer),
        sa.Column("called_at", sa.String(40), nullable=False),
        sa.Column("arguments", sa.JSON(), nullable=False),
        sa.Column("result", sa.JSON()),
        sa.Column("error", sa.String(300)),
    )


def downgrade():
    op.drop_table("tool_calls")
    with op.batch_alter_table("incidents") as table:
        for column in reversed(INCIDENTS):
            table.drop_column(column.name)
    with op.batch_alter_table("alerts") as table:
        table.drop_index("ix_alerts_component")
        table.drop_constraint("fk_alerts_seen_by_runs", type_="foreignkey")
        for column in reversed(ALERTS):
            table.drop_column(column.name)
