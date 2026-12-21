"""Keep the history cursor and original transition timestamps."""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    op.create_table(
        "poll_positions",
        sa.Column("source", sa.String(64), primary_key=True),
        sa.Column("through_ms", sa.BigInteger(), nullable=False),
    )
    op.add_column("alerts", sa.Column("annotation_id", sa.BigInteger()))
    op.add_column("alerts", sa.Column("changed_at", sa.String(40)))
    op.create_index("ix_alerts_received_at", "alerts", ["received_at"])


def downgrade() -> None:
    op.drop_index("ix_alerts_received_at", table_name="alerts")
    with op.batch_alter_table("alerts") as table:
        table.drop_column("changed_at")
        table.drop_column("annotation_id")
    op.drop_table("poll_positions")
