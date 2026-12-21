"""A datacenter's Grafana can be polled without an MCP server."""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"


def upgrade() -> None:
    with op.batch_alter_table("monitoring_servers") as table:
        table.alter_column("mcp_url", existing_type=sa.String(2000), nullable=True)


def downgrade() -> None:
    op.execute("DELETE FROM monitoring_servers WHERE mcp_url IS NULL")
    with op.batch_alter_table("monitoring_servers") as table:
        table.alter_column("mcp_url", existing_type=sa.String(2000), nullable=False)
