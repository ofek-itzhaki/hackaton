"""Connect a site's monitoring stack to its read-only MCP endpoint."""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"


def upgrade() -> None:
    op.create_table(
        "monitoring_servers",
        sa.Column(
            "datacenter_id", sa.String(40), sa.ForeignKey("datacenters.id"), primary_key=True
        ),
        sa.Column("url", sa.String(2000), nullable=False),
        sa.Column("mcp_url", sa.String(2000), nullable=False),
        sa.Column("token", sa.Text()),
        sa.Column("loki_uid", sa.String(40)),
        sa.Column("prometheus_uid", sa.String(40)),
        sa.Column("tempo_uid", sa.String(40)),
    )


def downgrade() -> None:
    op.drop_table("monitoring_servers")
