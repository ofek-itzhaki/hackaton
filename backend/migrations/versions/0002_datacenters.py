"""Datacenters and the incidents detected in them."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade():
    op.create_table(
        "datacenters",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("location", sa.String(120), nullable=False),
    )
    op.create_table(
        "incidents",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("datacenter_id", sa.String(40), sa.ForeignKey("datacenters.id"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("scenario", sa.String(20), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("opened_at", sa.String(40), nullable=False),
    )
    op.create_index("ix_incidents_datacenter_id", "incidents", ["datacenter_id"])


def downgrade():
    op.drop_table("incidents")
    op.drop_table("datacenters")
