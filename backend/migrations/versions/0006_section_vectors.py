"""A vector for each section, and whether the document has them yet."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade():
    with op.batch_alter_table("documents") as table:
        table.add_column(
            sa.Column("embedding", sa.String(20), nullable=False, server_default="not_embedded")
        )
    with op.batch_alter_table("sections") as table:
        table.add_column(sa.Column("vector", sa.LargeBinary()))


def downgrade():
    with op.batch_alter_table("sections") as table:
        table.drop_column("vector")
    with op.batch_alter_table("documents") as table:
        table.drop_column("embedding")
